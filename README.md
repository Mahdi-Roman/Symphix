# Symphix

**Automatically enhance your music.** Symphix scans your audio files, identifies the song from the audio itself, and fills in accurate metadata, cover art, and lyrics — then saves a clean, properly named copy for you. No manual searching, no guesswork, no paid subscriptions.

---

## What it does

You point Symphix at a single file or an entire folder of songs. For each one, it:

1. **Listens to the actual audio** and identifies the song — even if the filename is a mess, the tags are wrong, or there are no tags at all.
2. **Looks up accurate metadata** — correct title, artist, album, year, and track number.
3. **Fetches the real cover art** for the song's original release.
4. **Finds the lyrics**, trying multiple sources for the best chance of success.
5. **Writes everything into the file** and renames it to a clean `Artist - Title.ext` format.
6. **Sorts the result** into a `Complete`, `No Cover`, `No Lyrics`, or `No Cover-Lyrics` folder, so you can see at a glance what's fully done and what might need a second look.

If a song can't be identified automatically, it's never silently guessed at or left half-edited — it's set aside, and you get a simple popup to type in the correct title and artist yourself (with the option to copy straight from the filename if it's already close).

## Features

- **Automatic song recognition** from the audio itself, via acoustic fingerprinting — not filename guessing.
- **Batch processing** for an entire music folder in one go, with a live, color-coded log of exactly what's happening to every file.
- **Selective editing** — checkboxes let you choose exactly which fields (title, artist, album, year, track number, cover art, lyrics) get touched, so you're never forced to overwrite something you want to keep.
- **Pause, resume, and abort** any batch mid-run, safely — the app always finishes whatever file it's currently on before stopping, so nothing is ever left half-written.
- **Manual entry fallback** for anything that can't be identified automatically, handled in one clean list rather than a popup-per-file.
- **Smart output sorting** into subfolders based on what was actually found, so incomplete results are never mixed in with fully finished ones.
- **Built-in Debug Console** for testing each part of the pipeline (identification, metadata, cover art, lyrics, tagging) individually — handy for troubleshooting a specific file without reprocessing an entire folder.
- **Crash-safe by design** — unexpected errors are caught, logged to a permanent file, and reported clearly instead of the app silently failing.
- **100% free to run.** Every service Symphix relies on is free and requires no payment or subscription of any kind.

## How it works, under the hood

Symphix is built entirely on free and open services:

| Purpose | Service |
|---|---|
| Audio fingerprinting | [Chromaprint](https://acoustid.org/chromaprint) |
| Song identification | [AcoustID](https://acoustid.org) |
| Metadata (title, artist, album, year) | [MusicBrainz](https://musicbrainz.org) |
| Cover art | [Cover Art Archive](https://coverartarchive.org) |
| Lyrics | [LRCLIB](https://lrclib.net) and [lyrics.ovh](https://lyrics.ovh) |

No paid APIs, no hidden costs, no data ever leaves your machine except the minimal lookups needed to identify a song and fetch its public metadata.

## Getting started

### Option 1: Download the app

Grab the latest `Symphix.exe` from the [releases](../../releases) — no installation, no Python required. Just run it.

### Option 2: Run from source

```bash
git clone <this repo>
cd symphix
pip install -r requirements.txt
python main.py
```

You'll also need [`fpcalc`](https://acoustid.org/chromaprint) placed in the `bin/` folder — this is what generates audio fingerprints locally before they're matched against AcoustID's database.

> **Note:** This project ships with a working AcoustID API key so it runs out of the box. If you fork this project for your own use at scale, consider [registering your own free key](https://acoustid.org/new-application) — it takes two minutes and keeps things running smoothly for everyone.

## Built with

- **Python** + **PySide6** (Qt) for a native, modern desktop UI
- **mutagen** for reading and writing audio tags across formats
- **requests** for all API communication

Symphix currently supports **MP3, FLAC, and M4A/MP4** files.

## Project structure

The codebase is deliberately organized so each piece has exactly one job — useful if you want to dig in, fix something, or extend it:

```
core/       identification, metadata, cover art, lyrics, tagging, and the pipeline that ties them together
gui/        the application window, dialogs, styling, and splash screen
workers/    background threading, so the app never freezes during processing
utils/      shared helpers - config, logging, crash reporting, file paths
```

## License

Copyright (C) 2026 Mahdi Elhaei ~R0m4n

Symphix is licensed under the GNU General Public License v3.0.

See the [LICENSE](LICENSE) file for the full license text.

## Author

Made by [Mahdi Elhaei ~R0m4n][def] — feel free to open an issue or reach out with suggestions.

 
[def]: https://github.com/Mahdi-R0mAn 