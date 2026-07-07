"""
manual_entry_dialog.py
------------------------
JOB OF THIS FILE (and only this file): show every file that couldn't be
automatically identified, in ONE scrollable list, and let the user either
type in the correct title/artist for each, or mark it to be skipped.

WHY ONE LIST INSTEAD OF ONE POPUP PER FILE:
Asking the user to click through a separate popup for each of (say) 13
unidentified files would be tedious. A single list lets them handle the
whole batch in one place, and lets them compare/copy from filenames
easily since everything is visible at once.

WHY THE FILENAME FIELD IS A READ-ONLY QLineEdit, NOT A QLabel:
Many source filenames already contain the real artist/title (e.g.
"Bobby McFerrin - Dont Worry Be Happy.mp3") - showing it in a QLineEdit
means the user can double-click or drag to select part of the text and
copy/paste it straight into the Title/Artist boxes below, instead of
retyping it by hand and risking a typo.
"""

import os

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox,
    QPushButton, QGroupBox, QScrollArea, QWidget
)


class ManualEntryDialog(QDialog):
    def __init__(self, unknown_results: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Unidentified Songs")
        self.resize(720, 520)

        # One entry per unresolved file: keeps the ProcessResult object
        # alongside the input widgets we build for it, so we can read
        # back what the user typed once they click Process.
        self._rows = []

        self._build_ui(unknown_results)

    def _build_ui(self, unknown_results: list):
        layout = QVBoxLayout(self)

        info_label = QLabel(
            f"{len(unknown_results)} file(s) could not be identified automatically.\n"
            "Enter the title and artist for each, or check 'Skip' to leave it untouched. "
            "The filename below is selectable - you can copy from it if it already "
            "contains the artist/title."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        # A QScrollArea lets the list grow taller than the window without
        # the window itself needing to grow - essential once there are
        # more than 4-5 unresolved files.
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)

        for result in unknown_results:
            scroll_layout.addWidget(self._build_row(result))
        scroll_layout.addStretch()

        scroll_area.setWidget(scroll_content)
        layout.addWidget(scroll_area, stretch=1)

        button_row = QHBoxLayout()
        cancel_button = QPushButton("Cancel All")
        cancel_button.setProperty("secondary", True)
        cancel_button.clicked.connect(self.reject)  # dialog closes with "rejected" status

        process_button = QPushButton("Process")
        process_button.clicked.connect(self.accept)  # dialog closes with "accepted" status

        button_row.addStretch()
        button_row.addWidget(cancel_button)
        button_row.addWidget(process_button)
        layout.addLayout(button_row)

    def _build_row(self, result) -> QGroupBox:
        """Builds one file's row: filename + title input + artist input + skip checkbox."""
        group = QGroupBox()
        layout = QVBoxLayout(group)

        filename_field = QLineEdit(os.path.basename(result.original_path))
        filename_field.setReadOnly(True)
        filename_field.setCursorPosition(0)  # show the start of the name, not the end
        layout.addWidget(filename_field)

        fields_row = QHBoxLayout()
        title_input = QLineEdit()
        title_input.setPlaceholderText("Title")
        artist_input = QLineEdit()
        artist_input.setPlaceholderText("Artist")
        skip_checkbox = QCheckBox("Skip")

        fields_row.addWidget(title_input, stretch=1)
        fields_row.addWidget(artist_input, stretch=1)
        fields_row.addWidget(skip_checkbox)
        layout.addLayout(fields_row)

        self._rows.append({
            "result": result,
            "title_input": title_input,
            "artist_input": artist_input,
            "skip_checkbox": skip_checkbox,
        })
        return group

    def get_resolved_jobs(self):
        """
        Call this AFTER the dialog closes via "Process" (i.e. exec()
        returned truthy/Accepted).

        Returns (jobs, skipped_results):
          jobs: list of dicts {"filepath", "manual_title", "manual_artist"}
                ready to hand to a new BatchWorker for reprocessing.
          skipped_results: list of ProcessResult objects that were either
                explicitly checked "Skip", OR left with an incomplete
                title/artist (treated as skipped rather than silently
                dropped or blocking the whole dialog).
        """
        jobs = []
        skipped = []

        for row in self._rows:
            result = row["result"]

            if row["skip_checkbox"].isChecked():
                result.skipped = True
                skipped.append(result)
                continue

            title = row["title_input"].text().strip()
            artist = row["artist_input"].text().strip()

            if title and artist:
                jobs.append({
                    "filepath": result.original_path,
                    "manual_title": title,
                    "manual_artist": artist,
                })
            else:
                # Left incomplete without explicitly checking Skip - treat
                # as skipped rather than guessing or blocking the dialog.
                result.skipped = True
                skipped.append(result)

        return jobs, skipped

    def get_all_as_skipped(self):
        """
        Call this AFTER the dialog closes via "Cancel All" (i.e. exec()
        returned falsy/Rejected). Every file is treated as skipped,
        regardless of anything the user may have typed before cancelling.
        """
        skipped = []
        for row in self._rows:
            result = row["result"]
            result.skipped = True
            skipped.append(result)
        return skipped