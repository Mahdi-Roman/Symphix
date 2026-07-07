"""
no_console.py
--------------
JOB OF THIS FILE (and only this file): stop Windows from briefly
flashing a console window every time the app spawns a subprocess (like
fpcalc.exe during fingerprinting).

WHY THIS HAPPENS AT ALL:
Our own app runs "windowed" (no console) once packaged as a .exe. But
when Python's subprocess module launches a CHILD process (fpcalc.exe,
via pyacoustid), Windows creates a brand new console window for that
child by default - completely separate from whether our own app has
one. That's what causes the split-second black window flash. It's a
Windows OS behavior, not a bug in fpcalc.exe, pyacoustid, or our code.

HOW THE FIX WORKS:
Windows has a specific flag, CREATE_NO_WINDOW, that tells it "launch
this subprocess WITHOUT a console window." The library that spawns
fpcalc.exe (pyacoustid) doesn't give us a way to pass that flag in
directly - so instead, we patch Python's subprocess.Popen itself to
automatically add that flag to every subprocess call made anywhere in
the app, unless one was already explicitly specified. This is a well
known, standard workaround for this exact issue in packaged Windows GUI
apps, and has no effect at all on macOS/Linux (guarded by the platform
check below).
"""

import subprocess
import sys


def suppress_subprocess_console_windows():
    """
    Call this ONCE, as early as possible in main.py - before any code
    that might spawn a subprocess (like identify_song() calling fpcalc).
    """
    if sys.platform != "win32":
        return  # this issue is Windows-specific; do nothing elsewhere

    original_init = subprocess.Popen.__init__

    def patched_init(self, *args, **kwargs):
        if "creationflags" not in kwargs:
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        original_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = patched_init