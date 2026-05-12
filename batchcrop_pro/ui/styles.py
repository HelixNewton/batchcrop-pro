"""Dark theme QSS stylesheet for BatchCrop Pro."""

DARK_QSS = """
/* ── Global ──────────────────────────────────────────────────────────── */
* {
    font-family: "Segoe UI", "Inter", "Ubuntu", sans-serif;
    font-size: 13px;
    color: #e0e0e0;
}

QMainWindow, QDialog, QWidget {
    background-color: #1a1b2e;
}

/* ── Panels / frames ─────────────────────────────────────────────────── */
QFrame {
    background-color: #1a1b2e;
    border: none;
}

QFrame#panel {
    background-color: #23243a;
    border-radius: 8px;
}

QFrame#separator {
    background-color: #2d2f4a;
    max-width: 1px;
    min-width: 1px;
}

/* ── Toolbar ─────────────────────────────────────────────────────────── */
QToolBar {
    background-color: #16172a;
    border-bottom: 1px solid #2d2f4a;
    spacing: 4px;
    padding: 4px 8px;
}

QToolButton {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 5px 10px;
    color: #b0b8d0;
}

QToolButton:hover {
    background-color: #2d2f4a;
    color: #e0e0e0;
}

QToolButton:pressed {
    background-color: #383a5a;
}

/* ── Menu bar ────────────────────────────────────────────────────────── */
QMenuBar {
    background-color: #16172a;
    border-bottom: 1px solid #2d2f4a;
    padding: 2px;
}

QMenuBar::item {
    background-color: transparent;
    padding: 5px 12px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background-color: #2d2f4a;
}

QMenu {
    background-color: #23243a;
    border: 1px solid #383a5a;
    border-radius: 6px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 28px 6px 16px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #4c6ef5;
}

QMenu::separator {
    height: 1px;
    background-color: #2d2f4a;
    margin: 4px 8px;
}

/* ── Status bar ──────────────────────────────────────────────────────── */
QStatusBar {
    background-color: #16172a;
    border-top: 1px solid #2d2f4a;
    padding: 2px 8px;
    color: #888;
}

/* ── Scroll areas ────────────────────────────────────────────────────── */
QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background-color: #1a1b2e;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background-color: #383a5a;
    border-radius: 4px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background-color: #4c4e70;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: #1a1b2e;
    height: 8px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal {
    background-color: #383a5a;
    border-radius: 4px;
    min-width: 20px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #4c4e70;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* ── List/Tree widgets ───────────────────────────────────────────────── */
QListWidget {
    background-color: #1a1b2e;
    border: none;
    outline: none;
}

QListWidget::item {
    padding: 2px;
    border-radius: 4px;
}

QListWidget::item:selected {
    background-color: #2a3a7a;
}

QListWidget::item:hover {
    background-color: #252640;
}

/* ── Buttons ─────────────────────────────────────────────────────────── */
QPushButton {
    background-color: #2d2f4a;
    border: 1px solid #383a5a;
    border-radius: 7px;
    padding: 7px 18px;
    font-weight: 500;
    color: #e0e0e0;
}

QPushButton:hover {
    background-color: #383a5a;
    border-color: #4c4e70;
}

QPushButton:pressed {
    background-color: #1e2038;
}

QPushButton:disabled {
    color: #555;
    background-color: #1e2038;
    border-color: #2d2f4a;
}

QPushButton#primary {
    background-color: #4c6ef5;
    border-color: #5c7ef5;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#primary:hover {
    background-color: #5c7ef5;
}

QPushButton#primary:pressed {
    background-color: #3a5ce0;
}

QPushButton#primary:disabled {
    background-color: #2a3060;
    border-color: #2a3060;
    color: #6080cc;
}

QPushButton#danger {
    background-color: #7a2020;
    border-color: #8a2828;
    color: #ffcccc;
}

QPushButton#danger:hover {
    background-color: #902828;
}

/* ── Labels ──────────────────────────────────────────────────────────── */
QLabel {
    background-color: transparent;
    border: none;
}

QLabel#heading {
    font-size: 14px;
    font-weight: 700;
    color: #c8d0f8;
}

QLabel#subheading {
    font-size: 12px;
    font-weight: 600;
    color: #8890b8;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QLabel#status_ok {
    color: #81c784;
    font-weight: 600;
}

QLabel#status_error {
    color: #e57373;
    font-weight: 600;
}

/* ── Input fields ────────────────────────────────────────────────────── */
QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #12132a;
    border: 1px solid #2d2f4a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #e0e0e0;
    selection-background-color: #4c6ef5;
}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #4c6ef5;
}

QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    background-color: #2d2f4a;
    border: none;
    width: 18px;
    border-radius: 3px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #4c6ef5;
}

/* ── Combo box ───────────────────────────────────────────────────────── */
QComboBox {
    background-color: #12132a;
    border: 1px solid #2d2f4a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #e0e0e0;
    min-width: 100px;
}

QComboBox:hover {
    border-color: #4c4e70;
}

QComboBox:focus {
    border-color: #4c6ef5;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #23243a;
    border: 1px solid #383a5a;
    border-radius: 6px;
    selection-background-color: #4c6ef5;
    outline: none;
    padding: 4px;
}

/* ── Sliders ─────────────────────────────────────────────────────────── */
QSlider::groove:horizontal {
    height: 4px;
    background-color: #2d2f4a;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background-color: #4c6ef5;
    width: 16px;
    height: 16px;
    border-radius: 8px;
    margin: -6px 0;
}

QSlider::handle:horizontal:hover {
    background-color: #6888ff;
}

QSlider::sub-page:horizontal {
    background-color: #4c6ef5;
    border-radius: 2px;
}

/* ── Progress bar ────────────────────────────────────────────────────── */
QProgressBar {
    background-color: #12132a;
    border: 1px solid #2d2f4a;
    border-radius: 6px;
    height: 16px;
    text-align: center;
    color: #ffffff;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4c6ef5, stop:1 #7a9bf5);
    border-radius: 5px;
}

/* ── Check box ───────────────────────────────────────────────────────── */
QCheckBox {
    spacing: 8px;
    color: #c0c8e0;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 2px solid #383a5a;
    border-radius: 4px;
    background-color: #12132a;
}

QCheckBox::indicator:checked {
    background-color: #4c6ef5;
    border-color: #4c6ef5;
    image: url(none);
}

QCheckBox::indicator:hover {
    border-color: #4c6ef5;
}

/* ── Radio button ────────────────────────────────────────────────────── */
QRadioButton {
    spacing: 8px;
    color: #c0c8e0;
}

QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border: 2px solid #383a5a;
    border-radius: 8px;
    background-color: #12132a;
}

QRadioButton::indicator:checked {
    background-color: #4c6ef5;
    border-color: #4c6ef5;
}

QRadioButton::indicator:hover {
    border-color: #4c6ef5;
}

/* ── Group box ───────────────────────────────────────────────────────── */
QGroupBox {
    border: 1px solid #2d2f4a;
    border-radius: 8px;
    margin-top: 14px;
    padding-top: 8px;
    font-weight: 600;
    color: #8890b8;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    color: #8890b8;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* ── Tab widget ──────────────────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #2d2f4a;
    border-radius: 0 8px 8px 8px;
    background-color: #23243a;
}

QTabBar::tab {
    background-color: #1a1b2e;
    border: 1px solid #2d2f4a;
    border-bottom: none;
    padding: 8px 20px;
    border-radius: 6px 6px 0 0;
    color: #888;
}

QTabBar::tab:selected {
    background-color: #23243a;
    color: #e0e0e0;
    border-color: #2d2f4a;
}

QTabBar::tab:hover {
    background-color: #252640;
    color: #c0c0e0;
}

/* ── Splitter ────────────────────────────────────────────────────────── */
QSplitter::handle {
    background-color: #2d2f4a;
}

QSplitter::handle:horizontal {
    width: 2px;
}

QSplitter::handle:vertical {
    height: 2px;
}

QSplitter::handle:hover {
    background-color: #4c6ef5;
}

/* ── Text edit (log) ─────────────────────────────────────────────────── */
QTextEdit, QPlainTextEdit {
    background-color: #0f1020;
    border: 1px solid #2d2f4a;
    border-radius: 6px;
    color: #a0b0d0;
    font-family: "JetBrains Mono", "Fira Code", "Courier New", monospace;
    font-size: 12px;
    padding: 4px;
}

/* ── Tooltip ─────────────────────────────────────────────────────────── */
QToolTip {
    background-color: #23243a;
    border: 1px solid #383a5a;
    border-radius: 4px;
    color: #e0e0e0;
    padding: 4px 8px;
}
"""
