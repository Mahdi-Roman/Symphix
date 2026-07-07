"""
debug_console_dialog.py
------------------------
JOB OF THIS FILE (and only this file): provide a standalone debug window
where every core/ module's functionality can be tested directly, without
needing a terminal - and critically, WITHOUT using subprocesses. Every
button here calls the real Python functions from core/ directly, in the
same process the GUI is already running in.

WHY NOT JUST OPEN A REAL TERMINAL AND RUN "python -m core.xxx"?
That only works while running from source with Python installed. Once
this app is packaged into a standalone .exe (a later step), there's no
separate Python interpreter on the user's machine to shell out to - the
interpreter gets bundled INSIDE the exe. A subprocess-based debug console
would work in development and then silently break after packaging. By
calling the functions directly instead, this debug console works
identically in both situations.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton, QLabel,
    QLineEdit, QTextEdit, QFileDialog, QStackedWidget, QWidget
)

from core.fingerprint import identify_song
from core.metadata import fetch_metadata
from core.coverart import fetch_cover_art
from core.lyrics import fetch_lyrics, format_attempts_for_log
from core.tagger import write_tags, TagFields
from core.pipeline import process_file


class DebugConsoleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Symphix - Debug Console")
        self.resize(640, 520)

        self._selected_path = None       # used by tests that need a file
        self._selected_output_folder = None  # used by the pipeline test

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ---- Test selector ----
        self.test_selector = QComboBox()
        self.test_selector.addItems([
            "Identify Song (fingerprint.py)",
            "Fetch Metadata (metadata.py)",
            "Fetch Cover Art (coverart.py)",
            "Fetch Lyrics (lyrics.py)",
            "Write Test Tags (tagger.py)",
            "Run Full Pipeline (pipeline.py)",
        ])
        self.test_selector.currentIndexChanged.connect(self._on_test_changed)
        layout.addWidget(QLabel("Select what to test:"))
        layout.addWidget(self.test_selector)

        # ---- Parameter panels ----
        # Each "test" needs different inputs (a file, some text, etc).
        # A QStackedWidget shows exactly one panel at a time, matching
        # whichever test is currently selected in the dropdown above.
        self.param_stack = QStackedWidget()
        self.param_stack.addWidget(self._build_file_picker_panel("identify"))
        self.param_stack.addWidget(self._build_metadata_panel())
        self.param_stack.addWidget(self._build_coverart_panel())
        self.param_stack.addWidget(self._build_lyrics_panel())
        self.param_stack.addWidget(self._build_file_picker_panel("tag"))
        self.param_stack.addWidget(self._build_pipeline_panel())
        layout.addWidget(self.param_stack)

        # ---- Run button ----
        self.run_button = QPushButton("Run")
        self.run_button.clicked.connect(self._on_run_clicked)
        layout.addWidget(self.run_button)

        # ---- Output box ----
        layout.addWidget(QLabel("Output:"))
        self.output_box = QTextEdit()
        self.output_box.setObjectName("logBox")  # reuse the same dark/monospace style
        self.output_box.setReadOnly(True)
        layout.addWidget(self.output_box, stretch=1)

    # -----------------------------------------------------------------
    # PARAMETER PANELS
    # One small builder method per test type - keeps each panel's
    # layout code isolated and easy to find.
    # -----------------------------------------------------------------
    def _build_file_picker_panel(self, mode: str):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        label = QLabel("No file selected.")
        button = QPushButton("Select audio file...")

        def on_click():
            path, _ = QFileDialog.getOpenFileName(
                self, "Select an audio file", "",
                "Audio Files (*.mp3 *.flac *.m4a *.mp4 *.wav *.ogg)"
            )
            if path:
                self._selected_path = path
                label.setText(path)

        button.clicked.connect(on_click)
        layout.addWidget(button)
        layout.addWidget(label)

        if mode == "tag":
            warning = QLabel("Warning: this WILL modify the selected file's tags. Use a spare copy.")
            warning.setStyleSheet("color: #f5d76e;")
            layout.addWidget(warning)

        return panel

    def _build_metadata_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("MusicBrainz Recording ID:"))
        self.metadata_input = QLineEdit()
        self.metadata_input.setPlaceholderText("e.g. 2286e475-4d16-42c8-9fb4-e3725b6a2c6d")
        layout.addWidget(self.metadata_input)
        return panel

    def _build_coverart_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel("Release ID:"))
        self.coverart_release_input = QLineEdit()
        layout.addWidget(self.coverart_release_input)

        layout.addWidget(QLabel("Release Group ID:"))
        self.coverart_group_input = QLineEdit()
        layout.addWidget(self.coverart_group_input)

        layout.addWidget(QLabel("Other candidate release IDs (comma-separated, optional):"))
        self.coverart_candidates_input = QLineEdit()
        layout.addWidget(self.coverart_candidates_input)

        return panel

    def _build_lyrics_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel("Artist:"))
        self.lyrics_artist_input = QLineEdit()
        layout.addWidget(self.lyrics_artist_input)

        layout.addWidget(QLabel("Title:"))
        self.lyrics_title_input = QLineEdit()
        layout.addWidget(self.lyrics_title_input)

        return panel

    def _build_pipeline_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        file_label = QLabel("No file selected.")
        file_button = QPushButton("Select audio file...")

        def on_file_click():
            path, _ = QFileDialog.getOpenFileName(
                self, "Select an audio file", "",
                "Audio Files (*.mp3 *.flac *.m4a *.mp4 *.wav *.ogg)"
            )
            if path:
                self._selected_path = path
                file_label.setText(path)

        file_button.clicked.connect(on_file_click)

        folder_label = QLabel("No output folder selected.")
        folder_button = QPushButton("Select output folder...")

        def on_folder_click():
            folder = QFileDialog.getExistingDirectory(self, "Select output folder")
            if folder:
                self._selected_output_folder = folder
                folder_label.setText(folder)

        folder_button.clicked.connect(on_folder_click)

        layout.addWidget(file_button)
        layout.addWidget(file_label)
        layout.addWidget(folder_button)
        layout.addWidget(folder_label)
        return panel

    # -----------------------------------------------------------------
    # RUNNING THE SELECTED TEST
    # -----------------------------------------------------------------
    def _on_test_changed(self, index: int):
        self.param_stack.setCurrentIndex(index)
        self.output_box.clear()

    def _log(self, message: str):
        self.output_box.append(message)

    def _on_run_clicked(self):
        self.output_box.clear()
        index = self.test_selector.currentIndex()

        # NOTE: these calls run directly on the GUI thread, so the
        # window will briefly "freeze" during network calls - that's an
        # accepted tradeoff for a developer debug tool. The real app's
        # Process button (via batch_worker.py) runs on a background
        # thread instead, so the MAIN app never freezes like this.
        try:
            if index == 0:
                self._run_identify_test()
            elif index == 1:
                self._run_metadata_test()
            elif index == 2:
                self._run_coverart_test()
            elif index == 3:
                self._run_lyrics_test()
            elif index == 4:
                self._run_tagger_test()
            elif index == 5:
                self._run_pipeline_test()
        except Exception as e:
            self._log(f"UNEXPECTED ERROR: {e}")

    def _run_identify_test(self):
        if not self._selected_path:
            self._log("Please select a file first.")
            return
        self._log(f"Identifying: {self._selected_path}")
        match = identify_song(self._selected_path)
        if match:
            self._log(f"MATCH FOUND: {match.artist} - {match.title} "
                      f"(confidence {match.score:.0%})")
            self._log(f"Recording ID: {match.recording_id}")
        else:
            self._log("No confident match found.")

    def _run_metadata_test(self):
        recording_id = self.metadata_input.text().strip()
        if not recording_id:
            self._log("Please enter a recording ID.")
            return
        self._log(f"Looking up recording: {recording_id}")
        data = fetch_metadata(recording_id)
        if data:
            self._log(f"Title: {data.title}")
            self._log(f"Artist: {data.artist}")
            self._log(f"Album: {data.album}")
            self._log(f"Year: {data.year}")
            self._log(f"Release ID: {data.release_id}")
            self._log(f"Release Group ID: {data.release_group_id}")
            self._log(f"Other candidate release IDs: {data.candidate_release_ids}")
        else:
            self._log("Could not fetch metadata for this recording ID.")

    def _run_coverart_test(self):
        release_id = self.coverart_release_input.text().strip() or None
        group_id = self.coverart_group_input.text().strip() or None
        candidates_raw = self.coverart_candidates_input.text().strip()
        candidates = [c.strip() for c in candidates_raw.split(",") if c.strip()]

        self._log(f"Fetching cover art (release={release_id}, group={group_id}, "
                  f"candidates={candidates})")
        image_bytes, warning = fetch_cover_art(release_id, group_id, candidates)

        if image_bytes:
            self._log(f"SUCCESS: found {len(image_bytes)} bytes of image data.")
        elif warning:
            self._log(f"WARNING: {warning}")
        else:
            self._log("No cover art found (checked all candidates).")

    def _run_lyrics_test(self):
        artist = self.lyrics_artist_input.text().strip()
        title = self.lyrics_title_input.text().strip()
        if not artist or not title:
            self._log("Please enter both artist and title.")
            return

        self._log(f"Looking up lyrics for: {artist} - {title}")
        lyrics_text, attempts = fetch_lyrics(artist, title)

        for line in format_attempts_for_log(attempts):
            self._log(f"  {line}")

        if lyrics_text:
            self._log(f"SUCCESS - first 200 characters:\n{lyrics_text[:200]}...")
        else:
            self._log("No lyrics found anywhere.")

    def _run_tagger_test(self):
        if not self._selected_path:
            self._log("Please select a file first.")
            return

        from core.metadata import TrackMetadata
        fake_metadata = TrackMetadata()
        fake_metadata.title = "Test Title"
        fake_metadata.artist = "Test Artist"
        fake_metadata.album = "Test Album"
        fake_metadata.year = "2024"
        fake_metadata.track_number = "1"

        self._log(f"Writing test tags into: {self._selected_path}")
        warnings = write_tags(self._selected_path, fake_metadata, None,
                              "Test lyrics line.", TagFields())

        if warnings:
            for w in warnings:
                self._log(f"WARNING: {w}")
        else:
            self._log("SUCCESS - no warnings. Check the file's properties to verify.")

    def _run_pipeline_test(self):
        if not self._selected_path or not self._selected_output_folder:
            self._log("Please select both a file and an output folder.")
            return

        self._log(f"Processing: {self._selected_path}\n")
        outcome = process_file(
            self._selected_path, self._selected_output_folder,
            TagFields(), progress_callback=self._log
        )

        self._log("")
        if outcome.unknown:
            self._log("RESULT: UNKNOWN - would be sent to manual entry popup.")
        elif outcome.success:
            self._log(f"RESULT: SUCCESS - saved to {outcome.output_path}")
        else:
            self._log("RESULT: FAILED unexpectedly.")