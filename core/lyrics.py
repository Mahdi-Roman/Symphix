"""
lyrics.py
---------
JOB OF THIS FILE (and only this file): given an artist and title, try to
find the song's lyrics as plain text.

WHY TWO PROVIDERS:
No single free lyrics source has great coverage on its own. We try them
in order, and use whichever one actually has the song:

  1. LRCLIB (https://lrclib.net) - free, no key/signup needed, no rate
     limit, ~3 million community-contributed songs. Our primary source.
  2. lyrics.ovh - free, no key needed, smaller catalog. Backup only.

DETAILED REPORTING:
Every attempt (not just the final outcome) is recorded in a list, so the
app's log can show exactly what happened - e.g. "LRCLIB: not found",
"lyrics.ovh: SUCCESS" - instead of one vague final message. This is the
same level of transparency we built into coverart.py's error handling.
"""

from urllib.parse import quote
from utils.network import fetch_json

LRCLIB_SEARCH_URL = "https://lrclib.net/api/search?track_name={title}&artist_name={artist}"
LYRICS_OVH_URL = "https://api.lyrics.ovh/v1/{artist}/{title}"


def _fetch_from_lrclib(artist: str, title: str) -> tuple:
    """Tries LRCLIB's search endpoint. Returns (lyrics, error)."""
    url = LRCLIB_SEARCH_URL.format(artist=quote(artist), title=quote(title))
    data, error = fetch_json(url)

    if error:
        return None, error

    # The search endpoint returns a LIST of possible matches (best first).
    # We take the first result that actually has plain lyrics text -
    # some entries are instrumental tracks and legitimately have none.
    if data and isinstance(data, list):
        for result in data:
            lyrics = result.get("plainLyrics")
            if lyrics:
                return lyrics.strip(), None

    return None, None  # no match with usable lyrics


def _fetch_from_lyrics_ovh(artist: str, title: str) -> tuple:
    """Tries lyrics.ovh as a fallback. Returns (lyrics, error)."""
    url = LYRICS_OVH_URL.format(artist=quote(artist), title=quote(title))
    data, error = fetch_json(url)

    if error:
        return None, error

    if data and "lyrics" in data:
        return data["lyrics"].strip(), None

    return None, None


# Each entry is (display_name, function). The display_name is what shows
# up in the log, so the user can tell exactly which service was tried.
# Adding a third provider later is just: write one function, add one line here.
_PROVIDERS = [
    ("LRCLIB", _fetch_from_lrclib),
    ("lyrics.ovh", _fetch_from_lyrics_ovh),
]


def fetch_lyrics(artist: str, title: str) -> tuple:
    """
    Tries each lyrics provider in order until one succeeds.

    Returns a tuple of (lyrics_text, attempts):

      lyrics_text: the found lyrics (str), or None if nothing worked.

      attempts: a list of dicts, ONE PER PROVIDER TRIED, each shaped like:
          {"provider": "LRCLIB", "result": "success", "message": None}
          {"provider": "LRCLIB", "result": "not_found", "message": None}
          {"provider": "LRCLIB", "result": "error", "message": "..."}

      This lets the caller (the log window, eventually) print a precise
      line for every provider - which succeeded, which failed, and why -
      instead of one vague summary.
    """
    attempts = []

    for name, provider_func in _PROVIDERS:
        lyrics, error = provider_func(artist, title)

        if lyrics:
            attempts.append({"provider": name, "result": "success", "message": None})
            return lyrics, attempts

        if error:
            attempts.append({"provider": name, "result": "error", "message": error})
            # Different providers are different websites entirely - one
            # being blocked/down doesn't mean the next one will be too,
            # so we keep going instead of giving up immediately.
        else:
            attempts.append({"provider": name, "result": "not_found", "message": None})

    return None, attempts


def format_attempts_for_log(attempts: list) -> list:
    """
    Converts the raw `attempts` list from fetch_lyrics() into ready-to-log
    text lines, e.g.:
        "LRCLIB: not found"
        "lyrics.ovh: SUCCESS"
        "LRCLIB: network error - Connection refused/blocked - ..."

    Keeping this formatting logic here (not duplicated in the GUI later)
    means the log window just asks for lines and prints them - it doesn't
    need to know anything about how lyrics lookups work internally.
    """
    lines = []
    for attempt in attempts:
        provider = attempt["provider"]
        result = attempt["result"]
        if result == "success":
            lines.append(f"{provider}: SUCCESS")
        elif result == "not_found":
            lines.append(f"{provider}: not found")
        elif result == "error":
            lines.append(f"{provider}: network error - {attempt['message']}")
    return lines


# ---------------------------------------------------------------------------
# Self-test: run directly with an artist and title to try a real lookup.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print('Usage: python -m core.lyrics "<artist>" "<title>"')
        sys.exit(1)

    test_artist = sys.argv[1]
    test_title = sys.argv[2]
    print(f"Looking up lyrics for: {test_artist} - {test_title}\n")

    lyrics_text, attempts = fetch_lyrics(test_artist, test_title)

    print("Attempt log:")
    for line in format_attempts_for_log(attempts):
        print(f"  {line}")

    print()
    if lyrics_text:
        print(f"FINAL RESULT: SUCCESS - first 200 characters:\n{lyrics_text[:200]}...")
    else:
        print("FINAL RESULT: No lyrics found anywhere (see attempt log above for why).")