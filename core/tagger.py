"""
tagger.py
---------
JOB OF THIS FILE (and only this file): given a path to an audio file that
ALREADY EXISTS at its final location, write metadata/cover art/lyrics
into it - respecting which fields the user has chosen to edit.

IMPORTANT: This file does NOT rename or move files. That's a deliberate
separation - pipeline.py decides where a file goes and what it's named,
then hands the final path to this file just to fill in its tags. Keeping
"where does it live" and "what's written inside it" as separate concerns
means a bug in one never accidentally breaks the other.

WHY DIFFERENT FORMATS NEED DIFFERENT CODE:
Audio tag formats are NOT standardized across file types:
  - MP3 uses "ID3 frames" (e.g. TIT2 = title, TPE1 = artist)
  - FLAC and OGG use "Vorbis comments" (simple key-value pairs)
  - M4A/MP4 (iTunes-style) uses Apple's own atom names (e.g. '\\xa9nam')
This is an unavoidable fact about how these formats work - so instead of
pretending it's simple, we handle each clearly, in one place.
"""

import os

from mutagen.mp3 import MP3
from mutagen.id3 import ID3
from mutagen.id3._util import ID3NoHeaderError
from mutagen.id3._frames import TIT2, TPE1, TALB, TDRC, TRCK, APIC, USLT
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover


class TagFields:
    """
    A plain container representing which fields the user wants written,
    matching the checkboxes described in the app's design. Every field
    defaults to True (write everything) unless the caller says otherwise.
    """

    def __init__(self, title=True, artist=True, album=True, year=True,
                 track_number=True, cover=True, lyrics=True):
        self.title = title
        self.artist = artist
        self.album = album
        self.year = year
        self.track_number = track_number
        self.cover = cover
        self.lyrics = lyrics


def write_tags(filepath: str, metadata, cover_bytes, lyrics_text, fields: TagFields) -> list:
    """
    Writes tags into the file at `filepath`, based on what's in `metadata`
    (a TrackMetadata from metadata.py), `cover_bytes` (from coverart.py),
    and `lyrics_text` (from lyrics.py) - but only for fields marked True
    in `fields`.

    Returns a list of warning strings (empty list = no problems). This
    NEVER raises an exception for "unsupported format" - it returns a
    warning instead, since one file's tagging trouble should never crash
    the whole batch the user is processing.
    """
    warnings = []
    extension = os.path.splitext(filepath)[1].lower()

    try:
        if extension == ".mp3":
            _write_mp3(filepath, metadata, cover_bytes, lyrics_text, fields)
        elif extension == ".flac":
            _write_flac(filepath, metadata, cover_bytes, lyrics_text, fields)
        elif extension in (".m4a", ".mp4"):
            _write_mp4(filepath, metadata, cover_bytes, lyrics_text, fields)
        else:
            warnings.append(
                f"Unsupported format '{extension}' - file was renamed, "
                "but no tags could be written."
            )
    except Exception as e:
        # We deliberately catch anything unexpected here rather than let
        # it crash the batch - a single stubborn/corrupted file should
        # never stop the rest of the user's library from being processed.
        warnings.append(f"Failed to write tags: {e}")

    return warnings


# ---------------------------------------------------------------------------
# MP3 (ID3 tags)
# ---------------------------------------------------------------------------
def _write_mp3(filepath, metadata, cover_bytes, lyrics_text, fields):
    audio = MP3(filepath)

    try:
        tags = ID3(filepath)
    except ID3NoHeaderError:
        tags = ID3()  # file has no tags yet - start fresh

    # TIT2/TPE1/TALB/TDRC/TRCK are simple "one value" frames - plain
    # dict assignment correctly overwrites any existing value.
    if fields.title and metadata.title:
        tags["TIT2"] = TIT2(encoding=3, text=metadata.title)
    if fields.artist and metadata.artist:
        tags["TPE1"] = TPE1(encoding=3, text=metadata.artist)
    if fields.album and metadata.album:
        tags["TALB"] = TALB(encoding=3, text=metadata.album)
    if fields.year and metadata.year:
        tags["TDRC"] = TDRC(encoding=3, text=str(metadata.year))
    if fields.track_number and metadata.track_number:
        tags["TRCK"] = TRCK(encoding=3, text=str(metadata.track_number))

    # APIC (cover art) and USLT (lyrics) are DIFFERENT: MP3s can legally
    # contain multiple of each (e.g. several embedded images), so mutagen
    # tracks them by a more specific internal key than just "APIC"/"USLT".
    # Plain dict assignment (tags["APIC"] = ...) does NOT reliably replace
    # an existing one - it can add a SECOND frame alongside the old one,
    # leaving stale data still embedded in the file. We explicitly remove
    # every existing frame of that type first with delall(), THEN add the
    # new one, guaranteeing exactly one ends up in the file.
    if fields.cover and cover_bytes:
        tags.delall("APIC")
        tags.add(APIC(
            encoding=3, mime="image/jpeg", type=3,  # type 3 = front cover
            desc="Cover", data=cover_bytes
        ))
    if fields.lyrics and lyrics_text:
        tags.delall("USLT")
        tags.add(USLT(encoding=3, lang="eng", desc="", text=lyrics_text))

    tags.save(filepath)


