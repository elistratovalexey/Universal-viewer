"""Рейтинги, сортировка по папкам, переименование, печать, контактный лист, дубликаты."""
import hashlib
import os
import shutil

from PyQt6.QtCore import Qt, QStandardPaths
from PyQt6.QtGui import QPainter, QImage, QColor, QFont
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QListWidget, QPushButton, QInputDialog,
                             QMessageBox, QFileDialog, QProgressDialog, QApplication)

from core.ratings import Ratings


class OrganizeMixin:
    @property
    def ratings(self):
        if not hasattr(self, "_rt"):
            base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
            os.makedirs(base, exist_ok=True)
            self._rt = Ratings(os.path.join(base, "ratings.json"))
        return self._rt

    def set_rating(self, n):
        if not self.items:
            return
        it = self.items[self.idx]
        if not it.get("path"):
            return
        self.ratings.set(it["path"], n)
        self.statusBar().showMessage("★" * n + "☆" * (5 - n) + "  " + it["name"], 3000)

    def rating_filter_dialog(self, *a):
        n, ok = QInputDialog.getInt(self, "Фильтр по рейтингу",
                                    "Показывать файлы с рейтингом не ниже (0 — все):",
                                    getattr(self, "rating_min", 0), 0, 5)
        if ok:
            self.rating_min = n
            if self.folder:
                self.load_folder(self.folder)

    # ---------- быстрая сортировка ----------
    def choose_target(self, *a):
        d = QFileDialog.getExistingDirectory(self, "Папка-приёмник",
                                             self.settings.value("target", ""))
        if d:
            self.settings.setValue("target", d)
            self.statusBar().showMessage("Приёмник: " + d, 5000)

    def _target(self):
        d = self.settings.value("target", "")
        if not d or not os.path.isdir(d):
            self.choose_target()
            d = self.settings.value("target", "")
        return d if d and os.path.isdir(d) else None

    def quick_copy(self, *a):
        d = self._target()
        if not d or not self.items:
            return
        src = self.items[self.idx].get("path", "")
        if not src:
            return
        try:
            shutil.copy2(src, os.path.join(d, os.path.basename(src)))
            self.statusBar().showMessage("Скопировано → " + d, 4000)
        except Exception as e:
            QMessageBox.warning(self, "Копирование", str(e))

    def quick_move(self, *a):
        d = self._target()
        if not d or not self.items:
            return
        src = self.items[self.idx].get("path", "")
        if not src:
            return
        try:
            shutil.move(src, os.path.join(d, os.path.basename(src)))
        except Exception as e:
            QMessageBox.warning(self, "Перемещение", str(e))
            return
        self.items = [x for x in self.items if x.get("path") != src]
        if not self.items:
            self.stack.setCurrentIndex(0)
            return
        self.idx = min(self.idx, len(self.items) - 1)
        self._build_strip()
        self.show_current()
        self.statusBar().showMessage("Перемещено → " + d, 4000)

    # ---------- переименование ----------
    def rename_current(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        src = it.get("path", "")
        if not src:
            return
        name, ok = QInputDialog.getText(self, "Переименовать", "Новое имя:", text=os.path.basename(src))
        if not ok or not name or name == os.path.basename(src):
            return
        dst = os.path.join(os.path.dirname(src), name)
        try:
            os.rename(src, dst)
        except Exception as e:
            QMessageBox.warning(self, "Переименование", str(e))
            return
        for x in self.items:
            if x.get("path") == src:
                x["path"] = dst
                x["name"] = name if x["type"] == "img" and x["page"] == 0 else \
                    f"{name} [{x['page'] + 1}]"
        self._build_strip()
        self.show_current()

    def batch_rename(self, *a):
        if not self.folder:
            return
        tpl, ok = QInputDialog.getText(
            self, "Пакетное переименование",
            "Шаблон: {n} номер, {name} имя, {ext} расширение", text="{n}_{name}{ext}")
        if not ok or "{n}" not in tpl:
            return
        paths, seen = [], set()
        for x in self.items:
            p = x.get("path", "")
            if p and p not in seen:
                seen.add(p)
                paths.append(p)
        done = 0
        for i, src in enumerate(paths, 1):
            stem, ext = os.path.splitext(os.path.basename(src))
            new = tpl.format(n=i, name=stem, ext=ext)
            dst = os.path.join(os.path.dirname(src), new)
            if dst == src or os.path.exists(dst):
                continue
            try:
                os.rename(src, dst)
                for x in self.items:
                    if x.get("path") == src:
                        x["path"] = dst
                        x["name"] = new if x["page"] == 0 else f"{new} [{x['page'] + 1}]"
                done += 1
            except Exception:
                pass
        self._build_strip()
        self.show_current()
        QMessageBox.information(self, "Готово", f"Переименовано файлов: {done}")

    # ---------- печать ----------
    def print_current(self, *a):
        if self._base is None:
            return
        try:
            from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
        except Exception:
            QMessageBox.warning(self, "Печать", "Модуль печати недоступен.")
            return
        pr = QPrinter(QPrinter.PrinterMode.HighResolution)
        dlg = QPrintDialog(pr, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        p = QPainter(pr)
        rect = pr.pageRect(QPrinter.Unit.DevicePixel)
        pm = self._base.scaled(int(rect.width()), int(rect.height()),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap(int(rect.x() + (rect.width() - pm.width()) / 2),
                     int(rect.y() + (rect.height() - pm.height()) / 2), pm)
        p.end()

    # ---------- контактный лист ----------
    def contact_sheet(self, *a):
        if not self.items:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Контактный лист",
                                              os.path.join(self.folder or "", "contact_sheet.png"),
                                              "PNG (*.png)")
        if not path:
            return
        items = self.items[:300]
        cols, cell, pad, cap = 5, 220, 10, 22
        rows = (len(items) + cols - 1) // cols
        img = QImage(cols * (cell + pad) + pad, rows * (cell + pad + cap) + pad,
                     QImage.Format.Format_RGB32)
        img.fill(QColor(18, 19, 25))
        p = QPainter(img)
        p.setPen(QColor(230, 230, 225))
        p.setFont(QFont("Sans", 8))
        dlg = QProgressDialog("Сборка листа…", "Отмена", 0, len(items), self)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        for i, it in enumerate(items):
            if dlg.wasCanceled():
                break
            dlg.setValue(i)
            QApplication.processEvents()
            try:
                pm = self._image_for(it)
                if pm.isNull():
                    continue
                th = pm.scaled(cell, cell, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
                x = pad + (i % cols) * (cell + pad)
                y = pad + (i // cols) * (cell + pad + cap)
                p.drawPixmap(x + (cell - th.width()) // 2, y + (cell - th.height()) // 2, th)
                p.drawText(x, y + cell + 14, it["name"][:34])
            except Exception:
                pass
        p.end()
        dlg.setValue(len(items))
        img.save(path, "PNG")
        self.statusBar().showMessage("Контактный лист: " + path, 6000)

    # ---------- дубликаты ----------
    def duplicates_dialog(self, *a):
        if not self.folder:
            return
        by_size = {}
        for x in self.items:
            p = x.get("path", "")
            if p and os.path.isfile(p):
                try:
                    by_size.setdefault(os.path.getsize(p), set()).add(p)
                except Exception:
                    pass
        groups = {}
        for size, paths in by_size.items():
            if len(paths) < 2:
                continue
            for p in paths:
                try:
                    h = hashlib.sha1()
                    with open(p, "rb") as f:
                        for chunk in iter(lambda: f.read(1 << 20), b""):
                            h.update(chunk)
                    groups.setdefault(h.hexdigest(), []).append(p)
                except Exception:
                    pass
        dups = [g for g in groups.values() if len(g) > 1]
        if not dups:
            QMessageBox.information(self, "Дубликаты", "Дубликатов не найдено.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Дубликаты: {len(dups)} групп")
        dlg.resize(620, 520)
        v = QVBoxLayout(dlg)
        lst = QListWidget()
        flat = []
        for gi, g in enumerate(dups, 1):
            for p in sorted(g):
                lst.addItem(f"группа {gi} · {os.path.basename(p)}")
                flat.append(p)
        v.addWidget(lst)
        b = QPushButton("Перейти к файлу")
        v.addWidget(b)

        def go():
            r = lst.currentRow()
            if 0 <= r < len(flat):
                for i, x in enumerate(self.items):
                    if x.get("path") == flat[r]:
                        dlg.accept()
                        self.goto_index(i)
                        return

        b.clicked.connect(go)
        lst.itemDoubleClicked.connect(lambda *_: go())
        dlg.exec()
