# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..dialogs import PomoPlanDialog
from ..engine import (
    POMO_CYCLE,
    POMO_LABELS,
    POMO_CUSTOM,
    POMO_TOTAL_FIXED,
    POMO_TOTAL_MANUAL,
)
from ..store import fmt_clock, in_window
from ..widgets import Card, InfoDot, RingTimer, StatTile, Switch, hline, label
from .base import Page
from .common import week_text

MODES = [POMO_CUSTOM, POMO_CYCLE, POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED]


def _spin(value: int, lo: int, hi: int, suffix: str, width: int = 96, step: int = 1) -> QSpinBox:
    w = QSpinBox()
    w.setRange(lo, hi)
    w.setValue(value)
    w.setSingleStep(step)
    w.setSuffix(suffix)
    w.setFixedWidth(width)
    w.setAlignment(Qt.AlignCenter)
    return w


class PomodoroPage(Page):
    def __init__(self, engine, parent=None):
        super().__init__("番茄", "专注时全屏锁机，休息时放开；白名单程序仍可用", parent)
        self.engine = engine
        s = engine.store.settings

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.tile_pomo = StatTile("今日番茄", "0", accent=theme.GREEN)
        self.tile_focus = StatTile("今日专注", "0 分", accent=theme.BLUE)
        self.tile_active = StatTile("今日用机", "0 分", accent=theme.ORANGE)
        for t in (self.tile_pomo, self.tile_focus, self.tile_active):
            stats.addWidget(t)
        self.add_layout(stats)

        self.skip_bar = QFrame()
        self.skip_bar.setObjectName("SkipBar")
        self.skip_bar.setStyleSheet(
            f"QFrame#SkipBar{{background:#FFF7E6;border:1px solid #F3DDB0;border-radius:12px;}}"
        )
        sbl = QHBoxLayout(self.skip_bar)
        sbl.setContentsMargins(14, 10, 12, 10)
        sbl.setSpacing(10)
        self.skip_text = label("", size=13, color="#8A5B00")
        sbl.addWidget(self.skip_text)
        sbl.addStretch(1)
        self.skip_btn = QPushButton("恢复")
        self.skip_btn.setObjectName("Primary")
        self.skip_btn.setCursor(Qt.PointingHandCursor)
        self.skip_btn.setMinimumWidth(84)
        self.skip_btn.clicked.connect(self._on_restore_skip)
        sbl.addWidget(self.skip_btn)
        self.skip_bar.hide()
        self.add(self.skip_bar)

        main = Card(padding=22)
        row = QHBoxLayout()
        row.setSpacing(26)

        left = QVBoxLayout()
        left.setSpacing(10)
        self.ring = RingTimer(diameter=248)
        left.addWidget(self.ring, 0, Qt.AlignHCenter)
        self.state_lb = label("", size=12, color=theme.MUTED)
        self.state_lb.setAlignment(Qt.AlignCenter)
        left.addWidget(self.state_lb)
        row.addLayout(left, 0)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(label("计时策略", size=16, bold=True))

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.mode_buttons: list[QPushButton] = []
        for i, kind in enumerate(MODES):
            b = QPushButton(POMO_LABELS[kind])
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _, idx=i: self.set_mode(idx))
            self.mode_buttons.append(b)
            chips.addWidget(b)
        chips.addStretch(1)
        right.addLayout(chips)

        self.params = QStackedWidget()
        self.params.setFixedHeight(150)

        p1 = QWidget()
        v1 = QVBoxLayout(p1)
        v1.setContentsMargins(0, 4, 0, 0)
        v1.setSpacing(4)

        self.rounds_host = QWidget()
        self.rounds_layout = QVBoxLayout(self.rounds_host)
        self.rounds_layout.setContentsMargins(0, 0, 0, 0)
        self.rounds_layout.setSpacing(4)
        self.rounds_layout.setAlignment(Qt.AlignTop)

        self.rounds_scroll = QScrollArea()
        self.rounds_scroll.setWidgetResizable(True)
        self.rounds_scroll.setFixedHeight(96)
        self.rounds_scroll.setFrameShape(QScrollArea.NoFrame)
        self.rounds_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rounds_scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self.rounds_scroll.setWidget(self.rounds_host)
        v1.addWidget(self.rounds_scroll)

        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        add_btn = QPushButton("＋ 添加一轮")
        add_btn.setObjectName("LinkBtn")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(lambda: (self._add_round(), self.update_ui()))
        foot.addWidget(add_btn)
        foot.addStretch(1)
        v1.addLayout(foot)

        self.round_rows: list[dict] = []
        self._add_round(int(s.get("work_min", 25)), int(s.get("rest_min", 5)))
        self._add_round(int(s.get("work_min", 25)), int(s.get("rest_min", 5)))
        self.params.addWidget(p1)

        p2 = QWidget()
        l2 = QHBoxLayout(p2)
        l2.setContentsMargins(0, 8, 0, 8)
        l2.setSpacing(8)
        self.c_work = _spin(int(s.get("work_min", 25)), 1, 180, " 分钟")
        self.c_rest = _spin(int(s.get("rest_min", 5)), 1, 60, " 分钟")
        self.c_cycles = _spin(int(s.get("cycles", 4)), 1, 12, " 轮", 84)
        l2.addWidget(label("工作", size=13, color=theme.MUTED))
        l2.addWidget(self.c_work)
        l2.addWidget(label("休息", size=13, color=theme.MUTED))
        l2.addWidget(self.c_rest)
        l2.addWidget(label("共", size=13, color=theme.MUTED))
        l2.addWidget(self.c_cycles)
        l2.addStretch(1)
        self.params.addWidget(p2)

        p3 = QWidget()
        l3 = QHBoxLayout()
        l3.setSpacing(8)
        self.m_work = _spin(int(s.get("work_min", 25)), 1, 180, " 分钟")
        self.m_earn = _spin(int(s.get("rest_min", 5)), 1, 60, " 分钟")
        self.m_total = _spin(int(s.get("manual_total_min", 120)), 10, 600, " 分钟", 100, 5)
        l3.addWidget(label("每工作", size=13, color=theme.MUTED))
        l3.addWidget(self.m_work)
        l3.addWidget(label("→ 每次攒", size=13, color=theme.MUTED))
        l3.addWidget(self.m_earn)
        l3.addWidget(label("休息", size=13, color=theme.MUTED))
        l3.addSpacing(10)
        l3.addWidget(label("总共", size=13, color=theme.MUTED))
        l3.addWidget(self.m_total)
        l3.addStretch(1)
        l3.addWidget(InfoDot(
            "额度一点点攒：每工作满设定分钟就往休息池里加。想休息点锁屏右下角「休息」，"
            "自己挑分钟数。到「总共」时间后这盘自动结束。"
        ))
        v3 = QVBoxLayout(p3)
        v3.setContentsMargins(0, 8, 0, 8)
        v3.setSpacing(6)
        v3.addLayout(l3)
        v3.addStretch(1)
        self.params.addWidget(p3)

        p4 = QWidget()
        l4 = QHBoxLayout()
        l4.setSpacing(8)
        self.f_pool = _spin(60, 1, 720, " 分钟", 104, 5)
        l4.addWidget(label("整场共", size=13, color=theme.MUTED))
        l4.addWidget(self.f_pool)
        l4.addWidget(label("休息", size=13, color=theme.MUTED))
        l4.addStretch(1)
        l4.addWidget(InfoDot(
            "额度开局就有，用一点少一点，用完就不能再休。同样点锁屏上的「休息」自己挑分钟数。"
        ))
        v4 = QVBoxLayout(p4)
        v4.setContentsMargins(0, 8, 0, 8)
        v4.setSpacing(6)
        v4.addLayout(l4)
        v4.addStretch(1)
        self.params.addWidget(p4)

        right.addWidget(self.params)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.start_btn = QPushButton("开始番茄")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.setMinimumHeight(42)
        self.start_btn.setMinimumWidth(150)
        self.start_btn.clicked.connect(self._on_start)
        btns.addWidget(self.start_btn)

        self.resume_btn = QPushButton("继续专注")
        self.resume_btn.setObjectName("Primary")
        self.resume_btn.setCursor(Qt.PointingHandCursor)
        self.resume_btn.setMinimumHeight(42)
        self.resume_btn.setMinimumWidth(120)
        self.resume_btn.clicked.connect(self._on_resume)
        self.resume_btn.hide()
        btns.addWidget(self.resume_btn)

        self.stop_btn = QPushButton("结束并记录")
        self.stop_btn.setObjectName("Ghost")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.clicked.connect(lambda: self.engine.stop_focus(True))
        self.stop_btn.hide()
        btns.addWidget(self.stop_btn)

        self.countup_btn = QPushButton("正计时")
        self.countup_btn.setObjectName("Ghost")
        self.countup_btn.setCursor(Qt.PointingHandCursor)
        self.countup_btn.clicked.connect(self._on_countup)
        btns.addWidget(self.countup_btn)
        btns.addStretch(1)
        right.addLayout(btns)
        right.addStretch(1)

        row.addLayout(right, 1)
        main.body().addLayout(row)
        self.add(main)

        plans = Card()
        phead = QHBoxLayout()
        phead.addWidget(label("定时番茄", size=15, bold=True))
        phead.addStretch(1)
        self.plans_hint = label("", size=12, color=theme.MUTED)
        phead.addWidget(self.plans_hint)
        add_plan = QPushButton("＋ 新建")
        add_plan.setObjectName("LinkBtn")
        add_plan.setCursor(Qt.PointingHandCursor)
        add_plan.clicked.connect(self._new_plan)
        phead.addWidget(add_plan)
        plans.body().addLayout(phead)
        self.plans_box = QVBoxLayout()
        self.plans_box.setSpacing(2)
        plans.body().addLayout(self.plans_box)
        self.add(plans)

        rec = Card()
        rhead = QHBoxLayout()
        rhead.addWidget(label("今日专注记录", size=15, bold=True))
        rhead.addStretch(1)
        self.rec_count = label("", size=12, color=theme.MUTED)
        rhead.addWidget(self.rec_count)
        rec.body().addLayout(rhead)
        rec.body().addWidget(hline())
        self.rec_list = QVBoxLayout()
        self.rec_list.setSpacing(0)
        rec.body().addLayout(self.rec_list)
        self.empty_lb = label("还没有记录，开始第一个番茄吧", size=12, color=theme.MUTED)
        self.empty_lb.setAlignment(Qt.AlignCenter)
        self.empty_lb.setContentsMargins(0, 22, 0, 22)
        rec.body().addWidget(self.empty_lb)
        self.add(rec)
        self.stretch()

        self._record_sig = None
        self._plan_sig = None
        self.set_mode(0)
        self.update_ui()

    def _add_round(self, work: int = 25, rest: int = 5):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        name = label("", size=12, color=theme.MUTED)
        name.setFixedWidth(48)
        w = _spin(int(work), 1, 300, " 分钟", 92)
        r = _spin(int(rest), 1, 120, " 分钟", 88)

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
        rm.clicked.connect(lambda: (self._remove_round(item), self.update_ui()))
        self.round_rows.append(item)
        self.rounds_layout.addWidget(row)
        self._renumber()

    def _remove_round(self, item: dict):
        if len(self.round_rows) <= 1:
            return
        self.round_rows.remove(item)
        parent = item["widget"].parentWidget()
        self.rounds_layout.removeWidget(item["widget"])
        item["widget"].deleteLater()
        self._renumber()

    def _renumber(self):
        for i, item in enumerate(self.round_rows):
            item["name"].setText(f"第 {i + 1} 轮")

    def _collect_rounds(self) -> list[dict]:
        return [{"work": it["work"].value(), "rest": it["rest"].value()} for it in self.round_rows]

    def set_mode(self, idx: int):
        self.params.setCurrentIndex(idx)
        for i, b in enumerate(self.mode_buttons):
            b.setChecked(i == idx)
        self.update_ui()

    def current_mode(self) -> str:
        return MODES[self.params.currentIndex()]

    def _on_start(self):
        if self.engine.mode != "idle":
            return
        mode = self.current_mode()
        if mode == POMO_CUSTOM:
            rounds = self._collect_rounds()
            self.engine.start_pomodoro(
                mode, rounds[0]["work"], rounds[0]["rest"], rounds=rounds
            )
        elif mode == POMO_CYCLE:
            self.engine.start_pomodoro(
                mode, self.c_work.value(), self.c_rest.value(), cycles=self.c_cycles.value()
            )
        elif mode == POMO_TOTAL_MANUAL:
            self.engine.start_pomodoro(
                mode, self.m_work.value(), self.m_earn.value(),
                total_min=self.m_total.value(),
            )
        else:
            self.engine.start_pomodoro(mode, 25, total_min=self.f_pool.value())
        s = self.engine.store.settings
        if mode == POMO_CUSTOM and self.round_rows:
            s["work_min"] = self.round_rows[0]["work"].value()
            s["rest_min"] = self.round_rows[0]["rest"].value()
        if mode == POMO_TOTAL_MANUAL:
            s["manual_total_min"] = self.m_total.value()
        self.engine.store.touch_settings()
        self.engine.store.save()

    def _on_resume(self):
        e = self.engine
        if e.rest_manual:
            e.resume_work()
        else:
            ok, msg = e.resume_from_rest()
            if not ok:
                e.notice.emit(msg)
        self.update_ui()

    def _on_countup(self):
        if self.engine.mode != "idle":
            return
        self.engine.start_countup()

    def _new_plan(self):
        dlg = PomoPlanDialog(self)
        if dlg.exec_():
            self.engine.store.add_task("pomo_plans", dlg.result_task())
            self._plan_sig = None
            self.update_ui()

    def _edit_plan(self, task: dict):
        dlg = PomoPlanDialog(self, task)
        if dlg.exec_():
            self.engine.store.update_task("pomo_plans", dlg.result_task())
            self._plan_sig = None
            self.update_ui()

    def _copy_plan(self, task: dict):
        dlg = PomoPlanDialog(self, dict(task))
        if dlg.exec_():
            new = dlg.result_task()
            new.pop("id", None)
            self.engine.store.add_task("pomo_plans", new)
            self._plan_sig = None
            self.update_ui()

    def _delete_plan(self, task: dict):
        self.engine.store.delete_task("pomo_plans", task.get("id"))
        self._plan_sig = None
        self.update_ui()

    def _toggle_plan(self, task_id: str, enabled: bool):
        self.engine.store.toggle_task("pomo_plans", task_id, enabled)
        self._plan_sig = None
        self.update_ui()

    @staticmethod
    def _plan_detail(p: dict) -> str:
        kind = p.get("kind") or POMO_CUSTOM
        if kind == POMO_CUSTOM:
            rounds = p.get("rounds") or []
            if rounds:
                seq = " → ".join(f"{int(r.get('work', 25))}/{int(r.get('rest', 5))}" for r in rounds[:4])
                more = "…" if len(rounds) > 4 else ""
                return f"自定义轮次 {len(rounds)} 轮，{seq}{more}（工作/休息，分钟）"
            return f"自定义轮次，工作 {p.get('work_min', 25)} / 休息 {p.get('rest_min', 5)} 分"
        if kind == POMO_CYCLE:
            return (
                f"固定循环 {p.get('cycles', 1)} 轮，工作 {p.get('work_min', 25)} 分"
                f" / 休息 {p.get('rest_min', 5)} 分"
            )
        if kind == POMO_TOTAL_MANUAL:
            total = int(p.get("total_min") or 0)
            tail = f"，总共 {total} 分" if total else ""
            return (
                f"累计手动休息，每工作 {p.get('work_min', 25)} 分，"
                f"攒 {p.get('rest_min', 5)} 分休息额度{tail}"
            )
        return f"累计固定休息，整场共 {p.get('total_min', 60)} 分休息额度"

    def _refresh_plans(self):
        plans = self.engine.store.state.get("pomo_plans", [])
        sig = tuple(
            (p.get("id"), p.get("name"), p["start"], p["end"], p.get("kind"),
             p.get("work_min"), p.get("rest_min"), p.get("cycles"),
             p.get("total_min"), tuple(
                 (r.get("work"), r.get("rest")) for r in (p.get("rounds") or [])
             ), p.get("enabled"), p.get("trigger", "auto"),
             in_window(p["start"], p["end"], p.get("weekdays")))
            for p in plans
        )
        if sig == self._plan_sig:
            return
        self._plan_sig = sig

        while self.plans_box.count():
            item = self.plans_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        if not plans:
            empty = label(
                "还没有定时番茄。新建一个「工作日 09:00—11:00，专注 25 分钟 ×4 轮」，到点自动开始并锁屏。",
                size=12, color=theme.MUTED,
            )
            empty.setContentsMargins(0, 10, 0, 6)
            self.plans_box.addWidget(empty)
            self.plans_hint.setText("")
            return

        self.plans_hint.setText(f"共 {len(plans)} 个")
        for p in plans:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 8, 2, 8)
            lay.setSpacing(10)

            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(p.get("name") or "定时番茄", size=13, bold=True))
            when = f"{p['start']} — {p['end']}，{week_text(p.get('weekdays'))}"
            if p.get("trigger") == "ask":
                when += "，到点提醒我"
            col.addWidget(label(when, size=11, color=theme.MUTED))
            col.addWidget(label(self._plan_detail(p), size=11, color=theme.MUTED))
            lay.addLayout(col, 1)

            sw = Switch(checked=bool(p.get("enabled")))
            sw.toggled.connect(lambda v, tid=p.get("id"): self._toggle_plan(tid, v))
            lay.addWidget(sw)

            if p.get("enabled") and in_window(p["start"], p["end"], p.get("weekdays")):
                run = QPushButton("立即执行")
                run.setObjectName("LinkBtn")
                run.setCursor(Qt.PointingHandCursor)
                run.setStyleSheet(f"color:{theme.GREEN_D};font-weight:600;")
                run.clicked.connect(lambda _, t=p: self._run_plan_now(t))
                lay.addWidget(run)

            for text, slot, color in (
                ("复制", self._copy_plan, theme.MUTED),
                ("编辑", self._edit_plan, theme.GREEN_D),
                ("删除", self._delete_plan, theme.RED),
            ):
                b = QPushButton(text)
                b.setObjectName("LinkBtn")
                b.setCursor(Qt.PointingHandCursor)
                b.setStyleSheet(f"color:{color};")
                b.clicked.connect(lambda _, t=p, fn=slot: fn(t))
                lay.addWidget(b)
            self.plans_box.addWidget(row)
            self.plans_box.addWidget(hline())

    def _run_plan_now(self, task: dict):
        if self.engine.run_plan_now(task):
            self.update_ui()

    def update_ui(self):
        e = self.engine
        plan = e.plan or {}
        kind = plan.get("kind", "")

        if e.mode == "focus":
            rem = e.focus_remaining()
            if kind == "countup":
                self.ring.set_state(0.0, fmt_clock(rem), "正计时中", theme.BLUE, "")
                self.state_lb.setText("正计时进行中，结束按实际时长记录")
            else:
                total = e.focus_total_len() or 1
                progress = 1 - rem / total
                caption, sub = self._caption(kind, plan, e)
                self.ring.set_state(progress, fmt_clock(rem), sub, theme.GREEN, caption)
                self.state_lb.setText("工作阶段，已锁屏，休息时自动放开")
            self.state_lb.show()
            self.start_btn.hide()
            self.resume_btn.hide()
            self.stop_btn.show()
            self.countup_btn.setEnabled(False)
            self._set_mode_enabled(False)
        elif e.mode == "rest":
            if e.rest_manual:
                self.ring.set_state(1.0, "休息", "休息到你自己点继续", theme.BLUE, "不锁屏")
            else:
                rem = e.rest_remaining()
                total = max(1, int(e.rest_total or plan.get("rest", 5) * 60))
                self.ring.set_state(1 - rem / total, fmt_clock(rem), "休息中，不锁屏", theme.BLUE, "")
            self.state_lb.setText("休息阶段不锁屏，到点自动进入下一轮" if not e.rest_manual else "休息好了点「继续工作」")
            self.state_lb.show()
            self.start_btn.hide()
            self.stop_btn.show()
            self.resume_btn.setVisible(True)
            self.resume_btn.setText("继续专注" if not e.rest_manual else "继续工作")
            self.countup_btn.setEnabled(False)
            self._set_mode_enabled(False)
        else:
            minutes = self._preview_minutes()
            self.ring.set_state(0.0, f"{minutes:02d}:00", "准备好了就开始", theme.GREEN, "")
            self.state_lb.hide()
            self.start_btn.show()
            self.start_btn.setText("开始番茄")
            self.start_btn.setEnabled(not e.locked)
            self.resume_btn.hide()
            self.stop_btn.hide()
            self.countup_btn.setEnabled(not e.locked)
            self._set_mode_enabled(not e.locked)

        d = e.store.day()
        self.tile_pomo.set_value(str(int(d.get("pomos", 0))))
        self.tile_focus.set_value(f"{int(d.get('focus_min', 0))} 分")
        self.tile_active.set_value(f"{int(d.get('active', 0)) // 60} 分")

        self._refresh_records()
        self._refresh_plans()
        self._refresh_skip()

    def _refresh_skip(self):
        info = self.engine.skipped_info()
        if not info:
            self.skip_bar.hide()
            return
        refund = int(info.get("refund", 0))
        cost = int(info.get("cost", 0))
        self.skip_text.setText(
            f"「{info.get('name')}」被跳过了，可以接着做完 —— 恢复会退回 {refund} 积分，"
            f"本次实际只扣 {max(0, cost - refund)} 分"
        )
        self.skip_btn.setEnabled(self.engine.mode == "idle" and not self.engine.locked)
        self.skip_bar.show()

    def _on_restore_skip(self):
        self.engine.restore_skipped()
        self.update_ui()

    def _caption(self, kind, plan: dict, e) -> tuple[str, str]:
        if kind in (POMO_CUSTOM, POMO_CYCLE):
            total = len(plan.get("rounds") or []) or plan.get("cycles", 1)
            if total <= 1:
                return "", "工作中"
            cur = min(plan.get("idx", 0) + 1, total)
            return f"第 {cur} / {total} 轮", "工作中"
        if kind in (POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED):
            done = int(e.worked_total // 60)
            pool = e.rest_pool_minutes()
            return f"已工作 {done} 分钟，可休息 {pool} 分钟", "工作中"
        if kind == "countup":
            return "", "正计时中"
        return "", "工作中"

    def _set_mode_enabled(self, ok: bool):
        for b in self.mode_buttons:
            b.setEnabled(ok)
        self.params.setEnabled(ok)

    def _preview_minutes(self) -> int:
        mode = self.current_mode()
        if mode == POMO_CUSTOM:
            return self.round_rows[0]["work"].value() if self.round_rows else 25
        if mode == POMO_CYCLE:
            return self.c_work.value()
        if mode == POMO_TOTAL_MANUAL:
            return self.m_total.value()
        return 25

    def _refresh_records(self):
        records = self.engine.store.state.get("pomodoro_records", [])
        today = datetime.now().strftime("%Y-%m-%d")
        todays = [r for r in records if datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d") == today]
        sig = tuple((r["ts"], r["minutes"]) for r in todays[:8])
        if sig == self._record_sig:
            return
        self._record_sig = sig

        while self.rec_list.count():
            item = self.rec_list.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.empty_lb.setVisible(not todays)
        self.rec_count.setText(f"共 {len(todays)} 个，{sum(r['minutes'] for r in todays)} 分钟" if todays else "")

        for r in todays[:8]:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(2, 9, 2, 9)
            lay.setSpacing(12)
            t = datetime.fromtimestamp(r["ts"]).strftime("%H:%M")
            dot = label("●", size=10, color=theme.GREEN)
            lay.addWidget(dot)
            lay.addWidget(label(t, size=13))
            lay.addWidget(label(f"专注 {r['minutes']} 分钟", size=13, color=theme.MUTED))
            lay.addStretch(1)
            lay.addWidget(label("已完成", size=12, color=theme.GREEN_D, bold=True))
            self.rec_list.addWidget(row)
