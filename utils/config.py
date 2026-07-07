"""
config.py
---------
This file holds settings that many other parts of the app need to know about.

WHY THIS FILE EXISTS (the lesson):
Instead of typing your API key or output folder directly inside fingerprint.py
or tagger.py, we put it here ONCE. Every other file just asks config.py for
the value. If you ever need to change your API key, or change where files get
saved, you edit exactly ONE line, in exactly ONE file. This is a very common
and important pattern called "centralized configuration."
"""

import json
import os

# ---------------------------------------------------------------------------
# STEP 1: Paste your free AcoustID API key here.
# Get one at https://acoustid.org/api-key (free, just requires an email login)
# ---------------------------------------------------------------------------
ACOUSTID_API_KEY = "Od1jzSN987"

# A friendly name your app sends to MusicBrainz. MusicBrainz asks that every
# app identify itself politely (no login/payment needed, just courtesy).
APP_NAME = "Symphix"
APP_VERSION = "0.1"
APP_CONTACT = "oh@nah.com"  # any email, just used for their logs

# Shown as a clickable link on the splash screen and in the main window's
# footer. Update this one line if it ever needs to change.
GITHUB_URL = "https://github.com/Mahdi-Roman"

# ---------------------------------------------------------------------------
# Where should finished files be saved by default, and where do we
# remember that choice between app runs?
#
# WHY THIS ISN'T JUST "next to the app" ANYMORE:
# The old approach (a settings.json file placed relative to this script)
# works fine running from source, but breaks once packaged into a .exe:
# a frozen exe extracts its bundled files into a TEMPORARY folder that
# gets wiped and recreated on every launch, so anything "saved" there
# would silently vanish every single time the app closes.
#
# The fix is to use the operating system's real, permanent location for
# this kind of thing - the same place any well-behaved installed app
# keeps its settings, completely separate from wherever the app's own
# program files happen to live.
# ---------------------------------------------------------------------------
import sys


def get_app_data_dir() -> str:
    """
    Returns the correct persistent settings folder for the current OS,
    creating it if it doesn't exist yet:
      Windows -> %APPDATA%\\Symphix
      macOS   -> ~/Library/Application Support/Symphix
      Linux   -> ~/.config/Symphix
    PUBLIC (no leading underscore) because utils/crash_log.py also uses
    this same folder to store crash logs alongside settings.json.
    """
    if sys.platform == "win32":
        base = os.getenv("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.getenv("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")

    app_dir = os.path.join(base, "Symphix")
    os.makedirs(app_dir, exist_ok=True)
    return app_dir


_SETTINGS_FILE = os.path.join(get_app_data_dir(), "settings.json")

_DEFAULT_SETTINGS = {
    "output_folder": os.path.join(os.path.expanduser("~"), "Music", "Tagged")
}


def load_settings() -> dict:
    """
    Reads settings.json if it exists, otherwise returns sensible defaults.
    Returning a plain dictionary keeps this simple — no databases needed.
    """
    if os.path.exists(_SETTINGS_FILE):
        with open(_SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return dict(_DEFAULT_SETTINGS)


def save_settings(settings: dict) -> None:
    """Writes the given settings dictionary to settings.json."""
    with open(_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


def get_output_folder() -> str:
    """Convenience function: just get the current output folder."""
    return load_settings().get("output_folder", _DEFAULT_SETTINGS["output_folder"])


def set_output_folder(new_folder: str) -> None:
    """Convenience function: update just the output folder and save it."""
    settings = load_settings()
    settings["output_folder"] = new_folder
    save_settings(settings)