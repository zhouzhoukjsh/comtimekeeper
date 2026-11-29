# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout

from .. import theme
from ..dialogs import SleepDialog
from ..store import in_window
from ..widgets import Card, InfoDot, label
from .base import Page
from .common import empty_state, task_row


class SleepPage(Page):
    def __init__(self, engine, parent=None):
        super().__init__("长专注", "设定一段时间，到点就全屏锁机", parent)
        self.engine = engine

        new_btn = QPushButton("＋ 新建长专注计划")
        new_btn.setObjectName("Primary")
        new_btn.setCursor(Qt.PointingHandCursor)
        new_btn.clicked.connect(self.new_task)
        self.head_right.addWidget(new_btn)

        state = Card(padding=18)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.state_dot = label("●", size=12, color=theme.MUTED)
        row.addWidget(self.state_dot)
        self.state_lb = label("当前未在长专注时段", size=14, bold=True)
        row.addWidget(self.state_lb)
        self.state_hint = InfoDot("时段内会全屏锁机，可用积分跳过。", size=15)
        row.addWidget(self.state_hint)
        row.addStretch(1)
        state.body().addLayout(row)
        self.add(state)

        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(12)
        self.add_layout(self.list_box)
        self.stretch()

        self.refresh()

    def new_task(self):
        dlg = SleepDialog(self)
        if dlg.exec_():
            self.engine.store.add_task("sleep", dlg.result_task())
            self.refresh()

    def _edit(self, task: dict):
        dlg = SleepDialog(self, task)
        if dlg.exec_():
            self.engine.store.update_task("sleep", dlg.result_task())
            self.refresh()

    def _copy(self, task: dict):
        dlg = SleepDialog(self, dict(task))
        if dlg.exec_():
            new = dlg.result_task()
            new.pop("id", None)
            self.engine.store.add_task("sleep", new)
            self.refresh()

    def _delete(self, task: dict):
        self.engine.store.delete_task("sleep", task.get("id"))
        self.refresh()

    def _toggle(self, task_id: str, enabled: bool):
        self.engine.store.toggle_task("sleep", task_id, enabled)
        self.refresh()

    def refresh(self):
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        tasks = self.engine.store.state["sleep"]
        if not tasks:
            self.list_box.addWidget(
                empty_state("还没有长专注计划。\n新建一个「23:00 — 次日 06:00」，到点自动锁机。")
            )
        for t in tasks:
            self.list_box.addWidget(task_row(t, "sleep", self._toggle, self._edit, self._delete, self._copy))
        self.update_banner()

    def update_ui(self):
        self.update_banner()

    def update_banner(self):
        current = None
        for t in self.engine.store.state["sleep"]:
            if t.get("enabled") and in_window(t["start"], t["end"], t.get("weekdays")):
                current = t
                break
        if current:
            self.state_dot.setStyleSheet("color:#16A05A;font-size:12px;")
            self.state_lb.setText(f"长专注时段中，{current.get('name')}")
            self.state_hint.setToolTip(f"{current['start']} — 次日 {current['end']}，已全屏锁机。")
        else:
            self.state_dot.setStyleSheet(f"color:{theme.MUTED};font-size:12px;")
            self.state_lb.setText("当前未在长专注时段")
            self.state_hint.setToolTip("时段内会全屏锁机，可用积分跳过。")
