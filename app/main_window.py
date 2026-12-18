# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import time

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QMenu,
    QSystemTrayIcon,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .theme import make_app_icon
from .engine import Engine
from .float_window import FloatWindow
from .dialogs import (
    AboutDialog,
    AppPickerDialog,
    CloseDialog,
    PairDialog,
    PowerDialog,
    RestDialog,
    SnoozeDialog,
)
from .lock_window import LockWindow
from .pages.me import MePage
from .pages.pomodoro import PomodoroPage
from .pages.sleep import SleepPage
from .pages.stats import StatsPage
from .pages.supervise import SupervisePage
from .platform_utils import activate_window, open_url, poweroff, show_desktop
from .store import Store
from .sync import SyncManager
from .widgets import NavItem, label


def _short_status(text: str) -> str:
    text = (text or "自由使用").strip()
    for sep in ("，", "：", ":", " "):
        if sep in text:
            head = text.split(sep, 1)[0].strip()
            if head:
                text = head
                break
    return text[:6]


class MainWindow(QWidget):
    def __init__(self, store: Store, start_hidden: bool = False):
        super().__init__()
        self.store = store
        self.engine = Engine(store)
        self._toast_until = 0.0
        self._quitting = False
        self._in_tray = start_hidden
        self.setWindowTitle("自律使用电脑")
        scr = QApplication.primaryScreen().availableGeometry()
        self.setMinimumSize(min(1000, scr.width() - 60), min(660, scr.height() - 80))
        self.resize(min(1180, scr.width() - 80), min(780, scr.height() - 100))
        self.setStyleSheet(theme.app_qss())

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        right = QWidget()
        right.setObjectName("Root")
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(0)

        self.toast = QLabel("")
        self.toast.setAlignment(Qt.AlignCenter)
        self.toast.setWordWrap(True)
        self.toast.setStyleSheet(
            f"background:{theme.GREEN_L};color:{theme.GREEN_D};"
            f"padding:7px 14px;font-size:12px;font-weight:600;"
            f"border-bottom:1px solid {theme.LINE};"
        )
        self.toast.hide()
        rlay.addWidget(self.toast)

        self.stack = QStackedWidget()
        rlay.addWidget(self.stack, 1)
        root.addWidget(right, 1)

        self.page_pomodoro = PomodoroPage(self.engine)
        self.page_supervise = SupervisePage(self.engine)
        self.page_sleep = SleepPage(self.engine)
        self.page_stats = StatsPage(self.engine)
        self.page_me = MePage(self.engine)
        for p in (
            self.page_pomodoro,
            self.page_supervise,
            self.page_sleep,
            self.page_stats,
            self.page_me,
        ):
            self.stack.addWidget(p)

        self.sync = SyncManager(store)
        self.page_me.set_sync(self.sync)
        self.sync.pair_requested.connect(self._on_pair_request)

        self.lock_window = LockWindow(self.engine)
        self.lock_window.skip_requested.connect(self._on_skip)
        self.lock_window.panic_exit.connect(self._on_panic)
        self.lock_window.whitelist_requested.connect(self._on_whitelist_pick)
        self.lock_window.rest_requested.connect(self._on_rest_request)
        self.lock_window.countup_done.connect(self._on_countup_done)
        self.lock_window.power_requested.connect(self._on_power_off)

        self.engine.lock_changed.connect(self._sync_lock_window)
        self.engine.aliases_fetched.connect(self.engine.learn_site_alias)
        self.engine.fill_missing_aliases()
        self.engine.notice.connect(self._toast)
        self.engine.focus_done.connect(lambda m: self._toast(f"{m} 分钟专注完成，休息一下"))

        self._setup_tray()
        self.float_window = FloatWindow(self.engine)
        self.float_window.back_to_lock.connect(self._on_float_back_to_lock)
        self.float_window.resume_focus.connect(self._on_float_resume)
        self.float_window.run_now.connect(self._on_run_now)
        self.float_window.snooze.connect(self._on_snooze)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._tick()

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(make_app_icon(64), self)
        self.tray.setToolTip("自律使用电脑")

        menu = QMenu()
        act_open = QAction("打开主界面", self)
        act_open.triggered.connect(self._tray_show)
        menu.addAction(act_open)
        menu.addSeparator()
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._tray_show()

    def _tray_show(self):
        if self.engine.lock_covering:
            self.tray.showMessage("锁机中", "锁机结束前打不开主界面", QSystemTrayIcon.Information, 2500)
            return
        self._in_tray = False
        self.show()
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self._quitting = True
        self.timer.stop()
        try:
            self.sync.stop()
        except Exception:
            pass
        self.engine.flush()
        self.lock_window.hide()
        if hasattr(self, "float_window"):
            self.float_window.hide()
        if hasattr(self, "tray"):
            self.tray.hide()
        self.hide()
        QApplication.quit()

    def minimize_to_tray(self):
        self._in_tray = True
        self.hide()

    def _build_sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setFixedWidth(92)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(10, 16, 10, 14)
        lay.setSpacing(4)

        logo = QLabel()
        logo.setFixedSize(40, 40)
        logo.setPixmap(make_app_icon(80).pixmap(40, 40))
        logo.setScaledContents(True)
        lay.addWidget(logo, 0, Qt.AlignHCenter)
        lay.addSpacing(12)

        items = [
            ("timer", "番茄"),
            ("shield", "时间控制"),
            ("moon", "长专注"),
            ("chart", "统计"),
            ("user", "我的"),
        ]
        self.nav_items: list[NavItem] = []
        for idx, (icon, text) in enumerate(items):
            item = NavItem(icon, text)
            item.clicked.connect(lambda i=idx: self.switch(i))
            lay.addWidget(item, 0, Qt.AlignHCenter)
            self.nav_items.append(item)
        lay.addStretch(1)

        self.side_status = QLabel("")
        self.side_status.setAlignment(Qt.AlignCenter)
        self.side_status.setWordWrap(False)
        self.side_status.setStyleSheet(
            f"color:{theme.GREEN_D};font-size:9px;font-weight:700;"
            f"background:{theme.GREEN_L};border-radius:7px;padding:5px 2px;"
        )
        lay.addWidget(self.side_status)
        lay.addSpacing(6)

        self.side_clock = QLabel("")
        self.side_clock.setAlignment(Qt.AlignCenter)
        self.side_clock.setStyleSheet(f"color:{theme.INK};font-size:17px;font-weight:700;")
        lay.addWidget(self.side_clock)
        lay.addSpacing(4)

        ver = QPushButton("v1.1")
        ver.setObjectName("LinkBtn")
        ver.setCursor(Qt.PointingHandCursor)
        ver.setStyleSheet(f"color:#A7B1C2;font-size:10px;")
        ver.setToolTip("关于")
        ver.clicked.connect(self._show_about)
        lay.addWidget(ver, 0, Qt.AlignHCenter)
        self.nav_items[0].set_checked(True)
        return side

    def switch(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, item in enumerate(self.nav_items):
            item.set_checked(i == idx)
        page = self.stack.currentWidget()
        if hasattr(page, "update_ui"):
            page.update_ui()

    def _on_pair_request(self, req: dict):
        dlg = PairDialog(self, req)
        dlg.exec_()
        self.sync.answer_pair(dlg.allowed)

    def _show_about(self):
        AboutDialog(self).exec_()

    def _tick(self):
        try:
            self.engine.tick()
        except Exception as exc:
            self._note_tick_error(exc)
        try:
            if self.toast.isVisible() and time.time() >= self._toast_until:
                self.toast.hide()
            self.side_clock.setText(time.strftime("%H:%M"))
            self.side_status.setText(_short_status(self.engine.active_task_text()))
            self.side_status.setToolTip(self.engine.active_task_text())
            if hasattr(self, "tray"):
                self.tray.setToolTip(f"自律使用电脑\n{self.engine.active_task_text()}")
            self._ensure_lock_visibility()
            self._sync_float_window()
            page = self.stack.currentWidget()
            if hasattr(page, "update_ui") and not self.engine.lock_covering:
                page.update_ui()
        except Exception as exc:
            self._note_tick_error(exc)

    def _note_tick_error(self, exc: Exception):
        count = getattr(self, "_tick_err_count", 0) + 1
        self._tick_err_count = count
        if count > 1:
            return
        try:
            import traceback

            from .store import data_dir

            with open(data_dir() / "error.log", "a", encoding="utf-8") as f:
                f.write(
                    f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {exc!r}\n{traceback.format_exc()}\n"
                )
        except Exception:
            pass
        try:
            self._toast("出了点问题，详情记在数据目录的 error.log")
        except Exception:
            pass

    def _ensure_lock_visibility(self):
        locked = self.engine.locked
        cover = locked and self.engine.lock_covering
        busy = self.lock_window._paused
        if cover:
            if not self.lock_window.isVisible():
                self._sync_lock_window()
            if not busy:
                self.lock_window.show_cover()
            if self.isVisible():
                self.hide()
        else:
            if self.lock_window.isVisible() and not busy:
                self.lock_window.hide_cover()
            if not locked:
                if not self.isVisible() and not self._in_tray:
                    self.show()
                    self.raise_()
            elif self.isVisible():
                self.hide()

    def _sync_float_window(self):
        e = self.engine
        st = None if (e.locked or e.mode != "idle") else e.supervise_statuses()
        soon = None if (e.locked or e.mode != "idle") else e.sleep_soon()
        prompt = None if (e.locked or e.mode != "idle") else e.pomo_prompt
        if st and not e.locked and e.on_whitelist_now():
            st = None
        show = (e.mode == "rest" or (e.locked and not e.lock_covering)
                or bool(st) or bool(soon) or bool(prompt))
        if show:
            self.float_window.update_state()
            if not self.float_window.isVisible():
                self.float_window.show()
                self.float_window.raise_()
        elif self.float_window.isVisible():
            self.float_window.hide()

    def _on_float_back_to_lock(self):
        if not self.engine.locked:
            return
        self.engine.request_cover()
        if self.lock_window.isVisible():
            self.lock_window.show_cover()
        else:
            self._sync_lock_window()
        self._ensure_lock_visibility()
        self._toast("已回到锁机页面")

    def _on_float_resume(self):
        ok, msg = self.engine.resume_from_rest()
        self._toast(msg if ok else "现在不在休息中")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _on_run_now(self):
        if self.engine.run_pending_pomodoro():
            self._toast("定时番茄已开始")
        else:
            self._toast("已经开始不了了，先结束手上的任务")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _on_snooze(self):
        prompt = self.engine.pomo_prompt
        if not prompt:
            self._sync_float_window()
            return
        dlg = SnoozeDialog(self if self.isVisible() else None, prompt.get("name", ""))
        if dlg.exec_() and dlg.minutes:
            self.engine.snooze_pending_pomodoro(dlg.minutes)
            self._toast(f"{dlg.minutes} 分钟后我再提醒你")
        self._sync_float_window()

    def _sync_lock_window(self):
        if self.engine.locked:
            s = self.store.settings
            self.lock_window.show_lock(
                self.engine.lock,
                s.get("motto", ""),
                allow_skip=bool(self.engine.lock.get("allow_skip", True)),
                skip_cost=int(s.get("skip_cost", 10)),
            )
        else:
            self.lock_window.hide_lock()

    def _on_skip(self):
        ok, msg = self.engine.try_skip_lock()
        self._toast(msg)
        if not ok:
            self.lock_window.hint.setToolTip("积分不足，先专心做完这一轮吧")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _open_site(self, url: str):
        if self.engine.locked:
            self.engine.hold_bypass(8.0)
        ok = open_url(url)
        self._toast(f"正在打开 {url}" if ok else "没能打开浏览器")

    def _on_countup_done(self):
        minutes = self.engine.stop_focus(True)
        self._toast(f"正计时结束，记录 {minutes} 分钟")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _dialog_over_lock(self, dlg):
        if not self.engine.locked:
            return dlg
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        parent = dlg.parentWidget()
        if parent is not None:
            geo = parent.window().geometry()
            dlg.adjustSize()
            dlg.move(
                geo.center().x() - dlg.width() // 2,
                geo.center().y() - dlg.height() // 2,
            )
        return dlg

    def _on_rest_request(self):
        pool = self.engine.rest_pool_minutes()
        if pool <= 0:
            self._toast("休息额度还不够，再专注一会儿就能攒到")
            return
        self.lock_window.pause()
        try:
            dlg = self._dialog_over_lock(RestDialog(self.lock_window, pool=pool))
            ok = dlg.exec_()
            minutes = dlg.minutes
        finally:
            self.lock_window.resume()
        if ok and minutes:
            done, msg = self.engine.take_rest(minutes)
            self._toast(msg if done else "没能开始休息")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _on_whitelist_pick(self):
        self.lock_window.pause()
        try:
            dlg = AppPickerDialog(
                self.lock_window,
                multi=False,
                source="whitelist",
                existing=self.engine.whitelist(),
                sites=self.engine.web_whitelist(),
                title="切换到白名单程序",
            )
            self._dialog_over_lock(dlg)
            if dlg.exec_():
                if dlg.result_site:
                    self._open_site(dlg.result_site)
                else:
                    label = dlg.result_label or dlg.result_app or "桌面"
                    if dlg.result_handle:
                        if self.engine.locked:
                            self.engine.hold_bypass(5.0)
                        activate_window(dlg.result_handle)
                        self._toast(f"已切到「{label}」")
                    else:
                        if self.engine.locked:
                            self.engine.hold_bypass(5.0)
                        self.lock_window.hide_cover()
                        ok = show_desktop()
                        self._toast("已回到桌面" if ok else "桌面没有响应")
        finally:
            self.lock_window.resume()
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _on_power_off(self):
        self.lock_window.pause()
        try:
            dlg = self._dialog_over_lock(PowerDialog(self.lock_window))
            dlg.exec_()
            ok = dlg.confirmed
        finally:
            self.lock_window.resume()
        if not ok:
            return
        self.engine.flush()
        if poweroff():
            self._toast("正在关机…")
        else:
            self._toast("没能关机，可能需要管理员权限")

    def _on_panic(self):
        name = self.engine.force_unlock(5)
        if name:
            self._toast(f"已应急退出「{name}」，记一次违约（-5 积分）")
        self._ensure_lock_visibility()
        self._sync_float_window()

    def _toast(self, text: str, seconds: float = 4.0):
        self.toast.setText(text)
        self.toast.show()
        self._toast_until = time.time() + seconds

    def keyPressEvent(self, e):
        if e.modifiers() & Qt.ControlModifier and Qt.Key_1 <= e.key() <= Qt.Key_5:
            self.switch(e.key() - Qt.Key_1)
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        if self._quitting:
            e.accept()
            return

        e.ignore()
        if getattr(self, "_asking_close", False):
            return
        self._asking_close = True
        try:
            dlg = CloseDialog(self)
            dlg.exec_()
            choice = dlg.choice
        finally:
            self._asking_close = False

        if choice == "tray":
            self.minimize_to_tray()
        elif choice == "quit":
            self._quit_app()
