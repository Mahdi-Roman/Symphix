"""
metadata.py
-----------
JOB OF THIS FILE (and only this file): given a MusicBrainz recording ID
(which we got from fingerprint.py's SongMatch), fetch clean, authoritative
metadata — proper title spelling/capitalization, artist, album, year, etc.

WHY WE NEED THIS SEPARATELY FROM fingerprint.py:
AcoustID is good at "what song is this" but its title/artist text can be
messy (pulled from whatever the original uploader typed). MusicBrainz is
a structured, community-maintained encyclopedia of music — its job is
specifically to hold clean, correct data. So: AcoustID finds the song,
MusicBrainz tells us the truth about it.
"""

import musicbrainzngs

from utils.config import APP_NAME, APP_VERSION, APP_CONTACT

# MusicBrainz asks every app using their free API to identify itself.
# This is just courtesy/rate-limiting, not a login or payment of any kind.
musicbrainzngs.set_useragent(APP_NAME, APP_VERSION, APP_CONTACT)


class TrackMetadata:
    """
    A plain container for the clean metadata we pull from MusicBrainz.
    Any field we couldn't find is left as None - the tagger.py file will
    later decide what to do about missing fields (just skip writing them).
    """

    def __init__(self):
        self.title: str | None = None
        self.artist: str | None = None
        self.album: str | None = None
        self.year: str | None = None
        self.track_number: str | None = None
        self.release_id: str | None = None  # used later to fetch cover art
        self.release_group_id: str | None = None  # more reliable for cover art
        self.candidate_release_ids: list = []  # other releases to try for cover art

    def __repr__(self):
        return (f"<TrackMetadata title={self.title!r} artist={self.artist!r} "
                f"album={self.album!r} year={self.year!r}>")


def fetch_metadata(recording_id: str) -> TrackMetadata | None:
    """
    Looks up a MusicBrainz recording by ID and returns a TrackMetadata
    object with the cleanest available data.

    Returns None if the lookup fails entirely (e.g. no internet, or the
    ID somehow doesn't exist) - the caller should log this as an error
    for that specific file and continue with whatever data it already has.
    """
    try:
        result = musicbrainzngs.get_recording_by_id(
            recording_id,
            includes=["artists", "releases", "media"]
        )
    except musicbrainzngs.WebServiceError:
        return None

    recording = result.get("recording")
    if not recording:
        return None

    meta = TrackMetadata()
    meta.title = recording.get("title")

    # Artist credit can technically have multiple artists (features,
    # collaborations). We join them with " & " for a clean single string.
    artist_credit = recording.get("artist-credit", [])
    artist_names = [
        part["artist"]["name"]
        for part in artist_credit
        if isinstance(part, dict) and "artist" in part
    ]
    if artist_names:
        meta.artist = " & ".join(artist_names)

    # A recording can appear on multiple releases (e.g. original album,
    # a "greatest hits" compilation, a reissue, etc.). We prefer the
    # EARLIEST one, since that's almost always the original studio album -
    # both the "correct" answer for the album name, and far more likely to
    # have cover art uploaded than an obscure compilation.
    releases = recording.get("release-list", [])
    if releases:
        def release_sort_key(release):
            date = release.get("date", "")
            return date if date else "9999"  # no date = sort last

        releases_sorted = sorted(releases, key=release_sort_key)
        release = releases_sorted[0]

        # Keep a short list of the OTHER releases this song appeared on
        # (up to 5), so coverart.py can try each one's front image in turn
        # if the primary pick has none. Order stays earliest-first, since
        # older releases are statistically more likely to be "the real
        # album" that collectors bothered to scan a cover for.
        meta.candidate_release_ids = [
            r.get("id") for r in releases_sorted[1:6] if r.get("id")
        ]
        meta.album = release.get("title")
        meta.release_id = release.get("id")

        # The recording lookup doesn't give us release-group info directly,
        # so we make one more small request specifically for that. This
        # costs a tiny bit of extra time but the release-group ID is what
        # makes cover art lookups reliable later.
        if meta.release_id:
            try:
                release_result = musicbrainzngs.get_release_by_id(
                    meta.release_id,
                    includes=["release-groups"]
                )
                release_group = release_result.get("release", {}).get("release-group", {})
                meta.release_group_id = release_group.get("id")
            except musicbrainzngs.WebServiceError:
                # Not a fatal problem - coverart.py can still fall back to
                # trying the plain release_id on its own.
                pass

        date = release.get("date", "")  # usually "YYYY-MM-DD" or just "YYYY"
        if date:
            meta.year = date.split("-")[0]

        # Track number lives inside the release's medium/track-list data
        media = release.get("medium-list", [])
        if media:
            tracks = media[0].get("track-list", [])
            if tracks:
                meta.track_number = tracks[0].get("number")

    return meta


# ---------------------------------------------------------------------------
# Self-test: run this file directly to try a lookup using a known
# recording ID (e.g. the one you got from testing fingerprint.py).
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python -m core.metadata <musicbrainz_recording_id>")
        sys.exit(1)

    rec_id = sys.argv[1]
    print(f"Looking up recording: {rec_id}")
    data = fetch_metadata(rec_id)

    if data:
        print(f"FOUND: {data}")
        print(f"Release ID: {data.release_id}")
        print(f"Release Group ID: {data.release_group_id}")
        print(f"Other candidate release IDs (fallback for cover art): {data.candidate_release_ids}")
    else:
        print("Could not fetch metadata for this recording ID.")