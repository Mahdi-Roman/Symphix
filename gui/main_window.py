"""
main_window.py
--------------
JOB OF THIS FILE (and only this file): define what the main window looks
like and how its widgets are arranged - file/folder selection, metadata
checkboxes, output folder picker, and the log box.

WHAT THIS FILE DELIBERATELY DOES NOT DO (yet):
It does not actually run the tagging pipeline. Clicking "Process" right
now will just log a placeholder message. Actually running core/pipeline.py
without freezing the window requires a background thread - that's
workers/batch_worker.py's job, which we build next and wire in after this
file is confirmed to look and feel right on its own.

This separation lets us get the LOOK correct first, independently from
the THREADING logic, instead of debugging both at once.
"""

import os
import sys
import shutil

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QCheckBox, QTextEdit, QGroupBox,
    QFileDialog, QGridLayout, QProgressBar, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

from gui.styles import STYLESHEET, LOG_COLORS
from gui.debug_console_dialog import DebugConsoleDialog
from gui.manual_entry_dialog import ManualEntryDialog
from gui.toast import show_toast
from gui.splash_screen import SplashScreen
from utils.config import get_output_folder, set_output_folder, GITHUB_URL
from utils.paths import resource_path
from core.tagger import TagFields
from core.pipeline import make_unique_path
from workers.batch_worker import BatchWorker


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Symphix")
        self.resize(820, 640)

        # Tracks whichever files/folder the user has selected to process.
        # A plain list keeps this simple - both "pick one file" and "pick
        # a whole folder" end up filling this same list with file paths.
        self.selected_files = []

        self._build_ui()

    # -----------------------------------------------------------------
    # UI CONSTRUCTION
    # Broken into small private methods (_build_x) so each section of
    # the window is easy to find and adjust independently - the whole
    # window is NOT one giant wall of layout code.
    # -----------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setSpacing(14)
        root_layout.setContentsMargins(16, 16, 16, 16)

        root_layout.addWidget(self._build_top_section())
        root_layout.addWidget(self._build_action_section())
        root_layout.addWidget(self._build_log_section(), stretch=1)
        root_layout.addWidget(self._build_footer_section())

    def _build_top_section(self):
        """
        Left column: a fixed 300x300 logo display area with 'Symphix'
        underneath it. Right column: Input controls, Fields-to-edit
        checkboxes, and the Output folder picker, stacked vertically,
        all filling whatever width remains beside the logo.
        """
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        left_column = QWidget()
        left_column.setFixedWidth(300)
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        logo_label = QLabel()
        logo_label.setFixedSize(300, 300)  # the DISPLAY AREA is 300x300 -
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)  # the image itself keeps its own proportions
        logo_pixmap = QPixmap(resource_path("assets/logo.png"))
        logo_label.setPixmap(
            logo_pixmap.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
        )

        #title_label = QLabel("Automatically tag your songs, \nFor multiple songs, stack them \nin a folder and select it, enjoy! :)")
        #title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        #title_label.setStyleSheet("font-size: 14px; font-weight: 700;")

        left_layout.addWidget(logo_label)
        #left_layout.addWidget(title_label)

        right_column = QWidget()
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(14)
        right_layout.addWidget(self._build_input_section())
        right_layout.addWidget(self._build_fields_section())
        right_layout.addWidget(self._build_output_section())

        layout.addWidget(left_column, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(right_column, stretch=1, alignment=Qt.AlignmentFlag.AlignTop)

        return container

    def _build_footer_section(self):
        """A small, clean, clickable GitHub link at the bottom of the window."""
        footer_label = QLabel(f'<a href="{GITHUB_URL}" style="color:#8888a0;">{GITHUB_URL}</a>')
        footer_label.setTextFormat(Qt.TextFormat.RichText)
        footer_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        footer_label.setOpenExternalLinks(True)
        footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_label.setStyleSheet("font-size: 11px; padding-top: 4px;")
        return footer_label

    def _build_input_section(self):
        """The 'Select File' / 'Select Folder' buttons and a label
        showing what's currently selected."""
        group = QGroupBox("Input")
        layout = QVBoxLayout(group)

        button_row = QHBoxLayout()
        select_file_btn = QPushButton("Select File...")
        select_folder_btn = QPushButton("Select Folder...")
        select_file_btn.setProperty("secondary", True)
        select_folder_btn.setProperty("secondary", True)
        select_file_btn.clicked.connect(self._on_select_file)
        select_folder_btn.clicked.connect(self._on_select_folder)
        button_row.addWidget(select_file_btn)
        button_row.addWidget(select_folder_btn)
        button_row.addStretch()

        self.selection_label = QLabel("No files selected.")
        self.selection_label.setStyleSheet("color: #8888a0;")

        layout.addLayout(button_row)
        layout.addWidget(self.selection_label)
        return group

    def _build_fields_section(self):
        """Checkboxes controlling which metadata fields get edited."""
        group = QGroupBox("Fields to edit")
        layout = QGridLayout(group)

        # Every checkbox defaults to CHECKED (fields.TagFields() in
        # tagger.py also defaults everything to True) - the user
        # unchecks whatever they specifically don't want touched.
        self.checkbox_title = QCheckBox("Title")
        self.checkbox_artist = QCheckBox("Artist")
        self.checkbox_album = QCheckBox("Album")
        self.checkbox_year = QCheckBox("Year")
        self.checkbox_track = QCheckBox("Track Number")
        self.checkbox_cover = QCheckBox("Cover Art")
        self.checkbox_lyrics = QCheckBox("Lyrics")

        all_checkboxes = [
            self.checkbox_title, self.checkbox_artist, self.checkbox_album,
            self.checkbox_year, self.checkbox_track, self.checkbox_cover,
            self.checkbox_lyrics,
        ]
        for checkbox in all_checkboxes:
            checkbox.setChecked(True)

        # Arrange in a 4-column grid rather than one long vertical list -
        # more compact, easier to scan at a glance.
        for index, checkbox in enumerate(all_checkboxes):
            row, col = divmod(index, 4)
            layout.addWidget(checkbox, row, col)

        return group

    def _build_output_section(self):
        """Where processed files get saved, with a 'Change...' button.
        Remembers the choice between app runs via utils/config.py."""
        group = QGroupBox("Output folder")
        layout = QHBoxLayout(group)

        self.output_path_field = QLineEdit()
        self.output_path_field.setText(get_output_folder())
        self.output_path_field.setReadOnly(True)  # change via the button only, avoids typos

        change_btn = QPushButton("Change...")
        change_btn.setProperty("secondary", True)
        change_btn.clicked.connect(self._on_change_output_folder)

        layout.addWidget(self.output_path_field, stretch=1)
        layout.addWidget(change_btn)
        return group

    def _build_action_section(self):
        """The big 'Process' button, a Pause/Resume toggle, an Abort
        button, and a progress bar - all shown only while a batch runs."""
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)  # only shown while processing

        self.pause_button = QPushButton("Pause")
        self.pause_button.setProperty("secondary", True)
        self.pause_button.setVisible(False)  # only shown while processing
        self.pause_button.clicked.connect(self._on_pause_clicked)

        self.abort_button = QPushButton("Abort")
        self.abort_button.setProperty("secondary", True)
        self.abort_button.setVisible(False)  # only shown while processing
        self.abort_button.clicked.connect(self._on_abort_clicked)

        self.process_button = QPushButton("Process")
        self.process_button.setMinimumHeight(38)
        self.process_button.clicked.connect(self._on_process_clicked)

        layout.addWidget(self.progress_bar, stretch=1)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.abort_button)
        layout.addWidget(self.process_button)
        return container

    def _build_log_section(self):
        """The color-coded log box showing what's happening in detail,
        plus a button to open the standalone Debug Console."""
        group = QGroupBox("Log")
        layout = QVBoxLayout(group)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("logBox")  # matches the #logBox rule in styles.py
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box)

        debug_button = QPushButton("Debug Console...")
        debug_button.setProperty("secondary", True)
        debug_button.clicked.connect(self._on_open_debug_console)
        layout.addWidget(debug_button)

        return group

    def _on_open_debug_console(self):
        # Keeping a reference on self (self._debug_dialog) is important -
        # without it, Python could garbage-collect the dialog object the
        # moment this method returns, causing it to vanish or crash.
        self._debug_dialog = DebugConsoleDialog(self)
        self._debug_dialog.show()

    # -----------------------------------------------------------------
    # LOGGING HELPER
    # Every part of the app that wants to show something to the user
    # goes through this one method - it's what actually applies the
    # color-coding from styles.py's LOG_COLORS.
    # -----------------------------------------------------------------
    def append_log(self, message: str, level: str = "info"):
        """
        Adds one line to the log box in the color matching `level`
        ("info", "success", "warning", or "error" - see styles.py).
        """
        color = LOG_COLORS.get(level, LOG_COLORS["info"])
        # We build a small HTML snippet for just this one line - this is
        # the standard way to get per-line colored text into a QTextEdit,
        # since QSS alone can't target individual lines.
        self.log_box.append(f'<span style="color:{color};">{message}</span>')

    # -----------------------------------------------------------------
    # EVENT HANDLERS (the "_on_x" methods respond to button clicks etc.)
    # -----------------------------------------------------------------
    def _on_select_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select an audio file", "",
            "Audio Files (*.mp3 *.flac *.m4a *.mp4 *.wav *.ogg)"
        )
        if file_path:
            self.selected_files = [file_path]
            self.selection_label.setText(f"1 file selected: {os.path.basename(file_path)}")
            self.append_log(f"Selected file: {file_path}", "info")

    def _on_select_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "Select a folder of audio files")
        if folder_path:
            supported_extensions = (".mp3", ".flac", ".m4a", ".mp4", ".wav", ".ogg")
            found_files = [
                os.path.join(folder_path, name)
                for name in os.listdir(folder_path)
                if name.lower().endswith(supported_extensions)
            ]
            self.selected_files = found_files
            self.selection_label.setText(f"{len(found_files)} file(s) found in: {folder_path}")
            self.append_log(f"Selected folder: {folder_path} ({len(found_files)} audio files found)", "info")

    def _on_change_output_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "Select output folder")
        if folder_path:
            self.output_path_field.setText(folder_path)
            set_output_folder(folder_path)  # remembered for next time the app opens
            self.append_log(f"Output folder set to: {folder_path}", "info")

    def _collect_tag_fields(self) -> TagFields:
        """Reads the current checkbox states into a TagFields object -
        the same object tagger.py expects, so the GUI's checkboxes map
        directly onto what actually gets written to each file."""
        return TagFields(
            title=self.checkbox_title.isChecked(),
            artist=self.checkbox_artist.isChecked(),
            album=self.checkbox_album.isChecked(),
            year=self.checkbox_year.isChecked(),
            track_number=self.checkbox_track.isChecked(),
            cover=self.checkbox_cover.isChecked(),
            lyrics=self.checkbox_lyrics.isChecked(),
        )

    def _on_process_clicked(self):
        if not self.selected_files:
            self.append_log("No files selected - choose a file or folder first.", "warning")
            return

        # A fresh "session" starts here - these accumulate across BOTH the
        # initial batch AND any manual-entry reprocessing round that
        # follows it, so the final report reflects the WHOLE run, not
        # just whichever individual batch happened to finish last.
        self._session_cover_missing = []
        self._session_lyrics_missing = []
        self._session_skipped = []
        self._session_success_count = 0

        jobs = [{"filepath": f, "manual_title": None, "manual_artist": None}
                for f in self.selected_files]
        self._run_batch(jobs)

    def _run_batch(self, jobs: list):
        if not jobs:
            return

        output_folder = self.output_path_field.text()
        fields = self._collect_tag_fields()

        self.process_button.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximum(len(jobs))

        self.pause_button.setVisible(True)
        self.pause_button.setText("Pause")  # reset in case a previous run left it as "Resume"
        self.abort_button.setVisible(True)
        self.abort_button.setEnabled(True)

        self.append_log(f"Starting batch: {len(jobs)} file(s)...", "info")

        self.worker = BatchWorker(jobs, output_folder, fields)
        self.worker.log_message.connect(self.append_log)
        self.worker.file_progress.connect(self._on_batch_progress)
        self.worker.batch_finished.connect(self._on_batch_finished)
        self.worker.fatal_error.connect(self._on_batch_fatal_error)
        self.worker.start()

    def _on_pause_clicked(self):
        if self.pause_button.text() == "Pause":
            self.worker.pause()
            self.pause_button.setText("Resume")
            message = "Pausing after the current file finishes..."
            self.append_log(message, "info")
            show_toast(self, message, "info")
        else:
            self.worker.resume()
            self.pause_button.setText("Pause")
            message = "Resumed."
            self.append_log(message, "success")
            show_toast(self, message, "success")

    def _on_abort_clicked(self):
        answer = QMessageBox.question(
            self, "Abort Processing",
            "Are you sure you want to abort?\n\n"
            "The file currently being processed will finish first "
            "(to avoid leaving a corrupted file behind), then the "
            "batch will stop. Files already completed will keep "
            "their tags and stay in the output folder.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.abort_button.setEnabled(False)  # prevent multiple clicks while it winds down
            self.worker.abort()
            message = "Aborting after the current file is finished..."
            self.append_log(message, "warning")
            show_toast(self, message, "warning")

    def _on_batch_progress(self, completed: int, total: int):
        self.progress_bar.setValue(completed)

    def _on_batch_fatal_error(self, message: str):
        from utils.crash_log import get_crash_log_path

        self.process_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.pause_button.setVisible(False)
        self.abort_button.setVisible(False)

        self.append_log(f"UNEXPECTED ERROR: {message}", "error")
        QMessageBox.critical(
            self, "Unexpected Error",
            f"Something unexpected went wrong and the batch had to stop.\n\n"
            f"{message}\n\n"
            f"Details were saved to:\n{get_crash_log_path()}"
        )

    def _on_batch_finished(self, summary):
        # Accumulate into the SESSION totals rather than reporting
        # immediately - we don't know yet whether this is the final
        # batch of the session, or one that's about to hand off to
        # manual entry and then a reprocessing round.
        self._session_cover_missing.extend(summary.cover_missing)
        self._session_lyrics_missing.extend(summary.lyrics_missing)
        self._session_success_count += summary.success_count

        if summary.aborted:
            # User chose to stop - don't chain into manual entry for
            # whatever's left unprocessed, just wrap up with what we have.
            self._finish_session()
        elif summary.unknown_results:
            self.append_log(
                f"{len(summary.unknown_results)} file(s) could not be identified "
                "automatically - switching to manual entry...", "warning"
            )
            self._show_manual_entry_dialog(summary.unknown_results)
        else:
            # No unknowns left to resolve - the session truly ends here,
            # whether this was a clean first pass or the tail end of a
            # reprocessing round.
            self._finish_session()

    def _show_manual_entry_dialog(self, unknown_results: list):
        dialog = ManualEntryDialog(unknown_results, self)

        if dialog.exec():  # user clicked "Process"
            jobs, skipped = dialog.get_resolved_jobs()
        else:  # user clicked "Cancel All" or closed the window
            jobs = []
            skipped = dialog.get_all_as_skipped()

        # Accumulate, don't log yet - these belong in the FINAL report.
        self._session_skipped.extend(skipped)

        if jobs:
            self.append_log(f"Reprocessing {len(jobs)} manually-entered file(s)...", "info")
            self._run_batch(jobs)
        else:
            self._finish_session()

    def _finish_session(self):
        """
        The true end of a Process run - called once, exactly when there's
        nothing left to do (no more unknowns, no more reprocessing).
        Everything accumulated across the whole session gets reported
        here, in one place, at the very end.
        """
        self.process_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.pause_button.setVisible(False)
        self.abort_button.setVisible(False)

        if self._session_cover_missing:
            self.append_log(
                f"Cover art not found for {len(self._session_cover_missing)} song(s):", "warning"
            )
            for result in self._session_cover_missing:
                self.append_log(f"    - {result.artist} - {result.title}", "warning")

        if self._session_lyrics_missing:
            self.append_log(
                f"Lyrics not found for {len(self._session_lyrics_missing)} song(s):", "warning"
            )
            for result in self._session_lyrics_missing:
                self.append_log(f"    - {result.artist} - {result.title}", "warning")

        if self._session_skipped:
            for result in self._session_skipped:
                self.append_log(
                    f"Skipped (unidentified): {os.path.basename(result.original_path)} "
                    "- no output file created.", "warning"
                )
            self._offer_to_collect_unidentified(self._session_skipped)

        self.append_log(
            f"Batch complete. {self._session_success_count} file(s) processed successfully.",
            "success"
        )

    def _offer_to_collect_unidentified(self, skipped_results: list):
        """
        Asks the user whether to copy every skipped/unidentified file's
        ORIGINAL (untouched, un-renamed) file into its own "Unidentified"
        folder, purely so they're easy to find and review later - this
        does NOT count as "processing" them: no tags are written, no
        rename happens, it's a plain file copy for visibility only.
        """
        answer = QMessageBox.question(
            self, "Unidentified Files",
            f"{len(skipped_results)} file(s) were skipped and left untouched.\n\n"
            "Would you like a copy of these placed in their own "
            "'Unidentified' folder for easy reference?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        output_folder = self.output_path_field.text()
        unidentified_folder = os.path.join(output_folder, "Unidentified")
        os.makedirs(unidentified_folder, exist_ok=True)

        for result in skipped_results:
            source_path = result.original_path
            destination_path = os.path.join(
                unidentified_folder, os.path.basename(source_path)
            )
            # Same collision-avoidance helper pipeline.py uses - two
            # different unidentified files with the same original
            # filename won't silently overwrite each other here either.
            destination_path = make_unique_path(destination_path)
            shutil.copy2(source_path, destination_path)

        self.append_log(
            f"Copied {len(skipped_results)} unidentified file(s) into: {unidentified_folder}",
            "info"
        )


def main():
    # WINDOWS TASKBAR ICON FIX:
    # By default, Windows groups a running Python script's taskbar entry
    # under "Python" itself, using python.exe's own icon - regardless of
    # what icon our Qt window sets. This is a Windows quirk, not a bug in
    # our code: Windows decides taskbar icon/grouping based on a special
    # "App User Model ID" tied to the process, which every plain Python
    # script shares by default. Setting our OWN unique ID here tells
    # Windows "treat this as its own distinct application," which is what
    # makes our actual window icon finally show up on the taskbar too.
    # This only applies on Windows, and is skipped harmlessly elsewhere.
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "Symphix.MusicTagger.App.1"
            )
        except Exception:
            pass  # non-fatal - worst case, the taskbar icon just looks wrong

    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    app.setWindowIcon(QIcon(resource_path("assets/title-bar.ico")))

    # The main window isn't created until the splash screen finishes -
    # this dict just gives the closure below somewhere to keep a
    # reference to it, so Python doesn't garbage-collect it the instant
    # the function that creates it returns.
    app_state = {}

    def show_main_window():
        window = MainWindow()
        window.setWindowIcon(QIcon(resource_path("assets/title-bar.ico")))
        window.show()
        app_state["window"] = window

    splash = SplashScreen(resource_path("assets/intro.gif"), GITHUB_URL)
    splash.finished.connect(show_main_window)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()