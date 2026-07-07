"""
coverart.py
-----------
JOB OF THIS FILE (and only this file): given a MusicBrainz release ID
(which metadata.py gave us), fetch the cover art image as raw bytes.

We use the Cover Art Archive - a free, non-profit image host run by the
same organization as MusicBrainz, specifically for this purpose. No API
key or login needed at all, just a plain HTTP request.
"""

from utils.network import fetch_bytes

RELEASE_GROUP_URL = "https://coverartarchive.org/release-group/{id}/front"
RELEASE_URL = "https://coverartarchive.org/release/{id}/front"


def fetch_cover_art(
    release_id: str | None,
    release_group_id: str | None,
    candidate_release_ids: list | None = None
) -> tuple:
    """
    Downloads front cover art, trying the most reliable source first and
    falling back through a list of alternatives before giving up.

    Order of attempts:
    1. The release-GROUP endpoint (pools art across every edition of this
       specific release, e.g. remasters/reissues of the same album).
    2. The primary release's own front image.
    3. Each additional candidate release this song appeared on (e.g. other
       albums/singles/compilations), in the order given, until one hits.

    Returns a tuple of (image_bytes, warning_message):
      - (bytes, None)  -> success
      - (None, None)   -> genuinely no cover art exists anywhere we checked
      - (None, "text") -> a real network problem happened (e.g. blocked
                          connection) - the caller should log this as a
                          warning so the user knows it's worth investigating,
                          rather than assuming the song just has no art.
    """
    attempts = []
    if release_group_id:
        attempts.append(RELEASE_GROUP_URL.format(id=release_group_id))
    if release_id:
        attempts.append(RELEASE_URL.format(id=release_id))
    for candidate_id in (candidate_release_ids or []):
        attempts.append(RELEASE_URL.format(id=candidate_id))

    for url in attempts:
        data, error = fetch_bytes(url)
        if data:
            return data, None

        if error:
            # A genuine network-level problem (blocked/timeout/SSL) will
            # almost certainly affect every remaining URL too, since they
            # all point to the same host. No point waiting through 6 more
            # failures identical to this one - stop here and report it.
            return None, f"Cover art lookup failed due to a network problem: {error}"

        # error is None and data is None -> a clean 404: this particular
        # release genuinely has no art. That's fine, move on and try
        # the next candidate release instead.

    return None, None  # tried everything, nothing exists - not an error


# ---------------------------------------------------------------------------
# Self-test: run directly with a release ID to confirm cover art downloads
# and save it as a real image file you can open and look at.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python -m core.coverart <release_id> <release_group_id> [candidate_id ...]")
        print("(pass 'none' for release_id or release_group_id if you don't have it)")
        sys.exit(1)

    rel_id = None if sys.argv[1].lower() == "none" else sys.argv[1]
    rel_group_id = None if sys.argv[2].lower() == "none" else sys.argv[2]
    candidates = sys.argv[3:]  # any remaining args are extra candidate release IDs

    print(f"Fetching cover art (release={rel_id}, release_group={rel_group_id}, "
          f"candidates={candidates})")
    image_bytes, warning = fetch_cover_art(rel_id, rel_group_id, candidates)

    if image_bytes:
        output_path = "test_cover.jpg"
        with open(output_path, "wb") as f:
            f.write(image_bytes)
        print(f"SUCCESS: saved {len(image_bytes)} bytes to {output_path}")
        print("Open that file to confirm it's a real image.")
    elif warning:
        print(f"WARNING: {warning}")
    else:
        print("No cover art found for this release (checked all candidates, none exist).")