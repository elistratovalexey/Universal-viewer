STYLE = """
QMainWindow, QWidget { background: #121319; color: #e9e7e2; font-size: 13px; }
QWidget#start { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #171a2b, stop:0.42 #1d2340, stop:0.72 #3a1f45, stop:1 #4a2a1c); }
QLabel#brand { font-size: 30px; font-weight: 700; color: #f2f0ec; }
QLabel#hint { color: #a7adc4; font-size: 13px; }
QLabel#sect { color: #22d3ee; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QToolBar { background: #1b1e28; border: 0; spacing: 3px; padding: 6px; }
QToolBar QToolButton { padding: 6px 10px; border-radius: 7px; color: #e9e7e2; }
QToolBar QToolButton:hover { background: #2c3244; }
QToolBar QToolButton:checked { background: #2f6fdd; color: #fff; }
QStatusBar { background: #1b1e28; color: #cfd3e0; }
QGroupBox { border: 1px solid #2a2f3d; border-radius: 10px; margin-top: 12px; padding: 10px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #f5a524; font-weight: 600; }
QPushButton { background: #2f6fdd; color: #fff; border: 0; border-radius: 9px; padding: 10px 16px; font-size: 14px; }
QPushButton:hover { background: #3f80f2; }
QPushButton:disabled { background: #262a35; color: #6b7186; }
QPushButton#ghost { background: #262b38; }
QPushButton#ghost:hover { background: #333a4c; }
QPushButton#danger { background: #b3243f; }
QPushButton#danger:hover { background: #d32f4d; }
QComboBox, QSpinBox, QLineEdit { background: #1c2029; border: 1px solid #313747;
    border-radius: 7px; padding: 5px 8px; color: #e9e7e2; selection-background-color: #2f6fdd; }
QComboBox:hover, QSpinBox:hover, QLineEdit:hover { border-color: #22d3ee; }
QComboBox QAbstractItemView { background: #1c2029; border: 1px solid #313747;
    selection-background-color: #2f6fdd; color: #e9e7e2; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid #3a4152; background: #1c2029; }
QCheckBox::indicator:checked { background: #34d399; border-color: #34d399; }
QSlider::groove:horizontal { height: 6px; background: #262b38; border-radius: 3px; }
QSlider::sub-page:horizontal { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #2f6fdd, stop:0.6 #22d3ee, stop:1 #f0468c); border-radius: 3px; }
QSlider::handle:horizontal { background: #f2f0ec; width: 15px; margin: -6px 0; border-radius: 8px; }
QSlider::handle:horizontal:hover { background: #22d3ee; }
QScrollBar:vertical { background: #171a22; width: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:vertical { background: #38415a; min-height: 34px; border-radius: 6px; }
QScrollBar::handle:vertical:hover { background: #22d3ee; }
QScrollBar:horizontal { background: #171a22; height: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:horizontal { background: #38415a; min-width: 34px; border-radius: 6px; }
QScrollBar::handle:horizontal:hover { background: #f0468c; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle { background: #1b1e28; width: 3px; }
QWidget#searchbar { background: #1b1e28; border-bottom: 1px solid #2a2f3d; }
QWidget#panel { background: #171a22; }
QMenu { background: #1c2029; border: 1px solid #313747; }
QMenu::item { padding: 6px 22px; }
QMenu::item:selected { background: #2f6fdd; }
"""

ARROW_CSS = """
QPushButton { background: rgba(28,32,44,165); color: #f2f0ec; border: 1px solid rgba(34,211,238,70);
    border-radius: 14px; font-size: 36px; padding: 0; }
QPushButton:hover { background: rgba(47,111,221,215); border-color: #22d3ee; }
QPushButton:disabled { background: rgba(24,27,36,90); color: #565c70; border-color: rgba(80,86,105,60); }
"""

THUMB_CSS = """
QPushButton { background: #1c2029; border: 2px solid #2a2f3d; border-radius: 8px; color: #a7adc4; padding: 2px; }
QPushButton:hover { border-color: #f5a524; }
QPushButton:checked { border-color: #22d3ee; background: #23304a; color: #f2f0ec; }
"""

LIGHT = """
QMainWindow, QWidget { background: #f4f1ea; color: #23262e; font-size: 13px; }
QWidget#start { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #fdf6e8, stop:0.45 #f0e7f5, stop:0.75 #e6f0fb, stop:1 #fbe9e2); }
QLabel#brand { font-size: 30px; font-weight: 700; color: #1b1f27; }
QLabel#hint { color: #5d6472; font-size: 13px; }
QLabel#sect { color: #0f7d8c; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QToolBar { background: #e7e2d8; border: 0; spacing: 3px; padding: 6px; }
QToolBar QToolButton { padding: 6px 10px; border-radius: 7px; color: #23262e; }
QToolBar QToolButton:hover { background: #d8d2c6; }
QToolBar QToolButton:checked { background: #1f5fd0; color: #fff; }
QStatusBar { background: #e7e2d8; color: #3a4150; }
QGroupBox { border: 1px solid #d3ccc0; border-radius: 10px; margin-top: 12px; padding: 10px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #b26a00; font-weight: 600; }
QPushButton { background: #1f5fd0; color: #fff; border: 0; border-radius: 9px; padding: 10px 16px; font-size: 14px; }
QPushButton:hover { background: #2a6ee6; }
QPushButton:disabled { background: #ded8cc; color: #8b8578; }
QPushButton#ghost { background: #e2dcd0; color: #23262e; }
QPushButton#ghost:hover { background: #d5cec1; }
QPushButton#danger { background: #c02a44; }
QPushButton#danger:hover { background: #d63451; }
QComboBox, QSpinBox, QLineEdit { background: #fffdf8; border: 1px solid #cdc6b9;
    border-radius: 7px; padding: 5px 8px; color: #23262e; selection-background-color: #1f5fd0; }
QComboBox:hover, QSpinBox:hover, QLineEdit:hover { border-color: #0f7d8c; }
QComboBox QAbstractItemView { background: #fffdf8; border: 1px solid #cdc6b9;
    selection-background-color: #1f5fd0; color: #23262e; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid #bdb6a9; background: #fffdf8; }
QCheckBox::indicator:checked { background: #12876a; border-color: #12876a; }
QSlider::groove:horizontal { height: 6px; background: #ded8cc; border-radius: 3px; }
QSlider::sub-page:horizontal { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #1f5fd0, stop:0.6 #0f7d8c, stop:1 #c02a44); border-radius: 3px; }
QSlider::handle:horizontal { background: #23262e; width: 15px; margin: -6px 0; border-radius: 8px; }
QSlider::handle:horizontal:hover { background: #0f7d8c; }
QScrollBar:vertical { background: #e9e4da; width: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:vertical { background: #b9b1a2; min-height: 34px; border-radius: 6px; }
QScrollBar::handle:vertical:hover { background: #0f7d8c; }
QScrollBar:horizontal { background: #e9e4da; height: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:horizontal { background: #b9b1a2; min-width: 34px; border-radius: 6px; }
QScrollBar::handle:horizontal:hover { background: #c02a44; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle { background: #e7e2d8; width: 3px; }
QWidget#searchbar { background: #e7e2d8; border-bottom: 1px solid #d3ccc0; }
QWidget#panel { background: #efeae1; }
QMenu { background: #fffdf8; border: 1px solid #cdc6b9; }
QMenu::item { padding: 6px 22px; }
QMenu::item:selected { background: #1f5fd0; color: #fff; }
"""
