import sys
import os
import fitz  # PyMuPDF
from PyQt6.QtWidgets import QApplication, QMainWindow, QLabel, QScrollArea, QStatusBar, QFileDialog
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt


class UniversalViewer(QMainWindow):
    def __init__(self, start_path=None):
        super().__init__()
        self.setWindowTitle("Универсальный просмотрщик")
        self.resize(1000, 700)

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(self.label)
        self.scroll_area.setWidgetResizable(True)
        self.setCentralWidget(self.scroll_area)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.items = []
        self.current_index = 0
        self.current_doc = None

        if start_path and os.path.exists(start_path):
            if os.path.isdir(start_path):
                self.load_folder(start_path)
            else:
                self.load_folder(os.path.dirname(start_path))
                base = os.path.basename(start_path)
                for i, item in enumerate(self.items):
                    if item['path'].endswith(base):
                        self.current_index = i
                        break

        if not self.items:
            self.open_folder_dialog()
        else:
            self.show_current()

    def load_folder(self, folder_path):
        self.items = []
        self.current_doc = None
        img_exts = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp'}

        files = sorted(
            f for f in os.listdir(folder_path)
            if os.path.isfile(os.path.join(folder_path, f))
        )

        for f in files:
            ext = os.path.splitext(f)[1].lower()
            full_path = os.path.join(folder_path, f)

            if ext in img_exts:
                self.items.append({'type': 'img', 'path': full_path, 'page': 0, 'name': f})
            elif ext == '.pdf':
                try:
                    doc = fitz.open(full_path)
                    for page_num in range(len(doc)):
                        self.items.append({
                            'type': 'pdf',
                            'path': full_path,
                            'page': page_num,
                            'name': f"{f} [стр. {page_num + 1}]"
                        })
                    doc.close()
                except Exception as e:
                    print(f"Ошибка чтения PDF {f}: {e}")

    def get_pixmap(self, item):
        if item['type'] == 'img':
            return QPixmap(item['path'])

        if not self.current_doc or self.current_doc.name != item['path']:
            if self.current_doc:
                self.current_doc.close()
            self.current_doc = fitz.open(item['path'])

        page = self.current_doc[item['page']]
        pix = page.get_pixmap(dpi=150)
        pixmap = QPixmap()
        pixmap.loadFromData(pix.tobytes("png"))
        return pixmap

    def show_current(self):
        if not self.items:
            self.label.setText("Папка пуста или нет поддерживаемых файлов")
            return

        item = self.items[self.current_index]
        pixmap = self.get_pixmap(item)
        scaled = pixmap.scaled(
            self.scroll_area.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.label.setPixmap(scaled)
        self.setWindowTitle(f"{item['name']} - Просмотрщик")
        self.status_bar.showMessage(
            f"Файл {self.current_index + 1} из {len(self.items)} | {item['name']}"
        )

    def next_item(self):
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_current()

    def prev_item(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.show_current()

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку")
        if folder:
            self.load_folder(folder)
            self.current_index = 0
            self.show_current()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Space):
            self.next_item()
        elif event.key() == Qt.Key.Key_Left:
            self.prev_item()
        elif event.key() == Qt.Key.Key_O:
            self.open_folder_dialog()
        elif event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.show_current()

    def closeEvent(self, event):
        if self.current_doc:
            self.current_doc.close()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    start_path = sys.argv[1] if len(sys.argv) > 1 else None
    viewer = UniversalViewer(start_path)
    viewer.show()
    sys.exit(app.exec())
