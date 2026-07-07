"""
batch_worker.py
----------------
JOB OF THIS FILE (and only this file): run core/pipeline.py's process_file()
on a BACKGROUND thread, for every file in a batch, and report progress
AND a structured summary back to the GUI safely.

WHY THIS NEEDS TO EXIST AT ALL:
GUIs freeze if slow work (network requests, file I/O) happens directly on
the same thread that draws the window. This file does all the slow work
on a SEPARATE thread, and uses Qt's signal system to safely hand results
back to the main thread bit by bit.

WHY "JOBS" INSTEAD OF JUST A LIST OF FILE PATHS:
This worker is used TWICE in the app's life: once for the initial batch
(fingerprint everything from scratch), and again for reprocessing files
the user manually typed a title/artist for for in the unidentified-songs
popup. A "job" is a dict that can carry that manual override alongside
the file path, so the exact same worker class handles both situations -
no separate code path needed for "normal" vs "manual" processing.
"""

import sys
import threading

from PySide6.QtCore import QThread, Signal

from core.pipeline import process_file
from utils.logger import classify_log_level
from utils.crash_log import log_exception


class BatchSummary:
    """
    A plain container summarizing an entire batch run - handed to the
    GUI once every file has been processed, so it can show one honest
    report (X succeeded, Y need manual entry, Z missing cover art) built
    from real structured data, instead of the GUI trying to re-parse
    log text to figure out what happened.
    """

    def __init__(self):
        self.total_count = 0
        self.success_count = 0
        self.unknown_results = []   # ProcessResult objects needing manual entry
        self.cover_missing = []     # ProcessResult objects where cover art was searched for but not found
        self.lyrics_missing = []    # ProcessResult objects where lyrics were searched for but not found
        self.aborted = False        # True if the user aborted before all jobs finished


class BatchWorker(QThread):
    # Signals are how this thread talks to the GUI safely - Qt widgets
    # are not thread-safe, so a background thread must never touch them
    # directly. Signals let the MAIN thread be the one that actually
    # updates anything on screen.
    log_message = Signal(str, str)      # (message text, severity level)
    file_progress = Signal(int, int)    # (files completed so far, total files)
    batch_finished = Signal(object)     # a completed BatchSummary
    fatal_error = Signal(str)           # an unexpected bug crashed the batch - message for the user

    def __init__(self, jobs: list, output_folder: str, fields):
        """
        jobs: a list of dicts, each shaped like:
            {"filepath": "...", "manual_title": None, "manual_artist": None}
        manual_title/manual_artist are None for a normal first-pass run,
        or filled in when reprocessing a file the user resolved manually.
        """
        super().__init__()
        self.jobs = jobs
        self.output_folder = output_folder
        self.fields = fields

        # PAUSE/ABORT MECHANISM:
        # We deliberately do NOT try to pause or kill mid-file - stopping
        # in the middle of a network request or a half-written tag could
        # leave a corrupted file behind. Instead, pause/abort are checked
        # only BETWEEN files: the current song always finishes normally
        # first, then the batch pauses or stops before starting the next one.
        #
        # threading.Event is used (not a plain bool) because it lets the
        # background thread genuinely SLEEP while paused, using near-zero
        # CPU, and wake up instantly the moment resume() is called -
        # rather than repeatedly checking a flag in a busy loop.
        self._pause_event = threading.Event()
        self._pause_event.set()  # starts "set" = running, not paused
        self._abort_requested = False

    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def abort(self):
        self._abort_requested = True
        self._pause_event.set()  # wake up immediately if currently paused,
                                  # so it can notice the abort and stop -
                                  # otherwise a paused+aborted worker would
                                  # wait forever for a resume() that never comes.

    def run(self):
        """
        Called AUTOMATICALLY by Qt on the background thread once .start()
        is called on this worker (never call run() directly yourself -
        always call .start()).

        Everything below is wrapped in one big try/except. This is
        DIFFERENT from the many small try/excepts inside pipeline.py -
        those handle EXPECTED problems per-file (bad network, missing
        cover art) and keep the batch going. This outer one is a safety
        net for genuinely UNEXPECTED bugs - without it, a crash here
        would silently kill the thread with no signal ever firing,
        leaving the GUI's progress bar and disabled button stuck forever
        with no explanation.
        """
        try:
            self._run_all_jobs()
        except Exception as e:
            log_exception(*sys.exc_info())
            self.fatal_error.emit(str(e))

    def _run_all_jobs(self):
        summary = BatchSummary()
        summary.total_count = len(self.jobs)
        total = len(self.jobs)

        for index, job in enumerate(self.jobs, start=1):
            if self._abort_requested:
                self.log_message.emit(
                    "Aborted by user - stopping before the next file.", "warning"
                )
                summary.aborted = True
                break

            # Blocks here (using near-zero CPU) if pause() was called,
            # and wakes up instantly once resume() or abort() is called.
            self._pause_event.wait()

            if self._abort_requested:
                self.log_message.emit(
                    "Aborted by user - stopping before the next file.", "warning"
                )
                summary.aborted = True
                break

            filepath = job["filepath"]
            manual_title = job.get("manual_title")
            manual_artist = job.get("manual_artist")

            self.log_message.emit(f"--- Processing: {filepath} ---", "info")

            def on_progress(message):
                level = classify_log_level(message)
                self.log_message.emit(message, level)

            result = process_file(
                filepath, self.output_folder, self.fields,
                manual_title=manual_title, manual_artist=manual_artist,
                progress_callback=on_progress
            )

            if result.unknown:
                summary.unknown_results.append(result)
            else:
                summary.success_count += 1

            if result.cover_found is False:
                summary.cover_missing.append(result)
            if result.lyrics_found is False:
                summary.lyrics_missing.append(result)

            self.file_progress.emit(index, total)

        self.batch_finished.emit(summary)