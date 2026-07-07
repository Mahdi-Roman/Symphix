"""
fingerprint.py
--------------
JOB OF THIS FILE (and only this file): given a path to an audio file,
figure out what song it is.

It does NOT rename files, fetch cover art, or touch the GUI. Keeping it this
narrow means you can test it completely on its own, and if AcoustID ever
changes their API, this is the only file you'd need to open.

THE CONCEPT:
An audio "fingerprint" is a compact summary of what a song sounds like
(its melody, rhythm, etc.) - NOT the file's raw bytes. Two different MP3s
of the same song (different bitrate, different metadata) produce a very
similar fingerprint, which is how this works even on old/renamed/stripped
files.

We use two free tools together:
  1. Chromaprint (via the 'acoustid' library) generates the fingerprint.
  2. AcoustID's free web service matches that fingerprint against millions
     of known songs and tells us the likely title/artist/confidence score.
"""

import os

import acoustid

from utils.config import ACOUSTID_API_KEY
from utils.paths import resource_path

# ---------------------------------------------------------------------------
# BUNDLING fpcalc.exe (instead of relying on it being separately installed)
#
# Until now, fingerprinting depended on fpcalc.exe being installed
# separately and added to the system PATH - fine for development on your
# own machine, but a packaged .exe can't assume that's true on any
# machine it runs on. Instead, we ship our OWN copy of fpcalc.exe inside
# the project (bin/fpcalc.exe) and tell pyacoustid to use THAT specific
# file, via the "FPCALC" environment variable it checks before falling
# back to searching PATH. resource_path() (from utils/paths.py) makes
# sure this resolves correctly whether we're running from source right
# now, or from a frozen exe later.
# ---------------------------------------------------------------------------
FPCALC_PATH = resource_path("bin/fpcalc.exe")
os.environ["FPCALC"] = FPCALC_PATH


class SongMatch:
    """
    A simple container (no fancy database, just a plain object) that holds
    one possible match result. Using a class like this instead of passing
    around raw dictionaries makes the rest of the code easier to read:
    you can write `match.title` instead of `match["title"]` everywhere.
    """

    def __init__(self, title: str, artist: str, score: float, recording_id: str):
        self.title = title
        self.artist = artist
        self.score = score                # 0.0 to 1.0, how confident AcoustID is
        self.recording_id = recording_id  # used later to fetch metadata/cover art

    def __repr__(self):
        return f"<SongMatch '{self.artist} - {self.title}' score={self.score:.2f}>"


def identify_song(filepath: str) -> SongMatch | None:
    """
    Attempts to identify the song at `filepath`.

    Returns a SongMatch object if a confident match was found,
    or None if the song could not be identified (caller should treat
    this file as "unknown" and hand it to the manual-entry flow later).
    """
    # We deliberately do the fingerprinting and the API lookup as TWO
    # separate steps (rather than the simpler acoustid.match() shortcut)
    # so we can inspect AcoustID's raw response ourselves. The shortcut
    # only ever reports a generic "status: error" with no explanation,
    # which is genuinely unhelpful when something actually goes wrong -
    # this way, whatever real reason AcoustID gives us gets surfaced.
    if not os.path.isfile(FPCALC_PATH):
        raise RuntimeError(
            f"Bundled fpcalc.exe was not found at: {FPCALC_PATH}\n"
            "Make sure fpcalc.exe is placed in the project's 'bin' folder."
        )

    try:
        duration, fingerprint = acoustid.fingerprint_file(filepath)
    except acoustid.NoBackendError:
        raise RuntimeError(
            f"Could not run the bundled fpcalc.exe at: {FPCALC_PATH}\n"
            "The file may be missing, corrupted, or blocked by antivirus software."
        )
    except acoustid.FingerprintGenerationError:
        # This usually means the file is corrupted or an unsupported format.
        return None

    try:
        response = acoustid.lookup(ACOUSTID_API_KEY, fingerprint, duration, meta="recordings")
    except acoustid.WebServiceError as e:
        # A connection-level failure (offline, DNS, timeout) - pyacoustid's
        # own message is reasonably clear for these, so we pass it through.
        raise RuntimeError(f"AcoustID web service error: {e}")

    if response.get("status") != "ok":
        # THIS is the improvement: pull the real reason straight out of
        # AcoustID's response instead of a vague summary.
        error_info = response.get("error", {})
        message = error_info.get("message", "no further detail provided")
        code = error_info.get("code", "unknown")
        raise RuntimeError(f"AcoustID returned an error (code {code}): {message}")

    best_match = None
    for score, recording_id, title, artist in acoustid.parse_lookup_result(response):
        # Results come back ordered best-first, but we double check
        # to be safe, and skip any result missing basic info.
        if title is None or artist is None:
            continue
        if best_match is None or score > best_match.score:
            best_match = SongMatch(title, artist, score, recording_id)

    # We only trust matches above a confidence threshold. Below this,
    # it's often a wrong or misleading guess, so we treat it as unknown
    # rather than tagging a song with the wrong name.
    CONFIDENCE_THRESHOLD = 0.5
    if best_match and best_match.score >= CONFIDENCE_THRESHOLD:
        return best_match

    return None


# ---------------------------------------------------------------------------
# This block only runs if you execute this file DIRECTLY (python fingerprint.py)
# It will NOT run when other files import identify_song() from this module.
# This is a standard Python pattern for adding a quick self-test to any file.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python fingerprint.py <path_to_song_file>")
        sys.exit(1)

    test_file = sys.argv[1]
    print(f"Identifying: {test_file}")
    result = identify_song(test_file)

    if result:
        print(f"MATCH FOUND: {result}")
        print(f"Recording ID (for testing metadata.py): {result.recording_id}")
    else:
        print("No confident match found — this file would go to 'unknown'.")