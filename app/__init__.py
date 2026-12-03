import os
import warnings
from flask import Flask, jsonify, render_template, request
from flask_compress import Compress
from flask_wtf.csrf import CSRFError, CSRFProtect
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text

from .config import Config, session_cookie_secure, csp_report_only
from .assets import compute_static_version

db = SQLAlchemy()
compress = Compress()
# Every POST, PUT, PATCH and DELETE needs a token: forms send the hidden
# csrf_token field, fetch() calls send the X-CSRFToken header read from
# <meta name="csrf-token">.
csrf = CSRFProtect()

# Placeholder values that must not be trusted as real secrets.
_PLACEHOLDER_KEYS = {'your_random_secret_key_here', 'fallback-dev-key'}
_TRUTHY = {'1', 'true', 'yes', 'on'}


def _env_flag(name):
    return (os.environ.get(name) or '').strip().lower() in _TRUTHY


def _resolve_secret_key(test_config):
    """Return the session signing key, or refuse to start without one.

    A missing key silently falling back to a public default would let anyone
    forge login cookies, so production must set SECRET_KEY. For local
    development only, set ALLOW_INSECURE_DEV_KEY=1 (or run with FLASK_DEBUG=1).
    """
    if test_config and test_config.get('SECRET_KEY'):
        return test_config['SECRET_KEY']

    testing = bool(test_config and test_config.get('TESTING'))
    dev_ok = testing or _env_flag('ALLOW_INSECURE_DEV_KEY') or _env_flag('FLASK_DEBUG')

    key = (os.environ.get('SECRET_KEY') or '').strip()
    if key:
        if key in _PLACEHOLDER_KEYS and not dev_ok:
            warnings.warn('SECRET_KEY is still a placeholder value. Set a real random key.')
        return key

    if dev_ok:
        if not testing:
            warnings.warn('SECRET_KEY is not set. Using an insecure development key. Never do this in production.')
        return 'insecure-dev-key-not-for-production'

    raise RuntimeError(
        'SECRET_KEY is not set. Set it in the environment or in .env '
        '(generate one with: python -c "import secrets; print(secrets.token_hex(32))"). '
        'For local development only, set ALLOW_INSECURE_DEV_KEY=1 or FLASK_DEBUG=1.'
    )


