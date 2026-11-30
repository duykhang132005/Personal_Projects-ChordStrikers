# ChordStrikers

**ChordStrikers** is a free chord sheet app for musicians. Write songs with chords inline, then read, transpose, and practice them on your phone or computer, with no paywalls or ads. Vietnamese lyrics display properly, and search ignores accents, so a plain spelling still finds a Vietnamese title.

**Try it live:** [duykhang132005.pythonanywhere.com](https://duykhang132005.pythonanywhere.com)

---

## Features

### Find songs
- **Explore** with three tabs: *Your scores*, *Your favorites*, and the *Entire library*.
- **Search** by song or artist, author username, or key. Accents are optional.
- **Sort** A to Z or Newest.
- Album cover art fetched automatically from iTunes.

### Read and play
- **Transpose** up or down by semitones, with a sharp or flat preference.
- **Simplify** turns complex chords like `Cmaj7` or `F#m7/C#` into easier ones (`C`, `F#m/C#`).
- **Chord diagrams:** tap or hover a chord to see a guitar fret diagram.
- **Adaptive layout** fits a sheet into one or more columns, with bigger or smaller text (A- / A+). Reset puts transpose and text size back to the original.
- **Autoscroll** with adjustable speed.
- **Perform mode:** a big, clean view that starts autoscrolling right away and keeps the screen awake. Adjust scroll speed with - and +, use Pause, Back, and Ahead, or tap the sheet to pause.
- **Practice tools:** a built-in metronome with tap tempo and a microphone tuner.
- **Backing track** link that searches YouTube for the song.

### Keep and share
- **Offline favorites:** star a sheet (*Save offline*) so it opens even with bad or no signal.
- **Share links** keep your transpose, sharps/flats, and simplify choices using your phone's share menu or a copied link.
- **Print / Export PDF** and **Plain Text** download.
- Your transpose, simplify, text size, and scroll speed are remembered per song on your device.

### Write and customize
- **Classic editor:** type lyrics with chords in square brackets, like `A[G]mazing [G7]grace, how [C]sweet the [G]sound`.
- **Touch editor** for phones: tap a word and drop a chord on it.
- **Accounts and themes:** register or sign in to manage your sheets, and switch between Default, Wooden, and Limelight themes in the Account card.

---

## How to write a chord sheet

Put each chord in square brackets right before the syllable it falls on:

```text
Verse 1:
A[G]mazing [G7]grace, how [C]sweet the [G]sound
That saved a wretch like [D]me
```

See the [chord format guide](docs/chord_format_guide.md) for the full formatting guide.

---

## Install it on your phone

You can add ChordStrikers to your home screen so it opens like an app. Open the [live site](https://duykhang132005.pythonanywhere.com), then:

- **iPhone or iPad (Safari):** tap Share, then **Add to Home Screen**.
- **Android (Chrome):** open the menu, then **Install app** or **Add to Home screen**.

Sign in and star a few sheets so they are ready offline. On iPhone, the home-screen app often cannot use the microphone; if the tuner is blocked, open the page in Safari instead.

---

## License

Licensed under the [MIT License](LICENSE).
