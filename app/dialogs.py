# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import QTime, Qt
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from . import __version__, theme
from .engine import (
    POMO_CUSTOM,
    POMO_CYCLE,
    POMO_LABELS,
    POMO_TOTAL_FIXED,
    POMO_TOTAL_MANUAL,
)
from .platform_utils import normalize_domain
from .store import parse_hm, task_apps
from .widgets import InfoDot, Switch, label

WEEK_NAMES = ["一", "二", "三", "四", "五", "六", "日"]


class AboutDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(340)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        shell = QFrame()
        shell.setObjectName("Shell")
        shell.setStyleSheet(
            f"QFrame#Shell{{background:{theme.CARD};border-radius:16px;"
            f"border:1px solid {theme.LINE};}}"
        )
        outer.addWidget(shell)

        lay = QVBoxLayout(shell)
        lay.setContentsMargins(26, 20, 26, 20)
        lay.setSpacing(6)

        def line_center(text: str, size: int, color: str | None = None) -> QLabel:
            lb = label(text, size=size, bold=True, color=color)
            lb.setAlignment(Qt.AlignCenter)
            return lb

        def line(icon: QPixmap, text: str, size: int, side: int, gap: int = 10) -> QWidget:
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(gap)
            h.addStretch(1)

            pic = QLabel()
            pic.setFixedSize(side, side)
            pic.setScaledContents(True)
            pic.setPixmap(icon)
            h.addWidget(pic, 0, Qt.AlignVCenter)
            h.addWidget(label(text, size=size, bold=True), 0, Qt.AlignVCenter)

            h.addStretch(1)
            return w

        lay.addWidget(line_center("关于", 13, theme.MUTED))
        lay.addSpacing(12)

        assets = Path(__file__).resolve().parent / "assets"
        zz = QPixmap(str(assets / "zzxt.png"))
        if zz.isNull():
            zz = theme.make_app_icon(68).pixmap(34, 34)
        else:
            zz = zz.scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        lay.addWidget(line(zz, "ZhouSys", 15, 34))
        lay.addSpacing(12)
        lay.addWidget(
            line(theme.make_app_icon(96).pixmap(44, 44), "自律使用电脑", 21, 44, 12)
        )
        lay.addSpacing(6)
        lay.addWidget(line_center(f"版本 {__version__}", 12, theme.MUTED))
        lay.addSpacing(8)
        lay.addWidget(line_center("软件由 AI 生成", 12, theme.MUTED))
        lay.addSpacing(10)

        btn = QPushButton("知道了")
        btn.setObjectName("Primary")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(34)
        btn.setMinimumWidth(110)
        btn.clicked.connect(self.accept)
        foot = QHBoxLayout()
        foot.addStretch(1)
        foot.addWidget(btn)
        foot.addStretch(1)
        lay.addLayout(foot)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if getattr(self, "_drag", None) and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)


class BaseDialog(QDialog):

    def __init__(self, parent=None, title: str = "", width: int = 460):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(width)
        self._drag = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.shell = QFrame()
        self.shell.setStyleSheet(
            f"QFrame#Shell{{background:{theme.CARD};border-radius:16px;border:1px solid {theme.LINE};}}"
        )
        self.shell.setObjectName("Shell")
        outer.addWidget(self.shell)

        lay = QVBoxLayout(self.shell)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.title_lb = label(title, size=16, bold=True)
        head.addWidget(self.title_lb)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setCursor(Qt.PointingHandCursor)
        close.setFixedSize(26, 26)
        close.setFocusPolicy(Qt.NoFocus)
        close.setStyleSheet(
            f"QPushButton{{border:none;background:transparent;color:{theme.MUTED};font-size:14px;border-radius:13px;}}"
            f"QPushButton:hover{{background:{theme.PAGE};color:{theme.INK};}}"
        )
        close.clicked.connect(self.reject)
        head.addWidget(close)
        lay.addLayout(head)

        self._head = head
        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        lay.addLayout(self.body)

        self.footer = QHBoxLayout()
        self.footer.setSpacing(10)
        self.footer.addStretch(1)
        lay.addSpacing(4)
        lay.addLayout(self.footer)

    def add_title_hint(self, text: str) -> InfoDot:
        dot = InfoDot(text)
        self._head.insertWidget(1, dot)
        self._head.insertSpacing(2, 6)
        return dot

    def add_footer(self, ok_text: str = "保存"):
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        self.ok_btn = QPushButton(ok_text)
        self.ok_btn.setObjectName("Primary")
        self.ok_btn.setCursor(Qt.PointingHandCursor)
        self.ok_btn.setDefault(True)
        self.ok_btn.setAutoDefault(True)
        self.ok_btn.clicked.connect(self.accept)
        self.footer.addWidget(cancel)
        self.footer.addWidget(self.ok_btn)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)


class PairDialog(BaseDialog):

    def __init__(self, parent, req: dict):
        super().__init__(parent, "配对请求", 440)
        self.allowed = False

        name = req.get("name") or "未知设备"
        ip = req.get("ip") or ""
        ver = req.get("ver") or ""

        self.body.addWidget(label(f"「{name}」请求和本机同步数据", size=14))
        meta = "　".join(x for x in (ip, f"版本 {ver}" if ver else "") if x)
        if meta:
            self.body.addWidget(label(meta, size=12, color=theme.MUTED))
        note = label(
            "只同步你在设置里选定的内容。确认一次之后，这台设备加入白名单，下次自动连接。",
            size=12, color=theme.MUTED,
        )
        note.setWordWrap(True)
        self.body.addWidget(note)

        deny = QPushButton("拒绝")
        deny.setObjectName("Ghost")
        deny.setFixedHeight(34)
        deny.setMinimumWidth(96)
        deny.clicked.connect(self.reject)

        allow = QPushButton("允许")
        allow.setObjectName("Primary")
        allow.setFixedHeight(34)
        allow.setMinimumWidth(96)
        allow.clicked.connect(self._ok)

        self.footer.addWidget(deny)
        self.footer.addWidget(allow)

    def _ok(self):
        self.allowed = True
        self.accept()