# ---------------------------------------------------------------------------
# FLAC (Vorbis comments + embedded picture)
# ---------------------------------------------------------------------------
def _write_flac(filepath, metadata, cover_bytes, lyrics_text, fields):
    audio = FLAC(filepath)

    if fields.title and metadata.title:
        audio["title"] = metadata.title
    if fields.artist and metadata.artist:
        audio["artist"] = metadata.artist
    if fields.album and metadata.album:
        audio["album"] = metadata.album
    if fields.year and metadata.year:
        audio["date"] = str(metadata.year)
    if fields.track_number and metadata.track_number:
        audio["tracknumber"] = str(metadata.track_number)
    if fields.lyrics and lyrics_text:
        audio["lyrics"] = lyrics_text

    if fields.cover and cover_bytes:
        audio.clear_pictures()  # remove any old cover before adding the new one
        picture = Picture()
        picture.data = cover_bytes
        picture.type = 3  # front cover
        picture.mime = "image/jpeg"
        audio.add_picture(picture)

    audio.save()


# ---------------------------------------------------------------------------
# M4A / MP4 (Apple-style atoms)
# ---------------------------------------------------------------------------
def _write_mp4(filepath, metadata, cover_bytes, lyrics_text, fields):
    audio = MP4(filepath)

    if fields.title and metadata.title:
        audio["\xa9nam"] = [metadata.title]
    if fields.artist and metadata.artist:
        audio["\xa9ART"] = [metadata.artist]
    if fields.album and metadata.album:
        audio["\xa9alb"] = [metadata.album]
    if fields.year and metadata.year:
        audio["\xa9day"] = [str(metadata.year)]
    if fields.track_number and metadata.track_number:
        try:
            track_num = int(metadata.track_number)
            audio["trkn"] = [(track_num, 0)]  # (track, total) - total unknown
        except (ValueError, TypeError):
            pass  # non-numeric track number - just skip it, not worth failing over
    if fields.lyrics and lyrics_text:
        audio["\xa9lyr"] = [lyrics_text]
    if fields.cover and cover_bytes:
        audio["covr"] = [MP4Cover(cover_bytes, imageformat=MP4Cover.FORMAT_JPEG)]

    audio.save()


# ---------------------------------------------------------------------------
# Self-test: run directly against a real file to confirm tags get written.
# NOTE: this modifies the file you point it at - use a spare test copy!
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    from core.metadata import TrackMetadata

    if len(sys.argv) != 2:
        print("Usage: python -m core.tagger <path_to_a_TEST_copy_of_an_audio_file>")
        sys.exit(1)

    test_path = sys.argv[1]

    fake_metadata = TrackMetadata()
    fake_metadata.title = "Test Title"
    fake_metadata.artist = "Test Artist"
    fake_metadata.album = "Test Album"
    fake_metadata.year = "2024"
    fake_metadata.track_number = "1"

    fake_fields = TagFields()  # everything True by default

    print(f"Writing test tags into: {test_path}")
    result_warnings = write_tags(test_path, fake_metadata, None, "Test lyrics line.", fake_fields)

    if result_warnings:
        print("WARNINGS:")
        for w in result_warnings:
            print(f"  - {w}")
    else:
        print("SUCCESS - no warnings. Open the file in a music player to verify the tags.")