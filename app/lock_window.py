# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import time

from PyQt5.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QPushButton, QWidget

from . import theme
from .engine import POMO_TOTAL_MANUAL, REASON_FOCUS, REASON_SLEEP
from .platform_utils import (
    hide_desktop,
    is_iconic_window,
    minimize_window,
    restore_window,
)
from .store import fmt_clock
from .widgets import InfoDot, label

REASON_TEXT = {
    "focus": "专注中，把注意力收回来",
    "sleep": "长专注，到点该休息了",
    "supervise": "玩机时间控制，休息一下",
    "app": "应用时间控制，这个应用用得够久了",
    "web": "网页时间控制，这个网站看得够久了",
}


class LockWindow(QWidget):
    skip_requested = pyqtSignal()
    panic_exit = pyqtSignal()
    whitelist_requested = pyqtSignal()
    rest_requested = pyqtSignal()
    countup_done = pyqtSignal()
    power_requested = pyqtSignal()

    def __init__(self, engine):
        super().__init__(None)
        self.engine = engine
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.ArrowCursor)

        self.info: dict = {}
        self._last_raise = 0.0
        self._paused = False
        self._hidden = False
        self._hidden_at = 0.0
        self._last_min_sent = 0.0
        self._ever_iconic = False
        self._allow_skip = True

        self.setMouseTracking(True)
        self.title = label("", size=26, color="#DCF5E7")
        self.title.setParent(self)
        self.title.setAlignment(Qt.AlignCenter)

        self.reason = label("", size=14, color="#8FCFAB")
        self.reason.setParent(self)
        self.reason.setAlignment(Qt.AlignCenter)

        self.motto = label("", size=14, color="#B9C6D6")
        self.motto.setParent(self)
        self.motto.setAlignment(Qt.AlignCenter)
        self.motto.setWordWrap(True)

        self.skip_btn = QPushButton("")
        self.skip_btn.setParent(self)
        self.skip_btn.setCursor(Qt.PointingHandCursor)
        self.skip_btn.setFocusPolicy(Qt.NoFocus)
        self.skip_btn.setStyleSheet(
            "QPushButton{background:rgba(255,255,255,0.10);color:#E8F3ED;border:1px solid rgba(255,255,255,0.22);"
            "border-radius:12px;padding:10px 22px;font-size:13px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.18);}"
        )
        self.skip_btn.clicked.connect(self.skip_requested.emit)

        self.hint = InfoDot("", size=18)
        self.hint.setParent(self)

        self.end_btn = QPushButton("结束正计时并记录")
        self.end_btn.setParent(self)
        self.end_btn.setCursor(Qt.PointingHandCursor)
        self.end_btn.setFocusPolicy(Qt.NoFocus)
        self.end_btn.setStyleSheet(
            "QPushButton{background:transparent;color:#9FC4B0;border:1px solid rgba(255,255,255,0.22);"
            "border-radius:9px;font-size:13px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.10);color:#DCF5E7;}"
        )
        self.end_btn.clicked.connect(self.countup_done.emit)
        self.end_btn.hide()

        self.rest_btn = QPushButton("休息")
        self.rest_btn.setParent(self)
        self.rest_btn.setCursor(Qt.PointingHandCursor)
        self.rest_btn.setFocusPolicy(Qt.NoFocus)
        self.rest_btn.setStyleSheet(
            "QPushButton{background:rgba(46,190,120,0.22);color:#D8F5E6;border:1px solid rgba(46,190,120,0.55);"
            "border-radius:9px;font-size:13px;font-weight:600;}"
            "QPushButton:hover{background:rgba(46,190,120,0.34);}"
            "QPushButton:disabled{background:rgba(255,255,255,0.06);color:#6E8296;"
            "border-color:rgba(255,255,255,0.10);}"
        )
        self.rest_btn.clicked.connect(self.rest_requested.emit)
        self.rest_btn.hide()

        self.wl_btn = QPushButton("白名单")
        self.wl_btn.setParent(self)
        self.wl_btn.setCursor(Qt.PointingHandCursor)
        self.wl_btn.setFocusPolicy(Qt.NoFocus)
        self.wl_btn.setStyleSheet(
            "QPushButton{background:rgba(255,255,255,0.10);color:#BFD9CB;border:1px solid rgba(255,255,255,0.18);"
            "border-radius:9px;font-size:12px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.18);color:#E8F3ED;}"
        )
        self.wl_btn.clicked.connect(self.whitelist_requested.emit)

        self.panic_btn = QPushButton("应急退出")
        self.panic_btn.setParent(self)
        self.panic_btn.setCursor(Qt.PointingHandCursor)
        self.panic_btn.setFocusPolicy(Qt.NoFocus)
        self.panic_btn.setStyleSheet(
            "QPushButton{background:transparent;color:#5E7285;border:none;font-size:11px;}"
            "QPushButton:hover{color:#9FC4B0;}"
        )
        self.panic_btn.clicked.connect(self.panic_exit.emit)

        self.power_btn = QPushButton("关机")
        self.power_btn.setParent(self)
        self.power_btn.setCursor(Qt.PointingHandCursor)
        self.power_btn.setFocusPolicy(Qt.NoFocus)
        self.power_btn.setStyleSheet(
            "QPushButton{background:rgba(192,57,43,0.18);color:#F0C4BE;border:1px solid rgba(192,57,43,0.55);"
            "border-radius:9px;font-size:12px;}"
            "QPushButton:hover{background:rgba(192,57,43,0.34);color:#FFE3E1;}"
        )
        self.power_btn.clicked.connect(self.power_requested.emit)
        self.power_btn.hide()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_timer)
        self._timer.setInterval(300)
        self.setStyleSheet(theme.font_qss())

    def show_lock(self, info: dict, motto: str, allow_skip: bool, skip_cost: int):
        self.info = dict(info)
        self.title.setText(info.get("name") or "锁机中")
        self.reason.setText(REASON_TEXT.get(info.get("reason", ""), "锁机中"))
        self.motto.setText(f"“{motto}”" if motto else "")
        self._allow_skip = bool(allow_skip)
        self.skip_btn.setText(f"使用 {skip_cost} 积分跳过")
        self.hint.setToolTip(
            "Alt+Tab 切到白名单程序可以继续用；右下角「白名单」里也能切回桌面。"
        )

        countup = self._countup()
        self.skip_btn.setVisible(self._allow_skip and not countup)
        self.power_btn.setVisible(info.get("reason") == REASON_SLEEP)

        geo = self._virtual_geometry()
        h, w = geo.height(), geo.width()
        self.setGeometry(geo)
        self.title.setGeometry(0, int(h * 0.16), w, 38)
        self.reason.setGeometry(0, int(h * 0.16) + 38, w, 24)
        self.motto.setGeometry(int(w * 0.2), int(h * 0.70), int(w * 0.6), 60)
        self.skip_btn.adjustSize()
        bw, bh = max(180, self.skip_btn.width()), 42
        by = int(h * 0.80)
        self.skip_btn.setGeometry((w - bw) // 2, by, bw, bh)
        self.end_btn.setGeometry((w - bw) // 2, by if countup else by + 56, bw, 38)
        self.hint.setGeometry(w - 372, h - 47, 20, 20)
        self.wl_btn.setGeometry(w - 202, h - 46, 96, 30)
        self.power_btn.setGeometry(w - 306, h - 46, 96, 30)
        self.rest_btn.setGeometry(w - 330, h - 46, 120, 30)
        self.panic_btn.setGeometry(w - 96, h - 42, 76, 22)

        self._sync_rest_btn()
        self._sync_end_btn()

        self._paused = False
        self._hidden = False
        self._ever_iconic = False
        self.show()
        self.raise_()
        self._timer.start()
        self.update()

    def _countup(self) -> bool:
        try:
            return bool(self.engine.is_countup()) and self.engine.mode == "focus"
        except Exception:
            return False

    def _sync_rest_btn(self):
        try:
            has = self.engine.has_rest_pool() and (self.engine.mode == "focus")
        except Exception:
            has = False
        if not has:
            self.rest_btn.hide()
            return
        left = self.engine.rest_pool_minutes()
        self.rest_btn.setText(f"休息 {left} 分钟" if left > 0 else "休息，额度不足")
        self.rest_btn.setEnabled(left > 0)
        self.rest_btn.show()

    def hide_lock(self):
        self._timer.stop()
        self._hidden = False
        self._paused = False
        self.hide()

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False
        if not self._timer.isActive():
            self._timer.start()

    def _iconic(self) -> bool:
        try:
            if is_iconic_window(int(self.winId())):
                return True
        except Exception:
            pass
        try:
            return bool(self.isMinimized())
        except Exception:
            return self._hidden

    def hide_cover(self, force: bool = False):
        now = time.time()
        if not self._hidden:
            self._hidden = True
            self._hidden_at = now
            self._paused = False
        elif not force and now - self._last_min_sent < 0.7:
            return
        self._last_min_sent = now
        minimize_window(int(self.winId()))

    def show_cover(self):
        was_hidden = self._hidden
        self._hidden = False
        if was_hidden or self._iconic():
            hide_desktop()
            restore_window(int(self.winId()))
            self._last_raise = 0.0
        self.raise_()
        if self.engine.should_grab_focus() and not self.isActiveWindow():
            self.activateWindow()

    def _virtual_geometry(self):
        rect = None
        for screen in QApplication.screens():
            g = screen.geometry()
            rect = g if rect is None else rect.united(g)
        return rect or QApplication.primaryScreen().geometry()

    def _on_timer(self):
        if not self.isVisible():
            return
        e = self.engine
        if self._paused:
            return

        if e.locked:
            want_hidden = not e.lock_covering
            iconic = self._iconic()
            if iconic:
                self._ever_iconic = True
            if want_hidden:
                if not iconic:
                    if self._hidden and self._ever_iconic and time.time() - self._hidden_at > 2.0:
                        e.request_cover()
                        self._hidden = False
                        self.show_cover()
                    else:
                        self.hide_cover()
            elif iconic or self._hidden:
                self.show_cover()
        elif self._hidden:
            self._hidden = False

        if self._hidden or self._iconic():
            return

        now = time.time()
        if now - self._last_raise > 1.0:
            self._last_raise = now
            self.raise_()
            self.setGeometry(self._virtual_geometry())
            self._sync_rest_btn()
            self._sync_end_btn()
        self.update()

    def _sync_end_btn(self):
        countup = self._countup()
        if self.end_btn.isVisible() != countup:
            self.end_btn.setVisible(countup)
        want_skip = self._allow_skip and not countup
        if self.skip_btn.isVisible() != want_skip:
            self.skip_btn.setVisible(want_skip)

    def keyPressEvent(self, e):
        if (
            e.key() == Qt.Key_Q
            and e.modifiers() & Qt.ControlModifier
            and e.modifiers() & Qt.AltModifier
            and e.modifiers() & Qt.ShiftModifier
        ):
            self.panic_exit.emit()
            return
        e.ignore()

    def closeEvent(self, e):
        e.ignore()

    def mouseMoveEvent(self, e):
        e.ignore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, QColor("#07130E"))
        grad.setColorAt(0.5, QColor("#0B1F17"))
        grad.setColorAt(1.0, QColor("#050B09"))
        p.fillRect(self.rect(), grad)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(22, 160, 90, 20))
        r = min(w, h) * 0.42
        p.drawEllipse(QRectF(w / 2 - r, h / 2 - r - h * 0.03, r * 2, r * 2))

        try:
            _, main_text, caption, ratio = self._state()
        except Exception:
            main_text, caption, ratio = "--:--", "", 0.0
        d = min(w, h) * 0.34
        rect = QRectF(w / 2 - d / 2, h / 2 - d / 2 - h * 0.03, d, d)

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 10, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(rect)

        if ratio > 0:
            p.setPen(QPen(QColor(theme.GREEN), 10, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, int(-360 * 16 * min(1.0, ratio)))

        p.setPen(QColor("#EAF7F0"))
        f = theme.ui_font()
        f.setPixelSize(int(d * 0.22))
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, main_text)

        p.setPen(QColor("#7FA893"))
        f2 = theme.ui_font()
        f2.setPixelSize(12)
        p.setFont(f2)
        p.drawText(QRectF(rect.x(), rect.bottom() - d * 0.20, rect.width(), 22), Qt.AlignCenter, caption)

    def _state(self):
        e = self.engine
        if self.info.get("reason") == REASON_FOCUS:
            plan = e.plan or {}
            if plan.get("kind") == "countup":
                elapsed = e.focus_remaining()
                return elapsed, fmt_clock(elapsed), "已经专注", 0.0
            rem = e.focus_remaining()
            total = max(1.0, float(e.focus_total_len() or 1))
            label = "整场剩余" if (plan.get("kind") == POMO_TOTAL_MANUAL and plan.get("span")) else "专注剩余"
            return rem, fmt_clock(rem), label, max(0.0, min(1.0, 1 - rem / total))
        rem = e.lock_remaining()
        if not self.info.get("until"):
            return rem, "进行中", "按应急键可退出", 0.0
        total = max(1.0, (self.info.get("until") or 0) - (self.info.get("start") or 1))
        return rem, fmt_clock(rem) if rem else "已结束", "剩余锁机时间", rem / total