class WeekPicker(QWidget):
    def __init__(self, selected: list[int] | None = None, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.buttons: list[QPushButton] = []
        selected = selected if selected is not None else list(range(7))
        for i, name in enumerate(WEEK_NAMES):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setObjectName("WeekChip")
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedSize(34, 28)
            b.setStyleSheet(
                f"QPushButton{{background:{theme.PAGE};border:1px solid {theme.LINE};border-radius:14px;"
                f"font-size:12px;color:{theme.MUTED};padding:0px;}}"
                f"QPushButton:hover{{border-color:{theme.GREEN};}}"
                f"QPushButton:checked{{background:{theme.GREEN_L};border-color:{theme.GREEN};"
                f"color:{theme.GREEN_D};font-weight:700;}}"
            )
            b.setChecked(i in selected)
            self.buttons.append(b)
            row.addWidget(b)

    def value(self) -> list[int]:
        return [i for i, b in enumerate(self.buttons) if b.isChecked()]


def _time_edit(hm: str) -> QTimeEdit:
    h, m = parse_hm(hm)
    w = QTimeEdit(QTime(h, m))
    w.setDisplayFormat("HH:mm")
    w.setFixedWidth(96)
    w.setAlignment(Qt.AlignCenter)
    return w


def _row(label_text: str, widget: QWidget, hint: str = "") -> QWidget:
    wrap = QWidget()
    lay = QHBoxLayout(wrap)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    lb = label(label_text, size=13, color=theme.MUTED)
    lb.setFixedWidth(76)
    lay.addWidget(lb)
    lay.addWidget(widget)
    if hint:
        lay.addWidget(InfoDot(hint))
    lay.addStretch(1)
    return wrap


def _spin(value: int, lo: int, hi: int, suffix: str, step: int = 1, width: int = 92) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(value)
    s.setSingleStep(step)
    s.setSuffix(suffix)
    s.setFixedWidth(width)
    s.setAlignment(Qt.AlignCenter)
    return s


class SuperviseDialog(BaseDialog):
    def __init__(self, parent=None, task: dict | None = None):
        editing = task is not None
        super().__init__(parent, "编辑时间控制任务" if editing else "新建时间控制任务", 470)
        task = task or {}
        self.task = dict(task)

        self.name = QLineEdit(task.get("name", ""))
        self.name.setPlaceholderText("例如：上午学习时间控制")
        self.body.addWidget(_row("任务名称", self.name))

        self.type_box = QComboBox()
        self.type_box.addItems(["限制连续玩机", "限制累计玩机"])
        self.type_box.setCurrentIndex(0 if task.get("type", "interval") == "interval" else 1)
        self.type_box.setFixedWidth(160)
        self.body.addWidget(_row("时间控制类型", self.type_box, "连续：玩一会儿强制休息"))

        start = task.get("start", "08:00")
        end = task.get("end", "22:00")
        tw = QWidget()
        tl = QHBoxLayout(tw)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.start_edit = _time_edit(start)
        self.end_edit = _time_edit(end)
        tl.addWidget(self.start_edit)
        tl.addWidget(label("至", size=12, color=theme.MUTED))
        tl.addWidget(self.end_edit)
        tl.addStretch(1)
        self.body.addWidget(_row("生效时段", tw, "可跨零点"))

        self.week = WeekPicker(task.get("weekdays", list(range(7))))
        self.body.addWidget(_row("重复", self.week))

        self.interval_box = QWidget()
        il = QHBoxLayout(self.interval_box)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(8)
        self.play_spin = _spin(int(task.get("play_min", 45)), 1, 600, " 分钟")
        self.rest_spin = _spin(int(task.get("rest_min", 5)), 1, 240, " 分钟")
        il.addWidget(label("玩机", size=13, color=theme.MUTED))
        il.addWidget(self.play_spin)
        il.addWidget(label("后强制锁机", size=13, color=theme.MUTED))
        il.addWidget(self.rest_spin)
        il.addStretch(1)
        self.interval_row = _row("连续限制", self.interval_box)
        self.body.addWidget(self.interval_row)

        self.total_box = QWidget()
        el = QHBoxLayout(self.total_box)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(8)
        self.total_spin = _spin(int(task.get("total_min", 60)), 0, 1440, " 分钟", 5)
        el.addWidget(label("时段内累计最多玩机", size=13, color=theme.MUTED))
        el.addWidget(self.total_spin)
        el.addStretch(1)
        self.total_row = _row("累计限制", self.total_box)
        self.body.addWidget(self.total_row)

        self.enabled = Switch(checked=bool(task.get("enabled", True)))
        self.body.addWidget(_row("启用任务", self.enabled, "关闭后不参与时间控制"))

        self.type_box.currentIndexChanged.connect(self._sync_type)
        self._sync_type()
        self.add_footer()
        self._center_on_parent(parent)

    def _sync_type(self):
        is_interval = self.type_box.currentIndex() == 0
        self.interval_row.setVisible(is_interval)
        self.total_row.setVisible(not is_interval)
        self.adjustSize()

    def _center_on_parent(self, parent):
        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def result_task(self) -> dict:
        t = dict(self.task)
        t["name"] = self.name.text().strip() or "时间控制任务"
        t["type"] = "interval" if self.type_box.currentIndex() == 0 else "total"
        t["start"] = self.start_edit.time().toString("HH:mm")
        t["end"] = self.end_edit.time().toString("HH:mm")
        weeks = self.week.value()
        t["weekdays"] = weeks if len(weeks) < 7 else []
        t["play_min"] = self.play_spin.value()
        t["rest_min"] = self.rest_spin.value()
        t["total_min"] = self.total_spin.value()
        t["enabled"] = self.enabled.isChecked()
        return t


class SleepDialog(BaseDialog):
    def __init__(self, parent=None, task: dict | None = None):
        editing = task is not None
        super().__init__(parent, "编辑长专注计划" if editing else "新建长专注计划", 470)
        task = task or {}
        self.task = dict(task)

        self.name = QLineEdit(task.get("name", ""))
        self.name.setPlaceholderText("例如：早睡计划")
        self.body.addWidget(_row("计划名称", self.name))

        tw = QWidget()
        tl = QHBoxLayout(tw)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.start_edit = _time_edit(task.get("start", "23:00"))
        self.end_edit = _time_edit(task.get("end", "06:00"))
        tl.addWidget(self.start_edit)
        tl.addWidget(label("至次日", size=12, color=theme.MUTED))
        tl.addWidget(self.end_edit)
        tl.addStretch(1)
        self.body.addWidget(_row("长专注时段", tw))

        self.week = WeekPicker(task.get("weekdays", list(range(7))))
        self.body.addWidget(_row("重复", self.week))

        self.enabled = Switch(checked=bool(task.get("enabled", True)))
        self.body.addWidget(_row("启用任务", self.enabled))

        self.add_title_hint(
            "时段内会全屏锁机，可以用积分跳过。长专注没有闹钟功能，结束时间建议设得比起床时间早。"
        )

        self.add_footer()
        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def result_task(self) -> dict:
        t = dict(self.task)
        t["name"] = self.name.text().strip() or "长专注计划"
        t["start"] = self.start_edit.time().toString("HH:mm")
        t["end"] = self.end_edit.time().toString("HH:mm")
        weeks = self.week.value()
        t["weekdays"] = weeks if len(weeks) < 7 else []
        t["enabled"] = self.enabled.isChecked()
        return t


class PomoPlanDialog(BaseDialog):

    def __init__(self, parent=None, task: dict | None = None):
        super().__init__(parent, "编辑定时番茄" if task else "新建定时番茄", 520)
        task = task or {}
        self.task = dict(task)

        self.name = QLineEdit(task.get("name", ""))
        self.name.setPlaceholderText("例如：上午刷题")
        self.body.addWidget(_row("任务名称", self.name))

        start = task.get("start", "09:00")
        end = task.get("end", "11:00")
        tw = QWidget()
        tl = QHBoxLayout(tw)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.start_edit = _time_edit(start)
        self.end_edit = _time_edit(end)
        tl.addWidget(self.start_edit)
        tl.addWidget(label("至", size=12, color=theme.MUTED))
        tl.addWidget(self.end_edit)
        tl.addStretch(1)
        self.body.addWidget(_row("触发时段", tw, "时段内只触发一次"))

        self.week = WeekPicker(task.get("weekdays", list(range(7))))
        self.body.addWidget(_row("重复", self.week))

        self.trigger_box = QComboBox()
        self.trigger_box.addItem("自动执行", "auto")
        self.trigger_box.addItem("悬浮窗提醒我", "ask")
        self.trigger_box.setFixedWidth(180)
        self.trigger_box.setCurrentIndex(0 if task.get("trigger", "auto") == "auto" else 1)
        self.body.addWidget(
            _row("到点怎么办", self.trigger_box, "自动锁屏开始，或先问你要不要开始")
        )

        self.kind_box = QComboBox()
        self.kind_box.setFixedWidth(180)
        for key in (POMO_CUSTOM, POMO_CYCLE, POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED):
            self.kind_box.addItem(POMO_LABELS[key], key)
        kind = task.get("kind") or POMO_CUSTOM
        idx = max(0, self.kind_box.findData(kind))
        self.kind_box.setCurrentIndex(idx)
        self.body.addWidget(_row("计时策略", self.kind_box))

        self.params = QWidget()
        self.params_box = QVBoxLayout(self.params)
        self.params_box.setContentsMargins(0, 0, 0, 0)
        self.params_box.setSpacing(0)

        p1 = QWidget()
        v1 = QVBoxLayout(p1)
        v1.setContentsMargins(0, 2, 0, 0)
        v1.setSpacing(4)

        self.rounds_host = QWidget()
        self.rounds_layout = QVBoxLayout(self.rounds_host)
        self.rounds_layout.setContentsMargins(0, 0, 0, 0)
        self.rounds_layout.setSpacing(4)
        self.rounds_layout.setAlignment(Qt.AlignTop)

        self.rounds_scroll = QScrollArea()
        self.rounds_scroll.setWidgetResizable(True)
        self.rounds_scroll.setFixedHeight(120)
        self.rounds_scroll.setFrameShape(QFrame.NoFrame)
        self.rounds_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rounds_scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self.rounds_scroll.setWidget(self.rounds_host)
        v1.addWidget(self.rounds_scroll)

        add_btn = QPushButton("＋ 添加一轮")
        add_btn.setObjectName("LinkBtn")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(lambda: self._add_round())
        row_add = QHBoxLayout()
        row_add.setContentsMargins(0, 0, 0, 0)
        row_add.addWidget(add_btn)
        row_add.addStretch(1)
        v1.addLayout(row_add)
        self.params_box.addWidget(p1)

        p2 = QWidget()
        v2 = QVBoxLayout(p2)
        v2.setContentsMargins(0, 4, 0, 4)
        l2 = QHBoxLayout()
        l2.setSpacing(8)
        self.c_work = _spin(int(task.get("work_min", 25)), 1, 300, " 分钟")
        self.c_rest = _spin(int(task.get("rest_min", 5)), 1, 120, " 分钟")
        self.c_cycles = _spin(int(task.get("cycles", 4)), 1, 24, " 轮")
        l2.addWidget(label("工作", size=13, color=theme.MUTED))
        l2.addWidget(self.c_work)
        l2.addWidget(label("休息", size=13, color=theme.MUTED))
        l2.addWidget(self.c_rest)
        l2.addWidget(label("循环", size=13, color=theme.MUTED))
        l2.addWidget(self.c_cycles)
        l2.addStretch(1)
        v2.addStretch(1)
        l2.addWidget(InfoDot("每轮都是固定时长，跑完设定的轮数就结束。"))
        v2.addLayout(l2)
        v2.addStretch(1)
        self.params_box.addWidget(p2)

        p3 = QWidget()
        v3 = QVBoxLayout(p3)
        v3.setContentsMargins(0, 8, 0, 8)
        v3.setSpacing(6)
        l3 = QHBoxLayout()
        l3.setSpacing(8)
        self.m_work = _spin(int(task.get("work_min", 25)), 1, 300, " 分钟")
        self.m_earn = _spin(int(task.get("rest_min", 5)), 1, 60, " 分钟")
        l3.addWidget(label("每工作", size=13, color=theme.MUTED))
        l3.addWidget(self.m_work)
        l3.addWidget(label("→ 每次攒", size=13, color=theme.MUTED))
        l3.addWidget(self.m_earn)
        l3.addWidget(label("休息", size=13, color=theme.MUTED))
        l3.addWidget(InfoDot(
            "工作时长会攒成休息额度，想休息点锁屏右下角「休息」，挑几分钟就休几分钟。"
            "整场到「触发时段」结束时间为止，不用另外设总时长。"
        ))
        l3.addStretch(1)
        v3.addStretch(1)
        v3.addLayout(l3)
        v3.addStretch(1)
        self.params_box.addWidget(p3)

        p4 = QWidget()
        v4 = QVBoxLayout(p4)
        v4.setContentsMargins(0, 8, 0, 8)
        v4.setSpacing(6)
        l4 = QHBoxLayout()
        l4.setSpacing(8)
        self.f_pool = _spin(int(task.get("total_min", 60)), 1, 720, " 分钟", step=5, width=100)
        l4.addWidget(label("整场共", size=13, color=theme.MUTED))
        l4.addWidget(self.f_pool)
        l4.addWidget(label("休息", size=13, color=theme.MUTED))
        l4.addWidget(InfoDot("这笔休息额度开局就有，用一点少一点，用完就不能再休。"))
        l4.addStretch(1)
        v4.addStretch(1)
        v4.addLayout(l4)
        v4.addStretch(1)
        self.param_pages = [p1, p2, p3, p4]
        self.params_box.addWidget(p4)
        self.params.setFixedHeight(178)

        self.body.addWidget(self.params)

        self.enabled = Switch(checked=bool(task.get("enabled", True)))
        self.body.addWidget(_row("启用任务", self.enabled))

        self.tip_dot = self.add_title_hint("")
        self.trigger_box.currentIndexChanged.connect(self._sync_trigger_tip)
        self._sync_trigger_tip()

        self.round_rows: list[dict] = []
        rounds = task.get("rounds") or []
        if not rounds or kind != POMO_CUSTOM:
            w0 = int(task.get("work_min", 25))
            r0 = int(task.get("rest_min", 5))
            rounds = [{"work": w0, "rest": r0}, {"work": w0, "rest": r0}]
        for r in rounds:
            self._add_round(int(r.get("work", 25)), int(r.get("rest", 5)))

        self.kind_box.currentIndexChanged.connect(self._sync_kind)
        self._sync_kind()
        self.add_footer()
        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _sync_trigger_tip(self):
        if not hasattr(self, "tip_dot"):
            return
        if self.trigger_box.currentData() == "ask":
            self.tip_dot.setToolTip(
                "到点不会自己开始：悬浮窗会提醒你，点「现在执行」立刻开始，点「延时执行」"
                "过一会儿再问你。超过时段还没处理就自动取消。"
            )
        else:
            self.tip_dot.setToolTip(
                "到点自动开始专注并锁屏，专注结束才放开；休息阶段不锁屏。锁机时白名单里的应用仍然可用，"
                "跳过会扣积分，之后可以在番茄页恢复。"
            )

    def _add_round(self, work: int = 25, rest: int = 5):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        name = label("", size=12, color=theme.MUTED)
        name.setFixedWidth(48)
        w = _spin(int(work), 1, 300, " 分钟", width=92)
        r = _spin(int(rest), 1, 120, " 分钟", width=88)

        lay.addWidget(name)
        lay.addWidget(label("工作", size=12, color=theme.MUTED))
        lay.addWidget(w)
        lay.addWidget(label("休息", size=12, color=theme.MUTED))
        lay.addWidget(r)

        rm = QPushButton("✕")
        rm.setObjectName("LinkBtn")
        rm.setCursor(Qt.PointingHandCursor)
        rm.setStyleSheet(f"color:{theme.RED};")
        rm.setFixedWidth(26)
        lay.addWidget(rm)
        lay.addStretch(1)

        item = {"work": w, "rest": r, "widget": row, "name": name}
        rm.clicked.connect(lambda: self._remove_round(item))
        self.round_rows.append(item)
        self.rounds_layout.addWidget(row)
        self._renumber()

    def _remove_round(self, item: dict):
        if len(self.round_rows) <= 1:
            return
        self.round_rows.remove(item)
        self.rounds_layout.removeWidget(item["widget"])
        item["widget"].deleteLater()
        self._renumber()

    def _renumber(self):
        for i, item in enumerate(self.round_rows):
            item["name"].setText(f"第 {i + 1} 轮")

    def _collect_rounds(self) -> list[dict]:
        return [
            {"work": it["work"].value(), "rest": it["rest"].value()}
            for it in self.round_rows
        ]

    PARAMS_HEIGHT = 178

    def _sync_kind(self):
        idx = self.kind_box.currentIndex()
        for i, page in enumerate(self.param_pages):
            page.setVisible(i == idx)
        h = self.PARAMS_HEIGHT
        if 0 <= idx < len(self.param_pages):
            page = self.param_pages[idx]
            page.adjustSize()
            h = max(56, page.sizeHint().height())
        self.params.setFixedHeight(h)
        if self.layout() is not None:
            self.adjustSize()

    def current_kind(self) -> str:
        return self.kind_box.currentData() or POMO_CUSTOM

    def result_task(self) -> dict:
        kind = self.current_kind()
        t = dict(self.task)
        t["name"] = self.name.text().strip() or "定时番茄"
        t["start"] = self.start_edit.time().toString("HH:mm")
        t["end"] = self.end_edit.time().toString("HH:mm")
        weeks = self.week.value()
        t["weekdays"] = weeks if len(weeks) < 7 else []
        t["kind"] = kind
        t["trigger"] = self.trigger_box.currentData() or "auto"
        t["enabled"] = self.enabled.isChecked()

        if kind == POMO_CUSTOM:
            rounds = self._collect_rounds()
            t["rounds"] = rounds
            t["work_min"] = rounds[0]["work"]
            t["rest_min"] = rounds[0]["rest"]
            t["cycles"] = len(rounds)
            t["total_min"] = 0
        elif kind == POMO_CYCLE:
            t["rounds"] = []
            t["work_min"] = self.c_work.value()
            t["rest_min"] = self.c_rest.value()
            t["cycles"] = self.c_cycles.value()
            t["total_min"] = 0
        elif kind == POMO_TOTAL_MANUAL:
            t["rounds"] = []
            t["work_min"] = self.m_work.value()
            t["rest_min"] = self.m_earn.value()
            t["cycles"] = 1
            t["total_min"] = 0
        else:
            t["rounds"] = []
            t["work_min"] = 25
            t["rest_min"] = 0
            t["cycles"] = 1
            t["total_min"] = self.f_pool.value()
        return t


class AppSuperviseDialog(BaseDialog):

    def __init__(self, parent=None, task: dict | None = None, known_apps: list[str] | None = None):
        super().__init__(parent, "编辑应用时间控制" if task else "新建应用时间控制", 480)
        task = task or {}
        self.task = dict(task)

        self.name = QLineEdit(task.get("name", ""))
        self.name.setPlaceholderText("例如：别刷短视频")
        self.body.addWidget(_row("任务名称", self.name))

        self.app_edit = QLineEdit(", ".join(task_apps(task)))
        self.app_edit.setPlaceholderText("多个用逗号分隔，如 chrome, 微信")
        self.app_edit.setMinimumWidth(200)
        pick = QPushButton("选取应用")
        pick.setObjectName("Ghost")
        pick.setCursor(Qt.PointingHandCursor)
        pick.clicked.connect(self._pick_apps)
        app_row = QWidget()
        al = QHBoxLayout(app_row)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        al.addWidget(self.app_edit, 1)
        al.addWidget(pick)
        self.body.addWidget(_row("时间控制应用", app_row, "按名称包含匹配"))

        self.type_box = QComboBox()
        self.type_box.addItems(["限制连续使用", "限制累计使用"])
        self.type_box.setCurrentIndex(0 if task.get("type", "interval") == "interval" else 1)
        self.type_box.setFixedWidth(160)
        self.body.addWidget(_row("时间控制类型", self.type_box))

        tw = QWidget()
        tl = QHBoxLayout(tw)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.start_edit = _time_edit(task.get("start", "00:00"))
        self.end_edit = _time_edit(task.get("end", "23:59"))
        tl.addWidget(self.start_edit)
        tl.addWidget(label("至", size=12, color=theme.MUTED))
        tl.addWidget(self.end_edit)
        tl.addStretch(1)
        self.body.addWidget(_row("生效时段", tw, "可跨零点"))

        self.week = WeekPicker(task.get("weekdays", list(range(7))))
        self.body.addWidget(_row("重复", self.week))

        self.interval_box = QWidget()
        il = QHBoxLayout(self.interval_box)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(8)
        self.play_spin = _spin(int(task.get("play_min", 20)), 1, 600, " 分钟")
        self.rest_spin = _spin(int(task.get("rest_min", 5)), 1, 240, " 分钟")
        il.addWidget(label("连续用", size=13, color=theme.MUTED))
        il.addWidget(self.play_spin)
        il.addWidget(label("后锁机", size=13, color=theme.MUTED))
        il.addWidget(self.rest_spin)
        il.addStretch(1)
        self.interval_row = _row("连续限制", self.interval_box)
        self.body.addWidget(self.interval_row)

        self.total_box = QWidget()
        el = QHBoxLayout(self.total_box)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(8)
        self.total_spin = _spin(int(task.get("total_min", 30)), 0, 1440, " 分钟", 5)
        el.addWidget(label("时段内累计最多用", size=13, color=theme.MUTED))
        el.addWidget(self.total_spin)
        el.addStretch(1)
        self.total_row = _row("累计限制", self.total_box)
        self.body.addWidget(self.total_row)

        self.enabled = Switch(checked=bool(task.get("enabled", True)))
        self.body.addWidget(_row("启用任务", self.enabled))

        self.type_box.currentIndexChanged.connect(self._sync_type)
        self._sync_type()
        self.add_footer()
        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _pick_apps(self):
        current = self._parse_apps()
        dlg = AppPickerDialog(self, multi=True, existing=current, allow_desktop=False)
        if dlg.exec_():
            merged = list(dict.fromkeys(current + [a for a in dlg.result_apps if a]))
            self.app_edit.setText(", ".join(merged))

    def _parse_apps(self) -> list[str]:
        raw = self.app_edit.text().replace("，", ",")
        out: list[str] = []
        for part in raw.split(","):
            name = part.strip()
            if name and name not in out:
                out.append(name)
        return out

    def _sync_type(self):
        is_interval = self.type_box.currentIndex() == 0
        self.interval_row.setVisible(is_interval)
        self.total_row.setVisible(not is_interval)
        self.adjustSize()

    def result_task(self) -> dict:
        t = dict(self.task)
        t["name"] = self.name.text().strip() or "应用时间控制"
        apps = self._parse_apps()
        t["apps"] = apps
        t["app"] = apps[0] if apps else ""
        t["type"] = "interval" if self.type_box.currentIndex() == 0 else "total"
        t["start"] = self.start_edit.time().toString("HH:mm")
        t["end"] = self.end_edit.time().toString("HH:mm")
        weeks = self.week.value()
        t["weekdays"] = weeks if len(weeks) < 7 else []
        t["play_min"] = self.play_spin.value()
        t["rest_min"] = self.rest_spin.value()
        t["total_min"] = self.total_spin.value()
        t["enabled"] = self.enabled.isChecked()
        return t


class WebSuperviseDialog(BaseDialog):

    def __init__(self, parent=None, task: dict | None = None):
        super().__init__(parent, "编辑网页时间控制" if task else "新建网页时间控制", 490)
        task = task or {}
        self.task = dict(task)

        self.name = QLineEdit(task.get("name", ""))
        self.name.setPlaceholderText("例如：别刷视频网站")
        self.body.addWidget(_row("任务名称", self.name))

        self.sites = QPlainTextEdit(", ".join(task.get("domains") or task.get("sites") or []))
        self.sites.setPlaceholderText("bilibili.com\nzhihu.com\n每行一个，也可以逗号/空格分隔")
        self.sites.setFixedHeight(84)
        self.sites.setMinimumWidth(280)
        self.body.addWidget(_row("主域名", self.sites, "可粘贴多个"))

        self.type_box = QComboBox()
        self.type_box.addItems(["限制连续浏览", "限制累计浏览"])
        self.type_box.setCurrentIndex(0 if task.get("type", "interval") == "interval" else 1)
        self.type_box.setFixedWidth(160)
        self.body.addWidget(_row("时间控制类型", self.type_box))

        tw = QWidget()
        tl = QHBoxLayout(tw)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.start_edit = _time_edit(task.get("start", "00:00"))
        self.end_edit = _time_edit(task.get("end", "23:59"))
        tl.addWidget(self.start_edit)
        tl.addWidget(label("至", size=12, color=theme.MUTED))
        tl.addWidget(self.end_edit)
        tl.addStretch(1)
        self.body.addWidget(_row("生效时段", tw))

        self.week = WeekPicker(task.get("weekdays", list(range(7))))
        self.body.addWidget(_row("重复", self.week))

        self.interval_box = QWidget()
        il = QHBoxLayout(self.interval_box)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(8)
        self.play_spin = _spin(int(task.get("play_min", 10)), 1, 600, " 分钟")
        self.rest_spin = _spin(int(task.get("rest_min", 5)), 1, 240, " 分钟")
        il.addWidget(label("连续看", size=13, color=theme.MUTED))
        il.addWidget(self.play_spin)
        il.addWidget(label("后锁机", size=13, color=theme.MUTED))
        il.addWidget(self.rest_spin)
        il.addStretch(1)
        self.interval_row = _row("连续限制", self.interval_box)
        self.body.addWidget(self.interval_row)

        self.total_box = QWidget()
        el = QHBoxLayout(self.total_box)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(8)
        self.total_spin = _spin(int(task.get("total_min", 20)), 0, 1440, " 分钟", 5)
        el.addWidget(label("时段内累计最多看", size=13, color=theme.MUTED))
        el.addWidget(self.total_spin)
        el.addStretch(1)
        self.total_row = _row("累计限制", self.total_box)
        self.body.addWidget(self.total_row)

        self.enabled = Switch(checked=bool(task.get("enabled", True)))
        self.body.addWidget(_row("启用任务", self.enabled))

        self.add_title_hint(
            "填主域名即可，比如 bilibili.com（www、https、后面的路径都会自动去掉）。"
            "只要浏览器当前标签页属于这个域名就开始计时，到点锁机；只监控浏览器，不劫持网络。"
        )

        self.type_box.currentIndexChanged.connect(self._sync_type)
        self._sync_type()
        self.add_footer()
        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _sync_type(self):
        is_interval = self.type_box.currentIndex() == 0
        self.interval_row.setVisible(is_interval)
        self.total_row.setVisible(not is_interval)
        self.adjustSize()

    def result_task(self) -> dict:
        t = dict(self.task)
        t["name"] = self.name.text().strip() or "网页时间控制"
        domains = []
        raw_text = self.sites.toPlainText().replace("，", ",").replace(",", " ").replace("\n", " ")
        for raw in raw_text.split():
            d = normalize_domain(raw)
            if d and d not in domains:
                domains.append(d)
        t["domains"] = domains
        t.pop("sites", None)
        t["type"] = "interval" if self.type_box.currentIndex() == 0 else "total"
        t["start"] = self.start_edit.time().toString("HH:mm")
        t["end"] = self.end_edit.time().toString("HH:mm")
        weeks = self.week.value()
        t["weekdays"] = weeks if len(weeks) < 7 else []
        t["play_min"] = self.play_spin.value()
        t["rest_min"] = self.rest_spin.value()
        t["total_min"] = self.total_spin.value()
        t["enabled"] = self.enabled.isChecked()
        return t


class AppPickerDialog(BaseDialog):

    def __init__(self, parent=None, multi: bool = True, existing: list[str] | None = None,
                 title: str | None = None, allow_desktop: bool = True, source: str = "running",
                 sites: list[str] | None = None):
        super().__init__(parent, title or ("选择要放行的程序" if multi else "选择要切换的程序"), 560)
        self.multi = multi
        self.sites = list(sites or [])
        self.source = source
        self.existing = set(existing or [])
        self.allow_desktop = allow_desktop
        self.result_apps: list[str] = []
        self.result_handle: int = 0
        self.result_label: str = ""
        self.result_app: str = ""
        self.result_site: str = ""

        if source == "whitelist":
            tip_text = "这里只列出你已经放行的程序和网站，点程序就切过去，点网站会用浏览器打开它。"
        elif multi:
            tip_text = "勾选后加入白名单，锁机期间这些程序可以正常使用。"
        else:
            tip_text = "点一个程序，立刻把它加入白名单并切过去。"
        self.add_title_hint(tip_text)

        self.search = QLineEdit()
        self.search.setPlaceholderText("筛选程序名或窗口标题…")
        self.search.textChanged.connect(self._filter)
        self.body.addWidget(self.search)

        self.list = QListWidget()
        self.list.setFixedHeight(330)
        self.list.setStyleSheet(
            f"QListWidget{{background:{theme.CARD};border:1px solid {theme.LINE};border-radius:10px;"
            f"outline:none;padding:4px;}}"
            f"QListWidget::item{{padding:7px 6px;border-radius:6px;}}"
            f"QListWidget::item:hover{{background:{theme.PAGE};}}"
            f"QListWidget::item:selected{{background:{theme.GREEN_L};color:{theme.GREEN_D};}}"
        )
        self.list.itemClicked.connect(self._on_click)
        self.body.addWidget(self.list)

        self._load()
        if multi:
            self.add_footer("加入白名单")
        else:
            self.footer.addWidget(label("点列表里的程序即可切换", size=12, color=theme.MUTED))
            cancel = QPushButton("关闭")
            cancel.setObjectName("Ghost")
            cancel.setCursor(Qt.PointingHandCursor)
            cancel.clicked.connect(self.reject)
            self.footer.addWidget(cancel)

        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _load(self):
        from .platform_utils import friendly_app_name, list_running_windows

        self.list.clear()
        if self.source == "whitelist":
            self._load_whitelist(list_running_windows(), friendly_app_name)
            return
        if self.allow_desktop:
            item = QListWidgetItem("回桌面")
            item.setData(Qt.UserRole, {"name": "桌面", "handle": 0, "label": "桌面", "title": ""})
            if self.multi:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if "桌面" in self.existing else Qt.Unchecked)
            self.list.addItem(item)

        seen = set()
        for w in list_running_windows():
            label = friendly_app_name(w.get("app", ""), w.get("title", ""))
            key = label.lower()
            if key in seen:
                continue
            seen.add(key)
            text = label
            if w.get("title") and w["title"] != label:
                text = f"{label}    {w['title'][:50]}"
            item = QListWidgetItem(text)
            item.setData(
                Qt.UserRole,
                {"name": label, "handle": int(w.get("handle", 0)), "label": label, "title": w.get("title", "")},
            )
            if self.multi:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if label in self.existing else Qt.Unchecked)
                if label in self.existing:
                    item.setForeground(QColor(theme.GREEN_D))
            self.list.addItem(item)

        if not self.list.count():
            empty = QListWidgetItem("没有找到可选取的窗口")
            empty.setFlags(Qt.NoItemFlags)
            self.list.addItem(empty)

    def _load_whitelist(self, windows, friendly):
        names = [n for n in (self.existing or []) if n]

        if self.allow_desktop:
            item = QListWidgetItem("回桌面")
            item.setData(Qt.UserRole, {"name": "桌面", "handle": 0, "label": "桌面"})
            self.list.addItem(item)

        def find_handle(name: str) -> int:
            key = name.lower()
            for w in windows:
                label = friendly(w.get("app", ""), w.get("title", ""))
                hay = f"{label} {w.get('app', '')} {w.get('title', '')}".lower()
                if label.lower() == key or key in hay:
                    return int(w.get("handle") or 0)
            return 0

        for name in names:
            handle = find_handle(name)
            item = QListWidgetItem(f"{name}    {'打开中' if handle else '未运行'}")
            item.setData(Qt.UserRole, {"name": name, "handle": handle, "label": name})
            if not handle:
                item.setFlags(Qt.ItemIsEnabled)
                item.setForeground(QColor("#A7B1C2"))
            self.list.addItem(item)

        if not names and not self.sites:
            hint = QListWidgetItem("白名单还是空的，去「我的 → 锁机白名单」加几个程序")
            hint.setFlags(Qt.NoItemFlags)
            self.list.addItem(hint)

        if self.sites:
            sep = QListWidgetItem("—— 网页白名单 ——")
            sep.setFlags(Qt.NoItemFlags)
            font = sep.font()
            font.setPointSizeF(max(8.0, font.pointSizeF() - 0.5))
            sep.setFont(font)
            sep.setForeground(QColor("#A7B1C2"))
            self.list.addItem(sep)
            for domain in self.sites:
                item = QListWidgetItem(f"🌐  {domain}")
                item.setData(
                    Qt.UserRole,
                    {"kind": "site", "name": domain, "handle": 0, "label": domain,
                     "url": f"https://{domain}"},
                )
                item.setForeground(QColor(theme.BLUE))
                self.list.addItem(item)

    def _filter(self, text: str):
        text = (text or "").lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(text) and text not in item.text().lower())

    def _on_click(self, item):
        if self.multi:
            return
        data = item.data(Qt.UserRole) or {}
        if data.get("kind") == "site":
            self.result_site = data.get("url") or ""
            self.result_label = data.get("label") or ""
            self.accept()
            return
        self.result_handle = int(data.get("handle") or 0)
        self.result_label = data.get("label") or item.text()
        self.result_app = data.get("name") or ""
        self.accept()

    def accept(self):
        if self.multi:
            apps = []
            for i in range(self.list.count()):
                item = self.list.item(i)
                if item.checkState() == Qt.Checked:
                    data = item.data(Qt.UserRole) or {}
                    name = data.get("name") or item.text()
                    if name:
                        apps.append(name)
            self.result_apps = apps
        super().accept()