def create_app(test_config=None):
    # Explicitly set template and static folders at the root level
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=os.path.join(root_dir, 'templates'),
        static_folder=os.path.join(root_dir, 'static')
    )

    app.config['SECRET_KEY'] = _resolve_secret_key(test_config)

    # Load additional config
    app.config.from_object(Config)
    app.config['SESSION_COOKIE_SECURE'] = session_cookie_secure()
    app.config['CSP_REPORT_ONLY'] = csp_report_only()
    if test_config is not None:
        app.config.update(test_config)

    # Version for cache-busting static files, derived from file mtimes.
    app.config.setdefault('STATIC_ASSET_VERSION', compute_static_version(app.static_folder))

    os.makedirs(app.instance_path, exist_ok=True)

    # Initialize Extensions
    db.init_app(app)
    # gzip text responses (HTML, CSS, JS, JSON) when the browser asks for it.
    # gzip only keeps behaviour predictable for the service worker and old clients.
    app.config.setdefault('COMPRESS_ALGORITHM', ['gzip'])
    app.config.setdefault('COMPRESS_MIN_SIZE', 500)
    compress.init_app(app)
    csrf.init_app(app)

    # Import and register blueprints
    from .routes.main import main_bp
    from .routes.creator import creator_bp
    from .routes.auth import auth_bp
    from .routes.pwa import pwa_bp
    from .routes.favorites import favorites_bp
    from .routes.seo import seo_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(creator_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(pwa_bp)
    app.register_blueprint(favorites_bp)
    app.register_blueprint(seo_bp)
    _register_static_cache_headers(app)
    _register_error_handlers(app)
    _register_context_processors(app)

    from .csp import register_csp
    register_csp(app)

    # Create missing SQLite tables (including favorites on older databases),
    # ensure songs.user_id, then keep songs.id in
    # sync with SONG_DATA_DIR/{id}.txt (orphan files and orphan rows). Idempotent.
    with app.app_context():
        from .models import User, Song, Favorite  # noqa: F401
        from .storage import purge_unsynced_songs_and_sheets

        db.create_all()
        _ensure_songs_user_id_column()
        _ensure_users_is_admin_column()
        _ensure_songs_album_and_hidden_columns()
        _ensure_admin_user()
        purge_unsynced_songs_and_sheets()

    from .cli import register_cli
    register_cli(app)

    return app


def _ensure_songs_user_id_column():
    """Idempotent SQLite migration: add songs.user_id if the table predates it."""
    try:
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        if 'songs' not in tables:
            return
        columns = {col['name'] for col in inspector.get_columns('songs')}
        if 'user_id' in columns:
            return
        with db.engine.begin() as conn:
            conn.execute(text('ALTER TABLE songs ADD COLUMN user_id INTEGER'))
    except Exception:
        # Non-SQLite or locked DB: create_all already covers fresh schemas.
        pass



def _ensure_users_is_admin_column():
    """Idempotent SQLite migration: add users.is_admin if missing."""
    try:
        inspector = inspect(db.engine)
        if 'users' not in inspector.get_table_names():
            return
        columns = {col['name'] for col in inspector.get_columns('users')}
        if 'is_admin' in columns:
            return
        with db.engine.begin() as conn:
            conn.execute(text('ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0'))
    except Exception:
        pass


def _ensure_songs_album_and_hidden_columns():
    """Idempotent SQLite migration: add songs.album and songs.hidden if missing.

    Both are additive: album is nullable, hidden defaults to 0 (visible), so
    existing rows keep working and nothing is backfilled.
    """
    try:
        inspector = inspect(db.engine)
        if 'songs' not in inspector.get_table_names():
            return
        columns = {col['name'] for col in inspector.get_columns('songs')}
        with db.engine.begin() as conn:
            if 'album' not in columns:
                conn.execute(text('ALTER TABLE songs ADD COLUMN album VARCHAR(200)'))
            if 'hidden' not in columns:
                conn.execute(text('ALTER TABLE songs ADD COLUMN hidden BOOLEAN NOT NULL DEFAULT 0'))
    except Exception:
        pass


def _parse_bootstrap_admins():
    """Parse BOOTSTRAP_ADMINS=user:pass,user2:pass2 from the environment.

    Passwords are only used when creating a missing account. Existing users
    keep their stored password_hash forever (deploys must not reset them).
    """
    raw = (os.environ.get('BOOTSTRAP_ADMINS') or '').strip()
    if not raw:
        return []

    accounts = []
    for part in raw.split(','):
        part = part.strip()
        if not part or ':' not in part:
            continue
        username, password = part.split(':', 1)
        username = username.strip()
        password = password.strip()
        if username and password:
            accounts.append((username, password))
    return accounts


def _ensure_admin_user():
    """Create missing bootstrap admins only; never overwrite existing passwords."""
    from werkzeug.security import generate_password_hash
    from flask import current_app
    from .models import User, Song

    bootstrap_admins = _parse_bootstrap_admins()
    primary_name = (
        os.environ.get('PRIMARY_AUTHOR')
        or (bootstrap_admins[0][0] if bootstrap_admins else None)
    )
    primary_author = None

    for username, password in bootstrap_admins:
        user = User.query.filter_by(username=username).first()
        if user is None:
            user = User(
                username=username,
                password_hash=generate_password_hash(password),
                is_admin=True,
            )
            db.session.add(user)
            db.session.flush()
        else:
            # Keep existing hash. Still ensure admin flag for named bootstraps.
            if not user.is_admin:
                user.is_admin = True
        if primary_name and username == primary_name:
            primary_author = user

    if primary_author is None and primary_name:
        primary_author = User.query.filter_by(username=primary_name).first()

    db.session.commit()

    # Attribute unowned sheets to the primary author (skip in tests).
    if primary_author is not None and not current_app.config.get('TESTING'):
        Song.query.filter(Song.user_id.is_(None)).update(
            {Song.user_id: primary_author.id},
            synchronize_session=False,
        )
        db.session.commit()


def _register_context_processors(app):
    from .utils import artwork_srcset
    app.jinja_env.filters['artwork_srcset'] = artwork_srcset

    @app.context_processor
    def inject_globals():
        from .auth_helpers import get_current_user
        version = app.config.get('STATIC_ASSET_VERSION', '0')
        if app.debug:
            # Pick up CSS/JS edits without restarting the dev server.
            version = compute_static_version(app.static_folder)
        return {
            'current_user': get_current_user(),
            'static_v': version,
        }


# One year: safe because the URL changes (?v=) whenever the file changes.
_IMMUTABLE = 'public, max-age=31536000, immutable'


def _register_static_cache_headers(app):
    """Cache-Control for /static only. /sw.js, HTML, /healthz and the API
    set their own headers and are not touched here.

    - ?v=<version> URLs and the self-hosted fonts (stable names, never
      edited in place): cached for a year, immutable.
    - Sheet text under /static/data/: no-cache, edits must show at once.
    - Anything else under /static (unversioned): one hour.
    """
    static_prefix = (app.static_url_path or '/static').rstrip('/') + '/'

    @app.after_request
    def static_cache_control(response):
        path = request.path
        if not path.startswith(static_prefix) or response.status_code not in (200, 304):
            return response
        rel = path[len(static_prefix):]
        if rel.startswith('data/'):
            response.headers['Cache-Control'] = 'no-cache'
        elif request.args.get('v') or (rel.startswith('fonts/') and rel.endswith('.woff2')):
            response.headers['Cache-Control'] = _IMMUTABLE
        else:
            response.headers['Cache-Control'] = 'public, max-age=3600'
        return response


def _register_error_handlers(app):
    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        if request.path.startswith('/api/'):
            response = jsonify({'error': 'Security token missing or expired. Reload the page and try again.'})
            response.headers['Cache-Control'] = 'no-store'
            return response, 400
        return render_template(
            'errors/error.html',
            code=400,
            title='Form expired',
            message=(
                'This form expired or is missing its security token. '
                'Go back, reload the page, and try again.'
            ),
        ), 400

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            'errors/error.html',
            code=404,
            title='Page not found',
            message=(
                "That isn’t supposed to happen… we can’t find "
                "that page. Sorry about that."
            ),
        ), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template(
            'errors/error.html',
            code=500,
            title='Something went wrong',
            message=(
                "That isn’t supposed to happen… we’ve hit an "
                "error. Sorry about that."
            ),
        ), 500

    @app.errorhandler(413)
    def too_large(_error):
        return render_template(
            'errors/error.html',
            code=413,
            title='Request too large',
            message=(
                'That submission is larger than 1 MB, which is more than '
                'this app accepts. Try a shorter chord sheet, or go back '
                'and try again.'
            ),
        ), 413
