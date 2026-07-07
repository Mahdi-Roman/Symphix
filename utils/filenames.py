"""
filenames.py
------------
JOB OF THIS FILE (and only this file): build the final "Artist - Title.ext"
filename, made SAFE for the actual filesystem.

WHY THIS NEEDS ITS OWN LOGIC:
Windows (and other systems) forbid certain characters in filenames:
    \\  /  :  *  ?  "  <  >  |
A song title like "Alice: A Wonderland Story?" would crash a naive rename.
This file's only job is turning a raw artist/title into something safe to
actually save to disk, so tagger.py and pipeline.py don't have to think
about filesystem rules at all.
"""

import re

# Any of these characters get replaced - they're illegal in Windows
# filenames, and removing them keeps things simple and cross-platform.
_ILLEGAL_CHARS_PATTERN = re.compile(r'[\\/:*?"<>|]')


def sanitize_filename_part(text: str) -> str:
    """
    Cleans a single piece of text (an artist name, or a title) so it's
    safe to use inside a filename. Illegal characters become nothing
    (removed) rather than replaced with underscores, since "Don't Worry:
    Be Happy" reading as "Don't Worry Be Happy" looks cleaner than
    "Don't Worry_ Be Happy".
    """
    cleaned = _ILLEGAL_CHARS_PATTERN.sub("", text)
    cleaned = cleaned.strip()
    return cleaned


def build_output_filename(artist: str, title: str, extension: str) -> str:
    """
    Builds the final filename in the required "Artist - Title.ext" format.

    `extension` should be passed WITHOUT a leading dot (e.g. "mp3", not
    ".mp3") - we add the dot here, so callers don't have to remember
    whether they already included one.
    """
    safe_artist = sanitize_filename_part(artist)
    safe_title = sanitize_filename_part(title)
    return f"{safe_artist} - {safe_title}.{extension.lstrip('.')}"


# ---------------------------------------------------------------------------
# Self-test: run directly to see a few example inputs turned into safe
# filenames, including ones with illegal characters to prove the cleanup works.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    examples = [
        ("Bobby McFerrin", "Don't Worry, Be Happy", "mp3"),
        ("AC/DC", "Highway to Hell", "flac"),
        ('Weird: Al" Yankovic', "Eat It?", "m4a"),
    ]
    for artist, title, ext in examples:
        result = build_output_filename(artist, title, ext)
        print(f"{artist!r} + {title!r} -> {result!r}")