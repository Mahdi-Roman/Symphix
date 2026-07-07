"""
pipeline.py
-----------
JOB OF THIS FILE (and only this file): coordinate the other core/ files
into ONE clean process for a single song file. Nothing in here talks to
AcoustID, MusicBrainz, or the filesystem's raw details directly - it just
calls the functions that already know how to do those things, in the
right order, and decides what to do based on their results.

Think of this file as the "conductor" of an orchestra: it doesn't play
any instrument itself, it just tells each section when to play.

THE RULE THIS FILE ENFORCES (as discussed):
- If a song's title/artist can't be identified at all -> mark it UNKNOWN,
  do not rename or tag it. It waits for the user to type in title/artist
  manually later.
- If a song CAN be identified -> ALWAYS rename it to "Artist - Title.ext",
  no matter what else succeeds or fails (missing cover art, missing
  lyrics, a network hiccup) - partial success still counts as success
  for the purposes of renaming.
"""

import os
import shutil

from core.fingerprint import identify_song
from core.metadata import fetch_metadata
from core.coverart import fetch_cover_art
from core.lyrics import fetch_lyrics, format_attempts_for_log
from core.tagger import write_tags, TagFields
from utils.filenames import build_output_filename


class ProcessResult:
    """
    A plain container summarizing what happened to one file. The GUI
    (built later) will use this to decide what color-coded log lines to
    show, and whether this file should show up in the "unknown" list.
    """

    def __init__(self, progress_callback=None):
        self.original_path: str | None = None
        self.success: bool = False        # False only for files we couldn't identify at all
        self.unknown: bool = False        # True if this file needs manual title/artist entry
        self.skipped: bool = False        # True if the user chose to skip this file in the popup
        self.output_path: str | None = None     # where the (possibly renamed) file ended up
        self.log_lines: list = []         # every notable event, in order (full history)
        self.artist: str | None = None    # filled in once identified - used for summaries
        self.title: str | None = None     # filled in once identified - used for summaries
        # These stay None if cover/lyrics weren't requested (checkbox off)
        # or couldn't be attempted at all. They become True/False only
        # when we actually tried - this lets the batch summary correctly
        # report "N songs missing cover art" without counting files where
        # the user never asked for cover art in the first place.
        self.cover_found: bool | None = None
        self.lyrics_found: bool | None = None
        self._callback = progress_callback  # called immediately for each new log line

    def log(self, message: str):
        self.log_lines.append(message)
        if self._callback:
            # This is what makes logging feel LIVE instead of appearing
            # all at once at the end - whoever is watching (a terminal
            # print, or later, the GUI's log box) finds out the instant
            # something happens, not after the whole file is done.
            self._callback(message)