class CloseDialog(BaseDialog):

    def __init__(self, parent=None):
        super().__init__(parent, "关闭自律使用电脑", 440)
        self.choice = ""

        self.add_title_hint(
            "收进托盘后，玩机时间控制、网页时间控制、定时番茄和锁机都照常生效，"
            "点托盘图标可以再打开；直接退出会停掉所有任务。"
        )

        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)

        quit_btn = QPushButton("直接退出")
        quit_btn.setObjectName("Ghost")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.setStyleSheet(f"QPushButton#Ghost{{color:{theme.RED};}}")
        quit_btn.clicked.connect(lambda: self._done("quit"))

        tray_btn = QPushButton("收进托盘")
        tray_btn.setObjectName("Primary")
        tray_btn.setCursor(Qt.PointingHandCursor)
        tray_btn.setDefault(True)
        tray_btn.clicked.connect(lambda: self._done("tray"))

        self.footer.addWidget(cancel)
        self.footer.addWidget(quit_btn)
        self.footer.addWidget(tray_btn)

        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _done(self, choice: str):
        self.choice = choice
        self.accept()


class PowerDialog(BaseDialog):

    def __init__(self, parent=None):
        super().__init__(parent, "关机", 420)
        self.confirmed = False

        self.add_title_hint("数据会先保存，长专注计划明天照常生效；关机后本次锁机结束，下次开机不会补锁。")

        cancel = QPushButton("再等等")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)

        ok = QPushButton("关机")
        ok.setObjectName("Ghost")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setStyleSheet(f"QPushButton#Ghost{{color:{theme.RED};}}")
        ok.clicked.connect(self._done)

        self.footer.addWidget(cancel)
        self.footer.addWidget(ok)

        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _done(self):
        self.confirmed = True
        self.accept()


