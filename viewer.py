"""Universal Viewer — точка входа."""
import sys
from PyQt6.QtWidgets import QApplication
from uv.window import UniversalViewer


def main():
    app = QApplication(sys.argv)
    start = sys.argv[1] if len(sys.argv) > 1 else None
    win = UniversalViewer(start)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
