"""
styles.py
---------
JOB OF THIS FILE (and only this file): define what the app LOOKS like.

Every color, rounded corner, and font in the app's window is decided here,
in one place. If you ever want to change the accent color, or make
buttons more/less rounded, you edit THIS file only - main_window.py and
manual_entry_dialog.py never contain colors or sizes directly, they just
reference widget names that this file's stylesheet targets.

TWO DIFFERENT STYLING SYSTEMS AT PLAY HERE:
1. QSS (Qt Style Sheet) - controls the look of WIDGETS (buttons, boxes,
   checkboxes). It's deliberately similar to CSS for web pages, just for
   desktop apps instead. This is the big STYLESHEET string below.
2. Plain color constants (LOG_COLORS) - QSS can't control individual
   colored WORDS inside a text box. Our log needs different colors per
   line (green for success, red for errors), so main_window.py will use
   these hex codes directly when inserting each log line's text.
"""

# ---------------------------------------------------------------------------
# Color palette - change these and the whole app's look updates, since
# every QSS rule below references these same values.
# ---------------------------------------------------------------------------
COLOR_BACKGROUND = "#1e1e2e"        # main window background (deep charcoal-purple)
COLOR_SURFACE = "#282838"           # panels, input boxes - slightly lighter than background
COLOR_SURFACE_HOVER = "#33334a"     # hover state for interactive surfaces
COLOR_BORDER = "#3a3a52"            # subtle borders between sections
COLOR_TEXT = "#e0e0f0"              # main readable text color
COLOR_TEXT_DIM = "#8888a0"          # secondary/less important text
COLOR_ACCENT = "#9d7cf5"            # primary accent - buttons, focus highlights (soft violet)
COLOR_ACCENT_HOVER = "#b299ff"      # accent color when hovered
COLOR_ACCENT_PRESSED = "#8564e0"    # accent color while actively being clicked

# Log line colors - used directly in main_window.py's log-writing code,
# NOT through QSS, since QSS can't target individual lines of text.
LOG_COLORS = {
    "info": "#8888a0",      # neutral/step-by-step updates (dim gray)
    "success": "#7ee787",   # something worked (green)
    "warning": "#f5d76e",   # partial problem, app kept going (yellow)
    "error": "#f56b6b",     # real failure for this file (red)
}


STYLESHEET = f"""
/* ---------- Overall window ---------- */
QWidget {{
    background-color: {COLOR_BACKGROUND};
    color: {COLOR_TEXT};
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background-color: {COLOR_ACCENT};
    color: #1a1a1a;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {COLOR_ACCENT_HOVER};
}}
QPushButton:pressed {{
    background-color: {COLOR_ACCENT_PRESSED};
}}
QPushButton:disabled {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_DIM};
}}

/* A secondary button style for less important actions (e.g. "Browse...")
   Applied in code via: button.setProperty("secondary", True) */
QPushButton[secondary="true"] {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT};
    border: 1px solid {COLOR_BORDER};
}}
QPushButton[secondary="true"]:hover {{
    background-color: {COLOR_SURFACE_HOVER};
}}

/* ---------- Checkboxes ---------- */
QCheckBox {{
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid {COLOR_BORDER};
    background-color: {COLOR_SURFACE};
}}
QCheckBox::indicator:checked {{
    background-color: {COLOR_ACCENT};
    border: 1px solid {COLOR_ACCENT};
}}

/* ---------- Text inputs / path fields ---------- */
QLineEdit {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 6px 10px;
}}
QLineEdit:focus {{
    border: 1px solid {COLOR_ACCENT};
}}

/* ---------- The log box ---------- */
QTextEdit#logBox {{
    background-color: #16161f;
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
    padding: 8px;
}}

/* ---------- Group boxes (section containers) ---------- */
QGroupBox {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 12px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: {COLOR_TEXT_DIM};
}}

/* ---------- Progress bar ---------- */
QProgressBar {{
    background-color: {COLOR_SURFACE};
    border: none;
    border-radius: 6px;
    text-align: center;
    height: 18px;
}}
QProgressBar::chunk {{
    background-color: {COLOR_ACCENT};
    border-radius: 6px;
}}

/* ---------- Scrollbars (so they match the dark theme too) ---------- */
QScrollBar:vertical {{
    background: {COLOR_BACKGROUND};
    width: 10px;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_BORDER};
    border-radius: 5px;
    min-height: 20px;
}}
QScrollBar::handle:vertical:hover {{
    background: {COLOR_TEXT_DIM};
}}
"""