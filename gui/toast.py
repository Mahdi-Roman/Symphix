"""
toast.py
--------
JOB OF THIS FILE (and only this file): show a small, temporary,
semi-transparent notification that fades in, stays for a couple of
seconds, then fades out and disappears on its own - a "toast," in UI
terminology (the name comes from a slice of toast popping up and back
down, like early mobile notification styles).

WHY THIS IS SEPARATE FROM THE LOG BOX:
The log box is a permanent, scrollable HISTORY of everything that
happened - great for looking back, easy to lose a single important line
in in the moment. A toast is the opposite: impossible to miss right now,
gone shortly after. We use both together for important transient events
(like "pausing..." or "aborting...") - logged permanently AND announced
immediately.
"""

from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation

from gui.styles import LOG_COLORS


class Toast(QWidget):
    def __init__(self, parent, message: str, level: str = "info", duration_ms: int = 2500):
        # Qt.Tool = doesn't show up as its own taskbar entry
        # Qt.FramelessWindowHint = no title bar/borders, just our own styled box
        # Qt.WindowStaysOnTopHint = always visible above the main window
        flags = (Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint)
        super().__init__(parent, flags)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)   # allows real transparency + rounded corners
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)    # never steals keyboard focus from the main window

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        color = LOG_COLORS.get(level, LOG_COLORS["info"])
        label = QLabel(message)
        label.setWordWrap(True)
        label.setStyleSheet(f"""
            QLabel {{
                background-color: rgba(22, 22, 31, 235);
                color: {color};
                border: 1px solid rgba(157, 124, 245, 160);
                border-radius: 10px;
                padding: 10px 20px;
                font-size: 13px;
                font-weight: 600;
            }}
        """)
        layout.addWidget(label)

        self.adjustSize()
        self._position_over_parent(parent)

        self.setWindowOpacity(0.0)
        self.show()
        self._fade_in()

        QTimer.singleShot(duration_ms, self._fade_out)

    def _position_over_parent(self, parent):
        """Centers the toast near the bottom of the main window, like a
        typical mobile/app notification, rather than the screen corner."""
        if parent:
            parent_geo = parent.frameGeometry()
            x = parent_geo.center().x() - self.width() // 2
            y = parent_geo.bottom() - self.height() - 60
        else:
            x, y = 100, 100
        self.move(x, y)

    def _fade_in(self):
        self._anim_in = QPropertyAnimation(self, b"windowOpacity")
        self._anim_in.setDuration(200)
        self._anim_in.setStartValue(0.0)
        self._anim_in.setEndValue(0.95)
        self._anim_in.start()

    def _fade_out(self):
        self._anim_out = QPropertyAnimation(self, b"windowOpacity")
        self._anim_out.setDuration(400)
        self._anim_out.setStartValue(self.windowOpacity())
        self._anim_out.setEndValue(0.0)
        self._anim_out.finished.connect(self._on_fade_out_finished)
        self._anim_out.start()

    def _on_fade_out_finished(self):
        self.hide()
        self.deleteLater()  # actually free the widget once it's invisible


def show_toast(parent, message: str, level: str = "info", duration_ms: int = 2500):
    """
    Convenience function - the rest of the app should call THIS, not
    the Toast class directly. Handles keeping a temporary reference so
    Python's garbage collector doesn't delete the toast mid-animation
    (the same "keep a reference on self" issue we handled for the debug
    dialog and background worker earlier).
    """
    toast = Toast(parent, message, level, duration_ms)

    if not hasattr(parent, "_active_toasts"):
        parent._active_toasts = []
    parent._active_toasts.append(toast)

    def _cleanup():
        if toast in parent._active_toasts:
            parent._active_toasts.remove(toast)

    toast.destroyed.connect(_cleanup)
    return toast