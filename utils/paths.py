"""
paths.py
--------
JOB OF THIS FILE (and only this file): figure out the correct file path
to a bundled resource (like our logo/intro images), regardless of
whether the app is running from source right now, or from a packaged
.exe later.

WHY THIS MATTERS:
Right now, "assets/logo.png" simply lives next to the core/gui/utils
folders, so a relative path works fine. But once this app is packaged
with PyInstaller (a later step), bundled files get extracted to a
temporary folder at runtime, and their path is exposed through a special
`sys._MEIPASS` attribute that only exists in a frozen exe - never while
running from source. Centralizing this check in ONE function means every
other file just calls resource_path("assets/logo.png") and never has to
think about which situation it's running in.
"""

import os
import sys


def resource_path(relative_path: str) -> str:
    """
    Converts a path like "assets/logo.png" into a full, correct path -
    whether we're running from source or from a bundled .exe.
    """
    # sys._MEIPASS only exists at runtime inside a PyInstaller-frozen exe -
    # it's never part of the normal sys module, so we look it up safely
    # with a default rather than accessing it directly.
    frozen_base_path = getattr(sys, "_MEIPASS", None)

    if frozen_base_path is not None:
        base_path = frozen_base_path
    else:
        # Running from source - project root is one level up from utils/.
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    return os.path.join(base_path, relative_path)