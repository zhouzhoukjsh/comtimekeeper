# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import QPoint, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .engine import REASON_FOCUS
from .store import fmt_clock


class FloatWindow(QWidget):
    back_to_lock = pyqtSignal()
    resume_focus = pyqtSignal()
    run_now = pyqtSignal()
    snooze = pyqtSignal()

    SMALL_W, SMALL_H = 178, 50
    LARGE_W, LARGE_H = 296, 140
    def __init__(self, engine):
        super().__init__(None)
        self.engine = engine
        self.large = False
        self._drag_offset: QPoint | None = None
        self._press_global: QPoint | None = None
        self._moved = False

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(Qt.PointingHandCursor)

        self.title_lb = self._label(13, True)
        self.line1 = self._label(15, True)
        self.line2 = self._label(11, False, theme.MUTED)

        self.rows_box = QVBoxLayout()
        self.rows_box.setContentsMargins(0, 2, 0, 0)
        self.rows_box.setSpacing(2)
        self.rows: list[QWidget] = []
        self.setStyleSheet(theme.font_qss())
        self._row_count = 0

        self.btn_row = QWidget()
        self.btn_row.setAttribute(Qt.WA_TranslucentBackground, True)
        row = QHBoxLayout(self.btn_row)
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(6)
        self.btn_resume = self._button("继续专注", primary=True)
        self.btn_back = self._button("回到锁机页面", primary=False)
        self.btn_resume.clicked.connect(self.resume_focus.emit)
        self.btn_back.clicked.connect(self.back_to_lock.emit)
        self.btn_now = self._button("现在执行", primary=True)
        self.btn_delay = self._button("延时执行", primary=False)
        self.btn_now.clicked.connect(self.run_now.emit)
        self.btn_delay.clicked.connect(self.snooze.emit)
        row.addWidget(self.btn_resume)
        row.addWidget(self.btn_back)
        row.addWidget(self.btn_now)
        row.addWidget(self.btn_delay)
        row.addStretch(1)
        self.btn_now.hide()
        self.btn_delay.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(15, 11, 15, 11)
        lay.setSpacing(3)
        lay.addWidget(self.title_lb)
        lay.addWidget(self.line1)
        lay.addWidget(self.line2)
        lay.addLayout(self.rows_box)
        lay.addWidget(self.btn_row)
        lay.addStretch(1)

        self.set_large(False)
        self._restore_pos()

    @staticmethod
    def _label(size: int, bold: bool, color: str = "#E8F1EC") -> QLabel:
        lb = QLabel()
        lb.setAttribute(Qt.WA_TranslucentBackground, True)
        lb.setStyleSheet(
            f"background:transparent;color:{color};font-size:{size}px;"
            f"font-weight:{700 if bold else 400};"
        )
        return lb

    def _button(self, text: str, primary: bool) -> QPushButton:
        b = QPushButton(text)
        b.setCursor(Qt.PointingHandCursor)
        b.setAttribute(Qt.WA_TranslucentBackground, True)
        if primary:
            b.setStyleSheet(
                "QPushButton{background:#1FB36B;color:#FFFFFF;border:none;border-radius:8px;"
                "padding:5px 10px;font-size:12px;font-weight:600;}"
                "QPushButton:hover{background:#25C878;}"
            )
        else:
            b.setStyleSheet(
                "QPushButton{background:rgba(255,255,255,0.12);color:#D5E4DA;"
                "border:1px solid rgba(255,255,255,0.18);border-radius:8px;"
                "padding:5px 10px;font-size:12px;}"
                "QPushButton:hover{background:rgba(255,255,255,0.20);}"
            )
        return b

    def set_large(self, large: bool, extra_rows: int = 0):
        self.large = large
        for w in (self.title_lb, self.line2, self.btn_row):
            w.setVisible(large)
        for i, r in enumerate(self.rows):
            r.setVisible(large and i < self._row_count)
        h = self.LARGE_H + (18 * max(0, extra_rows - 1) if large else 0)
        self.setFixedSize(self.LARGE_W if large else self.SMALL_W,
                          h if large else self.SMALL_H)
        self.line1.setStyleSheet(
            "background:transparent;color:#E8F1EC;font-size:15px;font-weight:700;"
        )
        self.update()

    MAX_ROWS = 4

    def _visible_rows(self) -> int:
        if not self.large:
            return 0
        return max(0, len([r for r in self.rows if not r.isHidden()]) - 1)

    def _fill_rows(self, items: list[dict]):
        shown = items[: self.MAX_ROWS]
        extra = len(items) - len(shown)
        self._row_count = len(shown) + (1 if extra else 0)
        while len(self.rows) < len(shown) + (1 if extra else 0):
            lb = self._label(12, False, "#CFE3D8")
            lb.setAttribute(Qt.WA_TranslucentBackground, True)
            self.rows_box.addWidget(lb)
            self.rows.append(lb)
        for i, lb in enumerate(self.rows):
            if i < len(shown):
                it = shown[i]
                lb.setText(f"{it['kind']} {fmt_clock(it['left'])}　{it['name']}")
                lb.setVisible(i < self._row_count)
            elif extra and i == len(shown):
                lb.setText(f"　还有 {extra} 个时间控制在生效")
                lb.setVisible(i < self._row_count)
            else:
                lb.hide()

    def _clear_rows(self):
        self._row_count = 0
        for lb in self.rows:
            lb.hide()

    def update_state(self):
        e = self.engine
        extra_rows = 0
        soon = None if (e.mode == "rest" or e.locked) else e.sleep_soon()
        prompt = None if (e.mode != "idle" or e.locked) else e.pomo_prompt
        self.btn_now.setVisible(False)
        self.btn_delay.setVisible(False)
        if e.mode == "rest":
            rem = max(0, e.rest_remaining())
            self.title_lb.setText("休息中，不锁屏")
            self.line1.setText(f"休息 {fmt_clock(rem)}")
            if e.has_rest_pool():
                self.line2.setText(f"休息额度还剩 {e.rest_pool_minutes()} 分钟")
            else:
                self.line2.setText("到点自动进入下一个工作段")
            self.btn_resume.setVisible(not e.rest_manual)
            self.btn_back.setVisible(False)
            self._clear_rows()
        elif e.locked:
            info = e.lock or {}
            name = info.get("name") or "锁机中"
            self.title_lb.setText(name[:22])
            if info.get("reason") == REASON_FOCUS:
                rem = e.focus_remaining()
                self.line1.setText(f"专注 {fmt_clock(rem)}")
            else:
                rem = e.lock_remaining()
                if rem:
                    self.line1.setText(f"锁机 {fmt_clock(rem)}")
                else:
                    self.line1.setText("锁机中")
            grace = e.web_grace_left()
            if grace > 0:
                self.line2.setText(f"名单外网页，{grace} 秒后回到锁机")
            elif e.bypass:
                self.line2.setText("当前是白名单程序，剩余时间照跑")
            else:
                self.line2.setText("切到白名单程序可以继续用电脑")
            self.btn_resume.setVisible(False)
            self.btn_back.setVisible(True)
            self._clear_rows()
        elif prompt:
            self.title_lb.setText(f"定时番茄，{prompt['name'][:14]}")
            self.line1.setText("现在开始吗？")
            self.line2.setText("超过时段没处理就自动取消")
            self.btn_resume.setVisible(False)
            self.btn_back.setVisible(False)
            self.btn_now.setVisible(True)
            self.btn_delay.setVisible(True)
            self._clear_rows()
        elif soon:
            self.title_lb.setText(f"即将锁机，{soon['name'][:14]}")
            self.line1.setText(f"{fmt_clock(soon['left'])} 后锁机")
            self.line2.setText("保存一下手上的东西，到点会全屏锁机")
            self.btn_resume.setVisible(False)
            self.btn_back.setVisible(False)
            self._clear_rows()
        else:
            items = e.supervise_statuses()
            if items:
                first = items[0]
                self.title_lb.setText(
                    first["kind"] if len(items) == 1 else f"时间控制中，{len(items)} 个任务"
                )
                self.line1.setText(f"{first['name'][:16]} {fmt_clock(first['left'])}")
                paused = first.get("paused") or ""
                if paused:
                    self.line2.setText(f"计时已暂停，{paused}")
                else:
                    self.line2.setText(first["desc"] if len(items) == 1 else "按剩余时间从少到多")
                if len(items) > 1:
                    self._fill_rows(items)
                    extra_rows = min(len(items), self.MAX_ROWS)
                else:
                    self._clear_rows()
            else:
                self._clear_rows()
            self.btn_resume.setVisible(False)
            self.btn_back.setVisible(False)
        self.set_large(self.large, extra_rows)
        if self.isVisible():
            self.raise_()

    def _restore_pos(self):
        pos = self.engine.store.settings.get("float_pos") or []
        if isinstance(pos, list) and len(pos) == 2:
            self.move(int(pos[0]), int(pos[1]))
        else:
            scr = QApplication.primaryScreen().availableGeometry()
            self.move(scr.right() - self.SMALL_W - 28, scr.bottom() - self.SMALL_H - 96)

    def _save_pos(self):
        self.engine.store.settings["float_pos"] = [self.x(), self.y()]
        self.engine.store.save()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_global = e.globalPos()
            self._drag_offset = e.globalPos() - self.frameGeometry().topLeft()
            self._moved = False
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_offset is not None and self._press_global is not None:
            if (e.globalPos() - self._press_global).manhattanLength() > 4:
                self._moved = True
            if self._moved:
                self.move(e.globalPos() - self._drag_offset)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_offset is not None:
            if self._moved:
                self._save_pos()
            elif e.button() == Qt.LeftButton:
                self.set_large(not self.large, self._visible_rows() + 1)
                self.update_state()
        self._drag_offset = None
        self._press_global = None
        super().mouseReleaseEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        radius = 14 if not self.large else 18
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.setBrush(QColor(16, 40, 30, 236))
        p.drawRoundedRect(r, radius, radius)
