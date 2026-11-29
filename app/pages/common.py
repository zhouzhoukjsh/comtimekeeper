# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from .. import theme
from ..store import in_window, task_apps
from ..widgets import Card, Switch, TagLabel, label

WEEK_SHORT = ["一", "二", "三", "四", "五", "六", "日"]


def week_text(weeks: list[int] | None) -> str:
    if not weeks or len(weeks) >= 7:
        return "每天"
    if sorted(weeks) == [0, 1, 2, 3, 4]:
        return "工作日"
    if sorted(weeks) == [5, 6]:
        return "周末"
    return "周" + "、".join(WEEK_SHORT[i] for i in sorted(weeks))


def task_row(task: dict, kind: str, on_toggle, on_edit, on_delete, on_copy=None,
             on_run=None) -> QWidget:
    card = Card(padding=16, spacing=8)
    outer = QHBoxLayout()
    outer.setSpacing(14)

    col = QVBoxLayout()
    col.setSpacing(6)

    top = QHBoxLayout()
    top.setSpacing(8)
    name = label(task.get("name") or "未命名任务", size=15, bold=True)
    top.addWidget(name)

    active = in_window(task["start"], task["end"], task.get("weekdays"))
    if task.get("enabled") and active:
        top.addWidget(TagLabel("生效中", "#0C7F43", "#E4F6EC"))
    elif not task.get("enabled"):
        top.addWidget(TagLabel("已关闭", "#7B8798", "#EEF1F6"))
    top.addStretch(1)
    col.addLayout(top)

    if kind == "supervise":
        if task.get("type") == "total":
            total = int(task.get("total_min", 60))
            desc = ("时段内完全禁止玩机，进入时段立即锁机" if total <= 0
                    else f"时段内累计玩机上限 {total} 分钟，超出后锁机到时段结束")
        else:
            desc = f"连续玩机 {task.get('play_min', 45)} 分钟后，强制锁机 {task.get('rest_min', 5)} 分钟"
    elif kind == "web":
        sites = task.get("domains") or task.get("sites") or []
        if sites:
            top.addWidget(TagLabel(" / ".join(sites[:2]) + ("…" if len(sites) > 2 else ""), "#7A4B00", "#FFF4E0"))
        if task.get("type") == "total":
            total = int(task.get("total_min", 20))
            desc = ("打开这些网站立即锁机" if total <= 0
                    else f"时段内累计浏览上限 {total} 分钟，超出后锁机")
        else:
            desc = f"连续浏览 {task.get('play_min', 10)} 分钟后，强制锁机 {task.get('rest_min', 5)} 分钟"
    elif kind == "app":
        apps = task_apps(task)
        if len(apps) > 1:
            top.addWidget(TagLabel(f"{apps[0]} +{len(apps) - 1} 个", "#0F5BA8", "#EAF2FE"))
        else:
            top.addWidget(TagLabel(apps[0] if apps else "未指定应用", "#0F5BA8", "#EAF2FE"))
        who = "这些应用" if len(apps) > 1 else "这个应用"
        if task.get("type") == "total":
            total = int(task.get("total_min", 30))
            desc = (f"{who}一打开就锁机" if total <= 0
                    else f"时段内累计使用上限 {total} 分钟，超出后锁机到时段结束")
        else:
            desc = f"连续使用 {task.get('play_min', 20)} 分钟后，强制锁机 {task.get('rest_min', 5)} 分钟"
    else:
        desc = "到点后全屏锁机，可用积分跳过"
    col.addWidget(label(desc, size=12, color=theme.MUTED))

    meta = label(
        f"{task['start']} — {task['end']}，{week_text(task.get('weekdays'))}",
        size=12,
        color=theme.MUTED,
    )
    col.addWidget(meta)
    outer.addLayout(col, 1)

    right = QVBoxLayout()
    right.setSpacing(8)
    sw = Switch(checked=bool(task.get("enabled")))
    sw.toggled.connect(lambda v, tid=task.get("id"): on_toggle(tid, v))
    sw_row = QHBoxLayout()
    sw_row.addStretch(1)
    sw_row.addWidget(sw)
    right.addLayout(sw_row)

    btns = QHBoxLayout()
    btns.setSpacing(6)
    if on_run is not None:
        run_btn = QPushButton("立即执行")
        run_btn.setObjectName("LinkBtn")
        run_btn.setCursor(Qt.PointingHandCursor)
        run_btn.setStyleSheet(f"color:{theme.GREEN_D};font-weight:600;")
        run_btn.clicked.connect(lambda _, t=task: on_run(t))
        btns.addWidget(run_btn)
    if on_copy is not None:
        copy_btn = QPushButton("复制")
        copy_btn.setObjectName("LinkBtn")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.clicked.connect(lambda _, t=task: on_copy(t))
        btns.addWidget(copy_btn)
    edit = QPushButton("编辑")
    edit.setObjectName("LinkBtn")
    edit.setCursor(Qt.PointingHandCursor)
    edit.clicked.connect(lambda _, t=task: on_edit(t))
    dele = QPushButton("删除")
    dele.setObjectName("LinkBtn")
    dele.setCursor(Qt.PointingHandCursor)
    dele.setStyleSheet(f"color:{theme.RED};")
    dele.clicked.connect(lambda _, t=task: on_delete(t))
    btns.addStretch(1)
    btns.addWidget(edit)
    btns.addWidget(dele)
    right.addLayout(btns)

    outer.addLayout(right, 0)
    card.body().addLayout(outer)
    return card


def empty_state(text: str) -> QWidget:
    card = Card(padding=30)
    lb = label(text, size=13, color=theme.MUTED)
    lb.setAlignment(Qt.AlignCenter)
    card.add(lb)
    return card
