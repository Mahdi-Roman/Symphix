"""
splash_screen.py
------------------
JOB OF THIS FILE (and only this file): show the intro animation as a
loading screen while the app checks internet connectivity, then signal
that it's time to open the real main window.

WHY CHECK INTERNET CONNECTIVITY HERE, AT ALL:
Nearly everything this app does (fingerprinting, metadata, cover art,
lyrics) requires internet access. Checking once, upfront, with a clear
visual result, is far friendlier than the user clicking "Process" and
only then discovering every single file fails with a network error.

WHY THIS DOESN'T BLOCK THE APP FROM OPENING ON FAILURE:
Even with no internet, basic things (browsing to select files, adjusting
settings) still work fine locally. So a failed check shows a clear
warning and continues anyway, rather than trapping the user on the splash
screen - the real consequences of no internet show up naturally later,
with a clear reason, if they try to actually process a file.

WHY QMovie FOR THE ANIMATED BACKGROUND:
QMovie is Qt's built-in class for playing animated GIFs - already part
of PySide6, no extra dependency needed. It handles looping automatically
and decodes one frame at a time, which is exactly what we need for a
lightweight looping intro animation. (MP4 would require pulling in Qt's
separate QtMultimedia module and manually wiring up a media player,
audio output, and looping logic - much more setup for the same visual
result, which is why GIF is the easier choice here.)
"""

import socket

from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PySide6.QtCore import Qt, QTimer, QThread, Signal
from PySide6.QtGui import QMovie, QPainter


class ConnectivityChecker(QThread):
    """
    Checking the network is a blocking operation (it has to wait for a
    real connection attempt or a timeout) - so, same principle as
    BatchWorker, this runs on a background thread so the splash screen's
    fade-in animation and UI stay smooth instead of freezing.
    """
    result = Signal(bool)

    def run(self):
        try:
            socket.setdefaulttimeout(3)
            # Connecting to a well-known, always-on address (Google's public
            # DNS server) is a standard lightweight way to check for a
            # working internet connection without depending on any one
            # website (like our own APIs) being up.
            test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_socket.connect(("8.8.8.8", 53))
            test_socket.close()
            self.result.emit(True)
        except OSError:
            self.result.emit(False)


class SplashScreen(QWidget):
    finished = Signal()  # emitted once it's time to show the real main window

    def __init__(self, intro_gif_path: str, github_url: str):
        # Frameless + always-on-top = a clean splash screen with no title
        # bar, borders, or taskbar clutter - just the animation and our text.
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(832, 468)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # QMovie decodes the GIF frame by frame. Rather than restructure
        # the widget into background/foreground layers, we keep the same
        # trick as before: paintEvent() draws the CURRENT frame as our
        # background, and Qt automatically draws the child text labels
        # on top of that afterward - frameChanged just tells us when a
        # new frame is ready so we know to repaint.
        self._movie = QMovie(intro_gif_path)
        self._movie.frameChanged.connect(lambda _: self.update())
        self._movie.start()

        self._build_ui(github_url)
        self._center_on_screen()

        self._fade_in()

        self.checker = ConnectivityChecker()
        self.checker.result.connect(self._on_connectivity_result)
        self.checker.start()

    def _build_ui(self, github_url: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)

        layout.addStretch()

        self.status_label = QLabel("Checking internet connection...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet(
            "color: #e0e0f0; font-size: 13px; background: transparent;"
        )
        layout.addWidget(self.status_label)

        github_label = QLabel(f'<a href="{github_url}" style="color:#b299ff;">{github_url}</a>')
        github_label.setTextFormat(Qt.TextFormat.RichText)
        github_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        github_label.setOpenExternalLinks(True)
        github_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        github_label.setStyleSheet("font-size: 13px; background: transparent; margin-top: 6px;")
        layout.addWidget(github_label)

    def _center_on_screen(self):
        from PySide6.QtGui import QGuiApplication
        screen_geometry = QGuiApplication.primaryScreen().geometry()
        x = (screen_geometry.width() - self.width()) // 2
        y = (screen_geometry.height() - self.height()) // 2
        self.move(x, y)

    def paintEvent(self, event):
        """
        Draws the GIF's CURRENT frame as the background, scaled to fill
        the window, BEFORE Qt draws the text labels on top of it (child
        widgets always render after their parent's paintEvent). Called
        automatically every time a new frame is ready, via frameChanged.
        """
        painter = QPainter(self)
        current_frame = self._movie.currentPixmap()
        if current_frame.isNull():
            return

        scaled = current_frame.scaled(
            self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        # Center the scaled frame if its aspect ratio doesn't exactly
        # match the window's, so it doesn't look off-center or stretched.
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)

    def _fade_in(self):
        from PySide6.QtCore import QPropertyAnimation
        self.setWindowOpacity(0.0)
        self.show()
        self._anim = QPropertyAnimation(self, b"windowOpacity")
        self._anim.setDuration(400)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _on_connectivity_result(self, is_connected: bool):
        if is_connected:
            self.status_label.setText("Connected")
            self.status_label.setStyleSheet(
                "color: #7ee787; font-size: 13px; font-weight: 600; background: transparent;"
            )
        else:
            self.status_label.setText(
                "No internet connection detected"
            )
            self.status_label.setStyleSheet(
                "color: #f56b6b; font-size: 13px; font-weight: 600; background: transparent;"
            )

        # A short pause after showing the result, so the user actually
        # has time to read it, before moving on to the main window.
        QTimer.singleShot(3000, self._finish)

    def _finish(self):
        self._movie.stop()  # free up the decoder/timer before closing
        self.finished.emit()
        self.close()