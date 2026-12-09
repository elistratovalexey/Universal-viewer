"""Universal Viewer — точка входа."""
import os
import sys
import traceback

from PyQt6.QtWidgets import QApplication, QMessageBox

LOG = os.path.join(os.path.expanduser("~"), ".universal-viewer-error.log")


def _hook(t, v, tb):
    text = "".join(traceback.format_exception(t, v, tb))
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass
    sys.stderr.write(text)
    try:
        QMessageBox.critical(None, "Ошибка Universal Viewer",
                             text[-1800:] + "\n\nЛог: " + LOG)
    except Exception:
        pass


sys.excepthook = _hook

from uv.window import UniversalViewer


def main():
    app = QApplication(sys.argv)
    start = sys.argv[1] if len(sys.argv) > 1 else None
    win = UniversalViewer(start)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