def process_file(filepath: str, output_folder: str, fields: TagFields,
                  manual_title: str | None = None, manual_artist: str | None = None,
                  progress_callback=None) -> ProcessResult:
    """
    Runs the full pipeline on one song file.

    manual_title/manual_artist: when provided (from the manual-entry popup
    for a previously "unknown" file), we skip fingerprinting entirely and
    use these directly - this is how re-processing unknown files works.

    progress_callback: an optional function that takes one string argument.
    If provided, it gets called IMMEDIATELY every time there's something
    new to report (e.g. "Identifying song...", "Cover art found.") - this
    is what makes log output appear live instead of all at once at the end.
    Pass a plain print function to see this in a terminal, or (later) a
    function that appends a line to the GUI's log box.

    Returns a ProcessResult describing exactly what happened.
    """
    result = ProcessResult(progress_callback)
    result.original_path = filepath
    os.makedirs(output_folder, exist_ok=True)

    # ------------------------------------------------------------------
    # STEP 1: Identify the song (skip this if the user already told us)
    # ------------------------------------------------------------------
    title = manual_title
    artist = manual_artist
    recording_id = None

    if not title or not artist:
        result.log("Identifying song via audio fingerprint...")
        try:
            match = identify_song(filepath)
        except RuntimeError as e:
            # A RuntimeError here means something like "fpcalc not found"
            # or "AcoustID's server is down" - a real infrastructure
            # problem, not just "this song is obscure." We still mark
            # the file unknown so the user can handle it manually, but
            # we make the reason very clear in the log.
            result.log(f"ERROR during fingerprinting: {e}")
            match = None

        if match is None:
            result.log("Could not confidently identify this song.")
            result.unknown = True
            return result

        title = match.title
        artist = match.artist
        recording_id = match.recording_id
        result.log(f"Identified as: {artist} - {title} (confidence {match.score:.0%})")

    # Record title/artist on the result now - covers BOTH the fingerprinted
    # case above and the manual-entry case (where they were passed in
    # directly and this whole `if` block was skipped). Every summary/log
    # message from here on can rely on result.title/result.artist existing.
    result.title = title
    result.artist = artist

    # ------------------------------------------------------------------
    # STEP 2: Fetch clean metadata (only possible if we have a recording_id,
    # i.e. this came from fingerprinting rather than manual entry)
    # ------------------------------------------------------------------
    metadata = None
    if recording_id:
        result.log("Fetching metadata from MusicBrainz...")
        metadata = fetch_metadata(recording_id)
        if metadata is None:
            result.log("Fetching metadata: FAILED (no extended metadata found). "
                       "Continuing with just title/artist.")
        else:
            result.log("Fetching metadata: DONE")
            result.log(
                f"Metadata found: Album='{metadata.album}', "
                f"Year='{metadata.year}', Track='{metadata.track_number}'"
            )

    # Build a minimal metadata object if we don't have one yet - this
    # covers BOTH the manual-entry case, and the case where MusicBrainz
    # lookup failed above but we still know title/artist from fingerprinting.
    if metadata is None:
        from core.metadata import TrackMetadata
        metadata = TrackMetadata()

    # Always make sure title/artist are set, even in manual entry mode.
    metadata.title = title
    metadata.artist = artist

    # ------------------------------------------------------------------
    # STEP 3: Fetch cover art (only if the user wants it written, and we
    # have the IDs needed to look it up)
    # ------------------------------------------------------------------
    cover_bytes = None
    if fields.cover:
        if metadata.release_id:
            result.log("Fetching cover art...")
            cover_bytes, cover_warning = fetch_cover_art(
                metadata.release_id, metadata.release_group_id, metadata.candidate_release_ids
            )
            if cover_warning:
                result.log(f"WARNING: {cover_warning}")
            elif cover_bytes is None:
                result.log("No cover art found for this song.")
            else:
                result.log("Cover art found.")
        else:
            result.log("Skipping cover art lookup - no release information available.")
        result.cover_found = bool(cover_bytes)

    # ------------------------------------------------------------------
    # STEP 4: Fetch lyrics (only if the user wants it written)
    # ------------------------------------------------------------------
    lyrics_text = None
    if fields.lyrics and title and artist:
        result.log("Fetching lyrics...")
        lyrics_text, attempts = fetch_lyrics(artist, title)
        for line in format_attempts_for_log(attempts):
            result.log(f"  Lyrics [{line}]")
        if lyrics_text is None:
            result.log("Failed to find lyrics for this song.")
        result.lyrics_found = bool(lyrics_text)

    # ------------------------------------------------------------------
    # STEP 5: Build the final filename and copy the file into place.
    # THIS ALWAYS HAPPENS once we reach this point - even if cover art
    # and lyrics both failed above, we still know title+artist, so the
    # rename proceeds regardless.
    #
    # Files are sorted into one of FOUR subfolders based on what was
    # actually found:
    #   - "Complete"        - cover art AND lyrics both found (or weren't
    #                         requested at all - an unchecked field was
    #                         never "missing", the user just didn't want it)
    #   - "No Cover"        - cover art missing, lyrics found
    #   - "No Lyrics"       - lyrics missing, cover art found
    #   - "No Cover-Lyrics" - BOTH missing
    # ------------------------------------------------------------------
    cover_missing = (result.cover_found is False)
    lyrics_missing = (result.lyrics_found is False)

    if cover_missing and lyrics_missing:
        subfolder = "No Cover-Lyrics"
    elif cover_missing:
        subfolder = "No Cover"
    elif lyrics_missing:
        subfolder = "No Lyrics"
    else:
        subfolder = "Complete"

    destination_folder = os.path.join(output_folder, subfolder)
    os.makedirs(destination_folder, exist_ok=True)

    extension = os.path.splitext(filepath)[1].lstrip(".")
    new_filename = build_output_filename(artist, title, extension)
    output_path = os.path.join(destination_folder, new_filename)

    # Avoid silently overwriting a different song that happened to
    # produce the same filename - append a number instead.
    output_path = make_unique_path(output_path)

    shutil.copy2(filepath, output_path)
    result.log(f"Saved as: {subfolder}/{os.path.basename(output_path)}")

    # ------------------------------------------------------------------
    # STEP 6: Write tags into the new copy (never the original file).
    # ------------------------------------------------------------------
    result.log("Writing tags...")
    tag_warnings = write_tags(output_path, metadata, cover_bytes, lyrics_text, fields)
    for warning in tag_warnings:
        result.log(f"WARNING: {warning}")

    result.output_path = output_path
    result.success = True
    return result


def make_unique_path(path: str) -> str:
    """
    If `path` already exists, appends " (2)", " (3)", etc. before the
    extension until we find one that doesn't - so we never silently
    overwrite a different song that happened to produce the same
    "Artist - Title.ext" name (e.g. two different live recordings of
    the same song). PUBLIC (no leading underscore) because main_window.py
    also uses this when copying skipped/unidentified files, so both
    places avoid the same overwrite problem with one shared function.
    """
    if not os.path.exists(path):
        return path

    base, ext = os.path.splitext(path)
    counter = 2
    while True:
        candidate = f"{base} ({counter}){ext}"
        if not os.path.exists(candidate):
            return candidate
        counter += 1


# ---------------------------------------------------------------------------
# Self-test: run the ENTIRE pipeline on a real file, end to end.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("Usage: python -m core.pipeline <input_file> <output_folder>")
        sys.exit(1)

    input_file = sys.argv[1]
    out_folder = sys.argv[2]

    all_fields = TagFields()  # everything enabled

    print("Processing...\n")
    outcome = process_file(input_file, out_folder, all_fields, progress_callback=print)

    print()
    if outcome.unknown:
        print("RESULT: UNKNOWN - would be sent to manual entry popup.")
    elif outcome.success:
        print(f"RESULT: SUCCESS - saved to {outcome.output_path}")
    else:
        print("RESULT: FAILED unexpectedly.")