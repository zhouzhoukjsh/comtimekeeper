# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from .. import theme
from ..dialogs import AppSuperviseDialog, SuperviseDialog, WebSuperviseDialog
from ..store import fmt_duration, in_window, task_apps
from ..widgets import Card, ProgressBar, label
from .base import Page
from .common import empty_state, task_row


def _bar(value: int, maximum: int, color: str = theme.GREEN) -> ProgressBar:
    bar = ProgressBar(height=8, color=color)
    bar.set_range(maximum, value)
    return bar


class _Section(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        self.banner = Card(padding=18)
        top = QHBoxLayout()
        self.title = label("", size=15, bold=True)
        top.addWidget(self.title)
        top.addStretch(1)
        self.value = label("", size=14, bold=True, color=theme.GREEN_D)
        top.addWidget(self.value)
        self.banner.body().addLayout(top)
        self.bar = _bar(0, 60)
        self.banner.body().addWidget(self.bar)
        self.hint = label("", size=12, color=theme.MUTED)
        self.banner.body().addWidget(self.hint)
        lay.addWidget(self.banner)

        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(12)
        lay.addLayout(self.list_box)
        lay.addStretch(1)


class SupervisePage(Page):
    def __init__(self, engine, parent=None):
        super().__init__("时间控制", "限制玩机时长，或者盯住某个应用", parent)
        self.engine = engine

        self.new_btn = QPushButton("＋ 新建时间控制任务")
        self.new_btn.setObjectName("Primary")
        self.new_btn.setCursor(Qt.PointingHandCursor)
        self.new_btn.clicked.connect(self.new_task)
        self.head_right.addWidget(self.new_btn)

        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.tab_buttons: list[QPushButton] = []
        for i, text in enumerate(("玩机时间控制", "应用时间控制", "网页时间控制")):
            b = QPushButton(text)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _, idx=i: self.switch_tab(idx))
            self.tab_buttons.append(b)
            tabs.addWidget(b)
        tabs.addStretch(1)
        self.add_layout(tabs)

        self.stack = QStackedWidget()
        self.section_play = _Section()
        self.section_app = _Section()
        self.section_web = _Section()
        self.stack.addWidget(self.section_play)
        self.stack.addWidget(self.section_app)
        self.stack.addWidget(self.section_web)
        self.add(self.stack)

        self.refresh()

    def switch_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.tab_buttons):
            b.setChecked(i == idx)
        self.new_btn.setText(
            ("＋ 新建时间控制任务", "＋ 新建应用时间控制", "＋ 新建网页时间控制")[idx]
        )
        self.update_ui()

    @property
    def tab(self) -> int:
        return self.stack.currentIndex()

    def new_task(self):
        if self.tab == 0:
            dlg = SuperviseDialog(self)
            if dlg.exec_():
                self.engine.store.add_task("supervise", dlg.result_task())
                self.refresh()
        elif self.tab == 1:
            dlg = AppSuperviseDialog(self, known_apps=self._known_apps())
            if dlg.exec_():
                task = dlg.result_task()
                if task.get("app"):
                    self.engine.store.add_task("app_supervise", task)
                    self.refresh()
        else:
            dlg = WebSuperviseDialog(self)
            if dlg.exec_():
                task = dlg.result_task()
                if task.get("domains"):
                    self.engine.store.add_task("web_supervise", task)
                    self.engine.learn_domains(task.get("domains"))
                    self.refresh()

    def _known_apps(self) -> list[str]:
        apps = [n for n, _ in self.engine.store.top_apps(limit=12)]
        for t in self.engine.store.state.get("app_supervise", []):
            apps.extend(task_apps(t))
        return list(dict.fromkeys(apps))

    def _edit(self, task: dict):
        if self.tab == 0:
            dlg = SuperviseDialog(self, task)
            if dlg.exec_():
                self.engine.store.update_task("supervise", dlg.result_task())
                self.refresh()
        elif self.tab == 1:
            dlg = AppSuperviseDialog(self, task, known_apps=self._known_apps())
            if dlg.exec_():
                self.engine.store.update_task("app_supervise", dlg.result_task())
                self.refresh()
        else:
            dlg = WebSuperviseDialog(self, task)
            if dlg.exec_():
                task = dlg.result_task()
                self.engine.store.update_task("web_supervise", task)
                self.engine.learn_domains(task.get("domains"))
                self.refresh()

    def _copy(self, task: dict):
        key = ("supervise", "app_supervise", "web_supervise")[self.tab]
        if self.tab == 0:
            dlg = SuperviseDialog(self, dict(task))
        elif self.tab == 1:
            dlg = AppSuperviseDialog(self, dict(task), known_apps=self._known_apps())
        else:
            dlg = WebSuperviseDialog(self, dict(task))
        if dlg.exec_():
            new = dlg.result_task()
            new.pop("id", None)
            self.engine.store.add_task(key, new)
            self.refresh()

    def _delete(self, task: dict):
        key = ("supervise", "app_supervise", "web_supervise")[self.tab]
        self.engine.store.delete_task(key, task.get("id"))
        self.refresh()

    def _toggle(self, task_id: str, enabled: bool):
        key = ("supervise", "app_supervise", "web_supervise")[self.tab]
        self.engine.store.toggle_task(key, task_id, enabled)
        self.refresh()

    def refresh(self):
        self._render_play()
        self._render_app()
        self._render_web()
        self.update_banner()

    def update_ui(self):
        self.update_banner()

    def _render_play(self):
        box = self.section_play.list_box
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        tasks = self.engine.store.state["supervise"]
        if not tasks:
            box.addWidget(
                empty_state("还没有玩机时间控制任务。\n新建一个，比如「连续玩机 45 分钟，强制休息 5 分钟」。")
            )
        for t in tasks:
            box.addWidget(task_row(t, "supervise", self._toggle, self._edit, self._delete, self._copy))

    def _render_app(self):
        box = self.section_app.list_box
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        tasks = self.engine.store.state.get("app_supervise", [])
        if not tasks:
            box.addWidget(
                empty_state("还没有应用时间控制任务。\n比如「bilibili 连续使用 20 分钟，锁机 10 分钟」。")
            )
        for t in tasks:
            box.addWidget(task_row(t, "app", self._toggle, self._edit, self._delete, self._copy))

    def update_banner(self):
        self._banner_play()
        self._banner_app()
        self._banner_web()

    def _banner_play(self):
        s = self.section_play
        day = self.engine.store.day()
        active = None
        for t in self.engine.store.state["supervise"]:
            if t.get("enabled") and in_window(t["start"], t["end"], t.get("weekdays")):
                active = t
                break
        if active is None:
            s.title.setText("当前没有生效的玩机时间控制")
            s.value.setText("自由使用")
            s.hint.setText("")
            s.bar.hide()
            return
        s.bar.show()
        tid = active.get("id", "")
        used = int(day["task_use"].get(tid, 0))
        s.title.setText(f"时间控制中，{active.get('name')}")
        if active.get("type") == "total":
            limit = int(active.get("total_min", 60)) * 60
            s.value.setText(f"{used // 60} / {limit // 60} 分钟")
            s.bar.set_range(limit, used)
            if limit <= 0:
                s.hint.setText("累计上限设为 0：时段内完全不许用，进入时段立即锁机")
            else:
                left = max(0, limit - used)
                s.hint.setText(f"时段内还能玩机约 {left // 60} 分 {left % 60} 秒")
        else:
            play = int(active.get("play_min", 45)) * 60
            s.value.setText(f"已连续 {fmt_duration(used)}")
            s.bar.set_range(play, used)
            left = max(0, play - used)
            s.hint.setText(f"再玩 {left // 60} 分 {left % 60} 秒后强制锁机 {active.get('rest_min', 5)} 分钟")

    def _banner_app(self):
        s = self.section_app
        day = self.engine.store.day()
        active = None
        for t in self.engine.store.state.get("app_supervise", []):
            if t.get("enabled") and in_window(t["start"], t["end"], t.get("weekdays")):
                active = t
                break
        if active is None:
            s.title.setText("当前没有生效的应用时间控制")
            s.value.setText(self.engine.current_app or "自由使用")
            s.hint.setText("")
            s.bar.hide()
            return
        s.bar.show()
        tid = active.get("id", "")
        used = int(day["app_use"].get(tid, 0))
        s.title.setText(f"应用时间控制中，{' / '.join(task_apps(active)[:2])}")
        if active.get("type") == "total":
            limit = int(active.get("total_min", 30)) * 60
            s.value.setText(f"{used // 60} / {limit // 60} 分钟")
            s.bar.set_range(limit, used)
            if limit <= 0:
                s.hint.setText("累计上限设为 0：这个应用一打开就锁机")
            else:
                s.hint.setText(f"今天在这个应用上还剩 {max(0, limit - used) // 60} 分钟")
        else:
            play = int(active.get("play_min", 20)) * 60
            s.value.setText(f"已连续 {fmt_duration(used)}")
            s.bar.set_range(play, used)
            s.hint.setText(f"再连续用 {max(0, play - used) // 60} 分钟就锁机 {active.get('rest_min', 5)} 分钟")

    def _render_web(self):
        box = self.section_web.list_box
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        tasks = self.engine.store.state.get("web_supervise", [])
        if not tasks:
            box.addWidget(
                empty_state("还没有网页时间控制。\n填主域名，比如「bilibili.com 连续看 10 分钟，锁机 5 分钟」，只盯这个站。")
            )
        for t in tasks:
            box.addWidget(task_row(t, "web", self._toggle, self._edit, self._delete, self._copy))

    def _banner_web(self):
        s = self.section_web
        day = self.engine.store.day()
        active = None
        for t in self.engine.store.state.get("web_supervise", []):
            if t.get("enabled") and in_window(t["start"], t["end"], t.get("weekdays")):
                active = t
                break
        if active is None:
            s.title.setText("当前没有生效的网页时间控制")
            s.value.setText("自由浏览")
            s.hint.setText("")
            s.bar.hide()
            return
        s.bar.show()
        tid = active.get("id", "")
        used = int(day["web_use"].get(tid, 0))
        sites = active.get("domains") or active.get("sites") or []
        s.title.setText(f"网页时间控制中，{' / '.join(sites[:2])}")
        if active.get("type") == "total":
            limit = int(active.get("total_min", 20)) * 60
            s.value.setText(f"{used // 60} / {limit // 60} 分钟")
            s.bar.set_range(limit, used)
            if limit <= 0:
                s.hint.setText("累计上限设为 0：打开这类网站立即锁机")
            else:
                s.hint.setText(f"这类网站今天还能看 {max(0, limit - used) // 60} 分钟")
        else:
            play = int(active.get("play_min", 10)) * 60
            s.value.setText(f"已连续 {fmt_duration(used)}")
            s.bar.set_range(play, used)
            s.hint.setText(f"再连续看 {max(0, play - used) // 60} 分钟就锁机 {active.get('rest_min', 5)} 分钟")
