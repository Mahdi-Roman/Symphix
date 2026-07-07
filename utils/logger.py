"""
logger.py
---------
JOB OF THIS FILE (and only this file): look at a plain text log message
(like "WARNING: could not find lyrics") and decide which severity level
it represents - "info", "success", "warning", or "error".

WHY THIS IS SEPARATE FROM main_window.py's append_log():
pipeline.py produces plain text messages with no built-in concept of
color - it doesn't (and shouldn't) know anything about the GUI. Something
has to bridge "here's a sentence" to "here's what color it should be."
Keeping that decision in one shared file means BOTH the main window's
log box AND the debug console (or anything else we build later) can
classify messages exactly the same way, without duplicating the rules.
"""


def classify_log_level(message: str) -> str:
    """
    Returns "error", "warning", "success", or "info" based on keywords
    that pipeline.py's log messages consistently use. This is intentionally
    simple pattern-matching, not anything fancy - it just needs to match
    the handful of phrasings pipeline.py actually produces.

    ORDER MATTERS HERE: a message like "Failed to find lyrics for this
    song" contains both "failed" AND "found" - we want that classified
    as a mild warning (a normal, expected miss), not a harsh red error.
    So we check for genuine failure prefixes FIRST and narrowly, before
    the broader "failed"/"could not" catch-all further down.
    """
    lower = message.lower()

    # Genuine hard failures - pipeline.py prefixes these explicitly.
    if lower.startswith("error") or "unexpected error" in lower:
        return "error"

    # Explicit warnings, and ordinary "didn't find anything" misses -
    # both are notable but NOT failures of the app itself.
    if (lower.startswith("warning")
            or "failed to find" in lower
            or "could not" in lower
            or "no cover art found" in lower
            or "no lyrics found" in lower):
        return "warning"

    if any(phrase in lower for phrase in (
        "identified as", "success", "saved as", "done", "cover art found."
    )):
        return "success"

    return "info"