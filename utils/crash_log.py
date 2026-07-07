"""
crash_log.py
------------
JOB OF THIS FILE (and only this file): catch anything that goes
seriously, unexpectedly wrong, write the full technical details to a
permanent log file, and show the user a plain-English message instead
of the app just vanishing with no explanation.

WHY THIS MATTERS SPECIFICALLY FOR A PACKAGED .exe:
Right now, running from source, an unhandled crash prints a traceback
into your terminal - annoying, but at least visible. Once this app is
packaged as a "windowed" exe (no console window at all, which is what
you want for a normal desktop app), an unhandled crash would have NO
visible output whatsoever - the window would just disappear. This file
makes sure that never happens silently: every crash gets written to a
real file you can actually look at (or send to me for debugging).

TWO SEPARATE THINGS THIS FILE PROVIDES:
1. log_exception() - just writes a crash to the log file. Safe to call
   from ANY thread (including BatchWorker's background thread), since
   it's plain file I/O with no Qt/GUI involved.
2. install_crash_handler() - hooks into Python's global exception
   system to catch crashes on the MAIN thread specifically, log them,
   AND show a message box. This one must only be used on the main
   thread, since showing a Qt dialog from a background thread is unsafe.
"""

import os
import sys
import traceback
from datetime import datetime

from utils.config import get_app_data_dir

CRASH_LOG_PATH = None  # computed lazily the first time it's needed


def get_crash_log_path() -> str:
    global CRASH_LOG_PATH
    if CRASH_LOG_PATH is None:
        CRASH_LOG_PATH = os.path.join(get_app_data_dir(), "crash_log.txt")
    return CRASH_LOG_PATH


def log_exception(exc_type, exc_value, exc_traceback) -> str:
    """
    Writes one crash's full details to the crash log file, with a
    timestamp, and returns the log file's path (so a caller can show it
    to the user). Wrapped in its own try/except - if writing the crash
    log itself somehow fails, we don't want THAT to cause a second crash.
    """
    log_path = get_crash_log_path()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))

    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n--- Crash at {timestamp} ---\n{formatted}\n")
    except Exception:
        pass  # can't do much if even the crash log fails to write

    return log_path


def install_crash_handler(app_name: str = "Symphix"):
    """
    Installs a global handler for any exception that escapes ALL the way
    to the top on the MAIN thread, without being caught anywhere else.
    Call this ONCE, early in main.py, before the main window is created.
    """
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            # Let Ctrl+C behave normally instead of treating it as a crash.
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        log_path = log_exception(exc_type, exc_value, exc_traceback)

        # Showing a Qt dialog here only works if a QApplication already
        # exists - guarded so this never itself throws a second exception.
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox, QWidget
            if QApplication.instance():
                parent = QApplication.activeWindow() or QWidget()
                QMessageBox.critical(
                    parent, f"{app_name} - Unexpected Error",
                    f"Something went wrong and {app_name} needs to close.\n\n"
                    f"Details were saved to:\n{log_path}\n\n"
                    "You can share this file if reporting the issue."
                )
        except Exception:
            pass

        # Still call the real default handler too - while running from
        # source (not yet packaged), this keeps printing to the terminal
        # as normal, which is still useful during development.
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle_exception