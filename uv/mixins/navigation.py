from PyQt6.QtWidgets import QToolBar


class NavigationMixin:
    def goto_index(self, i):
        if 0 <= i < len(self.items):
            self._stop_slide()
            self.idx = i
            self.show_current()

    def _stop_slide(self):
        if self.slide_timer.isActive():
            self.slide_timer.stop()
            self.slide_action.setChecked(False)
            self.slide_chk.setChecked(False)

    def next_item(self, *a):
        self._stop_slide()
        if self.items and self.idx < len(self.items) - 1:
            self.idx += 1
            self.show_current()

    def prev_item(self, *a):
        self._stop_slide()
        if self.items and self.idx > 0:
            self.idx -= 1
            self.show_current()

    def toggle_shuffle(self, checked=None):
        self.shuffle_on = not getattr(self, 'shuffle_on', False) if checked is None else bool(checked)
        self.statusBar().showMessage(
            'Слайдшоу: случайно' if self.shuffle_on else 'Слайдшоу: по порядку', 3000)

    def _slide_next(self):
        if self.items:
            if getattr(self, 'shuffle_on', False) and len(self.items) > 1:
                import random
                n = self.idx
                while n == self.idx:
                    n = random.randrange(len(self.items))
                self.idx = n
            else:
                self.idx = (self.idx + 1) % len(self.items)
            self.show_current()

    def _interval_changed(self, v):
        self.slide_timer.setInterval(v * 1000)
        self.settings.setValue("interval", v)

    def toggle_slideshow(self, checked):
        self.slide_action.setChecked(bool(checked))
        self.slide_chk.setChecked(bool(checked))
        self.slide_timer.start() if checked else self.slide_timer.stop()

    def _slide_action(self, checked):
        self.toggle_slideshow(checked)

    def toggle_fullscreen(self, *a):
        if self.isFullScreen():
            self.showNormal()
            for w in self.findChildren(QToolBar):
                w.setVisible(True)
            self.statusBar().setVisible(True)
            self.panel.setVisible(self.panel_action.isChecked())
        else:
            self.showFullScreen()
            for w in self.findChildren(QToolBar):
                w.setVisible(False)
            self.statusBar().setVisible(False)
            self.panel.setVisible(False)

    def _arrows_toggled(self, *a):
        on = self.arrows_chk.isChecked()
        self.settings.setValue("arrows", "1" if on else "0")
        self.settings.setValue("autohide", "1" if self.autohide.isChecked() else "0")
        vis = on and bool(self.items) and not (self.autohide.isChecked() and self.hide_timer.isActive())
        self.view.btn_prev.setVisible(vis)
        self.view.btn_next.setVisible(vis)
        if on and self.autohide.isChecked():
            self.hide_timer.start()

    def _arrows_idle(self):
        if self.autohide.isChecked():
            self.view.btn_prev.hide()
            self.view.btn_next.hide()

    def _arrows_wake(self):
        if self.arrows_chk.isChecked() and self.items:
            self.view.btn_prev.show()
            self.view.btn_next.show()
            self.view.btn_prev.raise_()
            self.view.btn_next.raise_()
            if self.autohide.isChecked():
                self.hide_timer.start()

    def toggle_search(self, *a):
        bar = self.view.searchbar
        if bar.isVisible():
            bar.hide()
        else:
            bar.show()
            self.view.search.setFocus()
            self.view.search.selectAll()
            self.search_changed(self.view.search.text())

    def search_changed(self, text):
        q = text.strip().lower()
        self.matches = [i for i, it in enumerate(self.items) if q and q in it["name"].lower()]
        self.match_pos = -1
        if not self.matches:
            self.view.count.setText("0 / 0")
            return
        nxt = next((k for k, i in enumerate(self.matches) if i >= self.idx), 0)
        self.match_pos = nxt
        self.view.count.setText(f"{nxt + 1} / {len(self.matches)}")

    def search_step(self, direction):
        if not self.matches:
            return
        self.match_pos = (self.match_pos + direction) % len(self.matches)
        self.view.count.setText(f"{self.match_pos + 1} / {len(self.matches)}")
        self.goto_index(self.matches[self.match_pos])
