from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox

from uv import __version__
from uv.config import RELEASES_URL
from uv.utils import vtuple, pick_asset
from uv.workers import UpdateCheck


class UpdatesMixin:
    def check_updates(self, silent=True):
        if self._upd is not None and self._upd.isRunning():
            return
        self._upd = UpdateCheck()
        self._upd.result.connect(lambda res: self._on_update_result(res, silent))
        self._upd.start()

    def _on_update_result(self, res, silent):
        if not res["ok"]:
            if not silent:
                QMessageBox.warning(self, "Обновление", f"Не удалось проверить:\n{res['error']}")
            return
        tag = res.get("tag", "")
        if not tag:
            if not silent:
                QMessageBox.information(self, "Обновление",
                                        "Релизов ещё нет — проверка заработает после первого релиза.")
            return
        if vtuple(tag) <= vtuple(__version__):
            if not silent:
                QMessageBox.information(self, "Обновление", f"У вас последняя версия ({__version__}).")
            return
        url = pick_asset(res["assets"]) or res["url"] or RELEASES_URL
        if QMessageBox.question(self, "Доступно обновление",
                                f"Доступна версия {tag.lstrip('v')} (у вас {__version__}).\n"
                                "Открыть страницу загрузки?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                ) == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl(url))
