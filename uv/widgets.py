from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QDialog, QFormLayout,
                             QComboBox, QSpinBox, QDialogButtonBox)

from uv.theme import ARROW_CSS


class ViewPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.searchbar = QWidget()
        self.searchbar.setObjectName("searchbar")
        sb = QHBoxLayout(self.searchbar)
        sb.setContentsMargins(10, 7, 10, 7)
        sb.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по имени…  Enter — далее, Shift+Enter — назад, Esc — закрыть")
        self.count = QLabel("0 / 0")
        self.count.setStyleSheet("color:#22d3ee;")
        b_prev = QPushButton("↑"); b_prev.setObjectName("ghost"); b_prev.setFixedWidth(40)
        b_next = QPushButton("↓"); b_next.setObjectName("ghost"); b_next.setFixedWidth(40)
        b_close = QPushButton("✕"); b_close.setObjectName("ghost"); b_close.setFixedWidth(40)
        sb.addWidget(self.search); sb.addWidget(self.count)
        sb.addWidget(b_prev); sb.addWidget(b_next); sb.addWidget(b_close)
        self.searchbar.hide()
        lay.addWidget(self.searchbar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("background:#121319;")
        self.scroll.setWidget(self.label)
        lay.addWidget(self.scroll, 1)

        self.strip = QScrollArea()
        self.strip.setWidgetResizable(True)
        self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip_host = QWidget()
        self.strip_lay = QHBoxLayout(self.strip_host)
        self.strip_lay.setContentsMargins(8, 6, 8, 6)
        self.strip_lay.setSpacing(6)
        self.strip_lay.addStretch(1)
        self.strip.setWidget(self.strip_host)
        self.strip.hide()
        lay.addWidget(self.strip)

        self.btn_prev = QPushButton("‹", self)
        self.btn_next = QPushButton("›", self)
        for b in (self.btn_prev, self.btn_next):
            b.setStyleSheet(ARROW_CSS)
            b.setFixedSize(48, 96)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.raise_()
        self.btn_prev.clicked.connect(main.prev_item)
        self.btn_next.clicked.connect(main.next_item)

        b_prev.clicked.connect(lambda: main.search_step(-1))
        b_next.clicked.connect(lambda: main.search_step(1))
        b_close.clicked.connect(main.toggle_search)
        self.search.returnPressed.connect(lambda: main.search_step(1))
        self.search.textChanged.connect(main.search_changed)

    def resizeEvent(self, e):
        y = max(0, (self.height() - 96) // 2)
        self.btn_prev.move(14, y)
        self.btn_next.move(self.width() - 48 - 14, y)
        self.btn_prev.raise_()
        self.btn_next.raise_()


class ExportDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Сохранить кадр")
        self.resize(320, 180)
        f = QFormLayout(self)
        self.fmt = QComboBox(); self.fmt.addItems(["PNG", "JPEG", "WebP", "BMP"])
        self.maxw = QSpinBox(); self.maxw.setRange(0, 8000); self.maxw.setValue(0)
        self.maxw.setSpecialValueText("без ограничения")
        self.quality = QSpinBox(); self.quality.setRange(1, 100); self.quality.setValue(92)
        f.addRow("Формат", self.fmt)
        f.addRow("Макс. ширина", self.maxw)
        f.addRow("Качество", self.quality)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                              QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
