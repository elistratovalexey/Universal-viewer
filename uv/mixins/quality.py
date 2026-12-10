"""Высокое качество рендера и справка по горячим клавишам."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QScrollArea


class QualityMixin:
    def toggle_hq(self, checked=None):
        self.hq_on = not getattr(self, "hq_on", False) if checked is None else bool(checked)
        self.cache.clear()
        self.statusBar().showMessage(
            "Высокое качество: " + ("вкл (PDF 300 dpi, без кэша)" if self.hq_on else "выкл"), 4000)
        self.show_current()

    def _render_hq(self, item):
        if item["type"] == "img":
            from uv.imageload import load as load_qimage
            return QPixmap.fromImage(load_qimage(item["path"], item.get("page", 0)))
        if item["type"] == "cbz":
            from core.archives import read_index
            return QPixmap.fromImage(QImage.fromData(read_index(item["path"], item["page"])))
        import fitz
        doc = fitz.open(item["path"])
        try:
            pix = doc[item["page"]].get_pixmap(dpi=300)
            pm = QPixmap()
            pm.loadFromData(pix.tobytes("png"))
        finally:
            doc.close()
        return pm

    def help_dialog(self, *a):
        rows = [
            ("Листание", "← → , Space, PgUp/PgDn, Home/End, стрелки ‹ ›"),
            ("Зум", "колесо мыши (к курсору), + / −, слайдер"),
            ("Вписать / 100%", "F / 1,  0 — вписать"),
            ("Панорама", "зажать ЛКМ и тянуть (в зуме)"),
            ("Поворот / отражение", "R / Shift+R,  [  ]"),
            ("Разворот / манга", "D / M"),
            ("Ночь / поля", "I / кнопка «✂ Поля»"),
            ("Высокое качество", "H"),
            ("Слайдшоу / случайно", "S / 🧰 → «🔀 Случайный порядок»"),
            ("Полный экран / панель", "F11 / P"),
            ("Поиск по имени", "Ctrl+F,  Enter / Shift+Enter"),
            ("Поиск по тексту PDF", "Ctrl+Shift+F"),
            ("Оглавление / страница", "📑 / G"),
            ("Закладки", "B — поставить, 📚 — список"),
            ("Рейтинг", "Ctrl+0 … Ctrl+5"),
            ("Корзина / приёмник", "Del / Ctrl+K, Ctrl+M"),
            ("Переименовать / печать", "F2 / Ctrl+P"),
            ("EXIF / гистограмма / лупа", "E / 📊 / зажать Alt"),
            ("Буфер / вставить", "Ctrl+C, Ctrl+Shift+C / Ctrl+V"),
            ("Справка", "F1"),
        ]
        dlg = QDialog(self)
        dlg.setWindowTitle("Горячие клавиши")
        dlg.resize(560, 620)
        v = QVBoxLayout(dlg)
        sv = QScrollArea()
        sv.setWidgetResizable(True)
        host = QLabel(
            "<table cellspacing='6'>"
            + "".join(
                "<tr><td style='color:#22d3ee;font-weight:600'>{}</td>"
                "<td style='color:#e9e7e2'>{}</td></tr>".format(k, val)
                for k, val in rows)
            + "</table>")
        host.setTextFormat(Qt.TextFormat.RichText)
        host.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        sv.setWidget(host)
        v.addWidget(sv)
        dlg.exec()
