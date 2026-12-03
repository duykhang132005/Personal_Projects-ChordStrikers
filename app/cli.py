import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from . import db
from .models import User


@click.command('reset-password')
@click.argument('username')
@with_appcontext
def reset_password_command(username):
    """Set a new password for USERNAME."""
    name = (username or '').strip()
    user = User.query.filter_by(username=name).first() if name else None
    if user is None:
        raise click.ClickException(f'User {name!r} not found.')

    password = click.prompt('New password', hide_input=True, confirmation_prompt=True)
    if not password:
        raise click.ClickException('Password cannot be empty.')
    if len(password) < 8:
        raise click.ClickException('Password must be at least 8 characters.')

    user.password_hash = generate_password_hash(password)
    db.session.commit()
    click.echo(f'Reset password for {user.username}.')


def register_cli(app):
    app.cli.add_command(reset_password_command)
