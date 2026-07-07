"""
main.py
-------
JOB OF THIS FILE (and only this file): the single, real entry point for
the whole application - this is the file PyInstaller will be pointed at
to build the .exe.

WHY THIS DIDN'T EXIST UNTIL NOW:
During development we launched the app with `python -m gui.main_window`,
which works great from a terminal but isn't how a packaged app starts -
a .exe needs ONE specific top-level script to run, not a module invoked
via `-m`. This file IS that script. It deliberately does nothing except
call into the real application code that already lives in gui/main_window.py -
no logic belongs here, just the entry point itself.
"""

from utils.crash_log import install_crash_handler
from utils.no_console import suppress_subprocess_console_windows

if __name__ == "__main__":
    install_crash_handler()  # must happen before ANYTHING else, including the import below
    suppress_subprocess_console_windows()  # stops fpcalc.exe from flashing a console window
    from gui.main_window import main
    main()