class SnoozeDialog(BaseDialog):

    def __init__(self, parent=None, name: str = ""):
        super().__init__(parent, "延时执行", 400)
        self.minutes = 0

        self.add_title_hint(
            f"「{name}」到点会再弹一次悬浮窗，仍然可以选现在执行或继续延时。"
            if name else "到点会再弹一次悬浮窗提醒你。"
        )

        row = QHBoxLayout()
        row.setSpacing(8)
        self.spin = _spin(10, 1, 180, " 分钟", width=130)
        row.addWidget(self.spin)
        row.addStretch(1)
        self.body.addLayout(row)

        quick = QHBoxLayout()
        quick.setSpacing(8)
        for m in (5, 10, 15, 30):
            b = QPushButton(f"{m} 分钟")
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, mm=m: self.spin.setValue(mm))
            quick.addWidget(b)
        quick.addStretch(1)
        self.body.addLayout(quick)

        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)

        ok = QPushButton("延时")
        ok.setObjectName("Primary")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self._done)

        self.footer.addWidget(cancel)
        self.footer.addWidget(ok)

        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _done(self):
        self.minutes = self.spin.value()
        self.accept()


class RestDialog(BaseDialog):

    def __init__(self, parent=None, pool: int = 0, kind: str = ""):
        super().__init__(parent, "休息一下", 430)
        self.pool = max(0, int(pool))
        self.minutes = 0

        tip_text = (
            f"现在可以休息 {self.pool} 分钟，想休多久自己挑，剩下的留着下次用。"
            if self.pool > 0 else
            "休息额度还不够，再工作一会儿就能攒到。"
        )
        self.add_title_hint(tip_text)

        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        self.spin = QSpinBox()
        self.spin.setRange(1, max(1, self.pool))
        self.spin.setValue(min(5, max(1, self.pool)))
        self.spin.setSuffix(" 分钟")
        self.spin.setFixedWidth(132)
        self.spin.setAlignment(Qt.AlignCenter)
        rl.addWidget(label("休息", size=13, color=theme.MUTED))
        rl.addWidget(self.spin)
        for txt, val in (("5 分", 5), ("10 分", 10), ("全部", self.pool)):
            if val > self.pool or val <= 0:
                continue
            b = QPushButton(txt)
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, v=val: self.spin.setValue(min(v, self.pool)))
            rl.addWidget(b)
        rl.addStretch(1)
        self.body.addWidget(row)

        self.body.addWidget(
            label("休息期间不锁屏，时间到了自动回到专注。", size=12, color=theme.MUTED)
        )

        self.add_footer("开始休息")
        if self.pool <= 0:
            self.ok_btn.setEnabled(False)

        if parent:
            g = parent.window().geometry()
            self.adjustSize()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def accept(self):
        self.minutes = int(self.spin.value())
        super().accept()
