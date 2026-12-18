# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import subprocess
import sys
import time

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..dialogs import AppPickerDialog
from ..platform_utils import autostart_enabled, set_autostart
from ..store import data_dir, today_key
from ..sync.protocol import SYNC_ITEMS
from ..widgets import Card, InfoDot, Switch, hline, label
from .base import Page


def _field(text: str, widget: QWidget, hint: str = "") -> QWidget:
    wrap = QWidget()
    lay = QHBoxLayout(wrap)
    lay.setContentsMargins(0, 4, 0, 4)
    lay.setSpacing(10)
    lb = label(text, size=13)
    lb.setFixedWidth(120)
    lay.addWidget(lb)
    lay.addWidget(widget)
    if hint:
        lay.addWidget(InfoDot(hint))
    lay.addStretch(1)
    return wrap


class MePage(Page):
    def __init__(self, engine, parent=None):
        super().__init__("我的", "", parent)
        self.engine = engine
        s = engine.store.settings

        prof = Card(padding=22)
        row = QHBoxLayout()
        row.setSpacing(16)

        avatar = QWidget()
        avatar.setFixedSize(62, 62)
        avatar.setStyleSheet(
            f"background:{theme.GREEN_L};border-radius:31px;border:1px solid #CDEBDA;"
        )
        av_lay = QVBoxLayout(avatar)
        av_lay.setContentsMargins(0, 0, 0, 0)
        av = label("自", size=26, bold=True, color=theme.GREEN_D)
        av.setAlignment(Qt.AlignCenter)
        av_lay.addWidget(av)
        row.addWidget(avatar)

        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(label("自律的我", size=17, bold=True))
        self.streak_lb = label("连续打卡 0 天", size=12, color=theme.MUTED)
        col.addWidget(self.streak_lb)
        row.addLayout(col)
        row.addStretch(1)

        pcol = QVBoxLayout()
        pcol.setSpacing(2)
        self.points_lb = label("0", size=26, bold=True, color=theme.ORANGE)
        pcol.addWidget(self.points_lb)
        plabel_row = QHBoxLayout()
        plabel_row.setContentsMargins(0, 0, 0, 0)
        plabel_row.setSpacing(4)
        plabel_row.addWidget(label("积分", size=12, color=theme.MUTED))
        self.points_hint = InfoDot("积分可以用于跳过锁机，跳过一次消耗 10 积分。", size=14)
        plabel_row.addWidget(self.points_hint)
        plabel_row.addStretch(1)
        pcol.addLayout(plabel_row)
        row.addLayout(pcol)

        row.addSpacing(16)
        self.checkin_btn = QPushButton("今日打卡")
        self.checkin_btn.setObjectName("Primary")
        self.checkin_btn.setCursor(Qt.PointingHandCursor)
        self.checkin_btn.setMinimumHeight(40)
        self.checkin_btn.setMinimumWidth(120)
        self.checkin_btn.clicked.connect(self._checkin)
        row.addWidget(self.checkin_btn)

        prof.body().addLayout(row)
        prof.body().addWidget(hline())

        self.add(prof)

        cfg = Card()
        cfg.body().addWidget(label("专注与锁机设置", size=15, bold=True))
        cfg.body().addWidget(hline())

        self.work_spin = QSpinBox()
        self.work_spin.setRange(1, 300)
        self.work_spin.setValue(int(s.get("work_min", 25)))
        self.work_spin.setSuffix(" 分钟")
        self.work_spin.setFixedWidth(120)
        self.work_spin.valueChanged.connect(lambda v: self._set("work_min", v))
        cfg.body().addWidget(_field("默认专注时长", self.work_spin))

        self.rest_spin = QSpinBox()
        self.rest_spin.setRange(1, 60)
        self.rest_spin.setValue(int(s.get("rest_min", 5)))
        self.rest_spin.setSuffix(" 分钟")
        self.rest_spin.setFixedWidth(120)
        self.rest_spin.valueChanged.connect(lambda v: self._set("rest_min", v))
        cfg.body().addWidget(_field("番茄休息时长", self.rest_spin))

        self.skip_spin = QSpinBox()
        self.skip_spin.setRange(0, 999)
        self.skip_spin.setValue(int(s.get("skip_cost", 10)))
        self.skip_spin.setSuffix(" 积分")
        self.skip_spin.setFixedWidth(120)
        self.skip_spin.valueChanged.connect(lambda v: self._set("skip_cost", v))
        cfg.body().addWidget(_field("跳过锁机消耗", self.skip_spin))

        self.idle_spin = QSpinBox()
        self.idle_spin.setRange(60, 3600)
        self.idle_spin.setSingleStep(30)
        self.idle_spin.setValue(int(s.get("idle_sec", 300)))
        self.idle_spin.setSuffix(" 秒")
        self.idle_spin.setFixedWidth(120)
        self.idle_spin.valueChanged.connect(lambda v: self._set("idle_sec", v))
        cfg.body().addWidget(
            _field("空闲多久算离开", self.idle_spin,
                   "键盘和鼠标都超过这个时间没动，才算人离开、停止计时。看视频、看文档不动鼠标不算离开。")
        )

        self.motto_edit = QLineEdit(s.get("motto", ""))
        self.motto_edit.setMaxLength(40)
        self.motto_edit.setMinimumWidth(320)
        self.motto_edit.editingFinished.connect(lambda: self._set("motto", self.motto_edit.text().strip()))
        cfg.body().addWidget(_field("锁机页格言", self.motto_edit, "显示在全屏锁机页上"))

        self.goal_edit = QLineEdit(s.get("goal", ""))
        self.goal_edit.setMaxLength(30)
        self.goal_edit.setMinimumWidth(320)
        self.goal_edit.editingFinished.connect(lambda: self._set("goal", self.goal_edit.text().strip()))
        cfg.body().addWidget(_field("今日目标", self.goal_edit))

        auto_row = QWidget()
        arl = QHBoxLayout(auto_row)
        arl.setContentsMargins(0, 4, 0, 4)
        arl.setSpacing(10)
        alb = label("开机自启", size=13)
        alb.setFixedWidth(120)
        arl.addWidget(alb)
        self.auto_switch = Switch(checked=autostart_enabled())
        self.auto_switch.toggled.connect(self._toggle_autostart)
        arl.addWidget(self.auto_switch)
        self.auto_hint = InfoDot(
            "开启后开机自动运行并直接收进托盘，不打断你。"
        )
        arl.addWidget(self.auto_hint)
        arl.addStretch(1)
        cfg.body().addWidget(auto_row)

        wl = Card()
        whead = QHBoxLayout()
        whead.addWidget(label("锁机白名单", size=15, bold=True))
        whead.addWidget(InfoDot(
            "锁机期间这些应用仍然能正常使用，切到其他应用会被立刻盖住。"
            "系统核心程序（桌面、任务栏、输入法等）已自动放行，不在下面列出。"
        ))
        whead.addStretch(1)
        self.wl_hint = label("", size=12, color=theme.MUTED)
        whead.addWidget(self.wl_hint)
        wl.body().addLayout(whead)
        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.wl_input = QLineEdit()
        self.wl_input.setPlaceholderText("输入应用名，比如 Code、Chrome、微信")
        self.wl_input.setMinimumWidth(300)
        self.wl_input.returnPressed.connect(self._add_whitelist)
        add_row.addWidget(self.wl_input)
        add_btn = QPushButton("添加")
        add_btn.setObjectName("Ghost")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._add_whitelist)
        add_row.addWidget(add_btn)

        pick_btn = QPushButton("选取程序")
        pick_btn.setObjectName("Ghost")
        pick_btn.setCursor(Qt.PointingHandCursor)
        pick_btn.clicked.connect(self._pick_whitelist)
        add_row.addWidget(pick_btn)
        add_row.addStretch(1)
        wl.body().addLayout(add_row)

        self.wl_box = QVBoxLayout()
        self.wl_box.setSpacing(0)
        wl.body().addLayout(self.wl_box)
        self.wl_empty = label("白名单为空，锁机时所有应用都会被挡住", size=12, color=theme.MUTED)
        self.wl_empty.setContentsMargins(0, 10, 0, 6)
        wl.body().addWidget(self.wl_empty)
        self.add(wl)

        web = Card()
        wh = QHBoxLayout()
        wh.addWidget(label("网页白名单", size=15, bold=True))
        wh.addWidget(InfoDot(
            "填主域名（比如 bilibili.com）。有内容时锁机不会拦浏览器，"
            "但只要当前标签页不在名单里、超过下面设定的秒数，锁屏就会盖回来；"
            "再打开名单里的网站才会重新放行。"
        ))
        wh.addStretch(1)
        self.web_hint = label("", size=12, color=theme.MUTED)
        wh.addWidget(self.web_hint)
        web.body().addLayout(wh)
        wrow = QHBoxLayout()
        wrow.setSpacing(8)
        self.web_input = QLineEdit()
        self.web_input.setPlaceholderText("填域名或站名，如 bilibili.com、知乎")
        self.web_input.setMinimumWidth(300)
        self.web_input.returnPressed.connect(self._add_web_whitelist)
        wrow.addWidget(self.web_input)
        web_add = QPushButton("添加")
        web_add.setObjectName("Ghost")
        web_add.setCursor(Qt.PointingHandCursor)
        web_add.clicked.connect(self._add_web_whitelist)
        wrow.addWidget(web_add)
        wrow.addStretch(1)
        web.body().addLayout(wrow)

        self.web_box = QVBoxLayout()
        self.web_box.setSpacing(0)
        web.body().addLayout(self.web_box)
        self.web_empty = label("名单为空，锁机时浏览器和其他程序一样会被挡住", size=12, color=theme.MUTED)
        self.web_empty.setContentsMargins(0, 8, 0, 6)
        web.body().addWidget(self.web_empty)

        grow = QHBoxLayout()
        grow.setSpacing(8)
        self.grace_spin = QSpinBox()
        self.grace_spin.setRange(1, 300)
        self.grace_spin.setValue(int(self.engine.store.settings.get("web_grace_sec", 15)))
        self.grace_spin.setSuffix(" 秒")
        self.grace_spin.setFixedWidth(96)
        self.grace_spin.valueChanged.connect(self._save_grace)
        grow.addWidget(label("名单外的网页超过", size=13, color=theme.MUTED))
        grow.addWidget(self.grace_spin)
        grow.addWidget(label("没回到名单里，就盖回锁屏", size=13, color=theme.MUTED))
        grow.addStretch(1)
        web.body().addLayout(grow)

        self.add(web)
        self.add(cfg)

        sup = Card()
        sh = QHBoxLayout()
        sh.addWidget(label("时间控制白名单", size=15, bold=True))
        sh.addWidget(InfoDot(
            "用这些应用 / 网站的时间不算进任何时间控制。和上面的锁机白名单互相独立："
            "那边管「锁机时放不放行」，这边只管「时间控制计不计时」。"
        ))
        sh.addStretch(1)
        self.sup_hint = label("", size=12, color=theme.MUTED)
        sh.addWidget(self.sup_hint)
        sh.addSpacing(10)
        sync_btn = QPushButton("同步锁机白名单")
        sync_btn.setObjectName("Ghost")
        sync_btn.setCursor(Qt.PointingHandCursor)
        sync_btn.clicked.connect(self._sync_supervise_from_lock)
        sh.addWidget(sync_btn)
        sup.body().addLayout(sh)
        srow = QHBoxLayout()
        srow.setSpacing(8)
        self.sup_input = QLineEdit()
        self.sup_input.setPlaceholderText("输入应用名，比如 Code、微信")
        self.sup_input.setMinimumWidth(300)
        self.sup_input.returnPressed.connect(self._add_supervise_app)
        srow.addWidget(self.sup_input)
        sup_add = QPushButton("添加")
        sup_add.setObjectName("Ghost")
        sup_add.setCursor(Qt.PointingHandCursor)
        sup_add.clicked.connect(self._add_supervise_app)
        srow.addWidget(sup_add)
        sup_pick = QPushButton("选取程序")
        sup_pick.setObjectName("Ghost")
        sup_pick.setCursor(Qt.PointingHandCursor)
        sup_pick.clicked.connect(self._pick_supervise_app)
        srow.addWidget(sup_pick)
        srow.addStretch(1)
        sup.body().addLayout(srow)

        self.sup_box = QVBoxLayout()
        self.sup_box.setSpacing(0)
        sup.body().addLayout(self.sup_box)
        self.sup_empty = label("名单为空，所有应用的用时都计入时间控制", size=12, color=theme.MUTED)
        self.sup_empty.setContentsMargins(0, 10, 0, 6)
        sup.body().addWidget(self.sup_empty)

        sup.body().addWidget(hline())
        sup.body().addWidget(label("时间控制网页白名单", size=13, bold=True))
        wrow2 = QHBoxLayout()
        wrow2.setSpacing(8)
        self.sup_web_input = QLineEdit()
        self.sup_web_input.setPlaceholderText("填域名或站名，如 bilibili.com、知乎")
        self.sup_web_input.setMinimumWidth(300)
        self.sup_web_input.returnPressed.connect(self._add_supervise_web)
        wrow2.addWidget(self.sup_web_input)
        sup_web_add = QPushButton("添加")
        sup_web_add.setObjectName("Ghost")
        sup_web_add.setCursor(Qt.PointingHandCursor)
        sup_web_add.clicked.connect(self._add_supervise_web)
        wrow2.addWidget(sup_web_add)
        wrow2.addStretch(1)
        sup.body().addLayout(wrow2)

        self.sup_web_box = QVBoxLayout()
        self.sup_web_box.setSpacing(0)
        sup.body().addLayout(self.sup_web_box)
        self.sup_web_empty = label("名单为空，所有网站的用时都计入网页时间控制", size=12, color=theme.MUTED)
        self.sup_web_empty.setContentsMargins(0, 8, 0, 6)
        sup.body().addWidget(self.sup_web_empty)
        self.add(sup)

        data = Card()
        dhead = QHBoxLayout()
        dhead.addWidget(label("数据与程序", size=15, bold=True))
        dhead.addWidget(InfoDot(
            "关闭主窗口即退出程序，不会在后台常驻。锁机期间如需应急退出，按 Ctrl+Alt+Shift+Q。"
        ))
        dhead.addStretch(1)
        data.body().addLayout(dhead)
        data.body().addWidget(hline())
        path = str(data_dir())
        self.path_lb = label(path, size=12, color=theme.MUTED)
        data.body().addWidget(_field("数据目录", self.path_lb))

        btns = QHBoxLayout()
        btns.setSpacing(10)
        open_btn = QPushButton("打开数据目录")
        open_btn.setObjectName("Ghost")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.clicked.connect(self._open_dir)
        btns.addWidget(open_btn)

        about_btn = QPushButton("关于")
        about_btn.setObjectName("Ghost")
        about_btn.setCursor(Qt.PointingHandCursor)
        about_btn.clicked.connect(self._show_about)
        btns.addWidget(about_btn)
        btns.addStretch(1)
        data.body().addLayout(btns)
        self._build_sync_card()
        self.add(data)
        self.stretch()
        self.update_ui()

    def _set(self, key: str, value):
        self.engine.store.settings[key] = value
        self.engine.store.touch_settings()
        self.engine.store.save()

    def _apply_switch(self, on: bool):
        self.auto_switch.blockSignals(True)
        self.auto_switch.setChecked(on)
        self.auto_switch.set_offset(1.0 if on else 0.0)
        self.auto_switch.blockSignals(False)

    def _toggle_autostart(self, on: bool):
        if set_autostart(on):
            self._apply_switch(on)
            self.auto_hint.setToolTip(
                "已开启：开机后自动运行并收进托盘" if on else "已关闭：开机不会自动运行"
            )
        else:
            self._apply_switch(not on)
            self.auto_hint.setToolTip("设置失败，可能没有写入权限")

    def _add_whitelist(self):
        name = self.wl_input.text().strip()
        if not name:
            return
        wl = self.engine.store.settings.setdefault("whitelist", [])
        if name not in wl:
            wl.append(name)
            self.engine.store.save()
        self.wl_input.clear()
        self._wl_sig = None
        self._refresh_whitelist()

    def _pick_whitelist(self):
        dlg = AppPickerDialog(
            self, multi=True, existing=self.engine.store.settings.get("whitelist", [])
        )
        if dlg.exec_():
            wl = self.engine.store.settings.setdefault("whitelist", [])
            for name in dlg.result_apps:
                if name not in wl:
                    wl.append(name)
            self.engine.store.save()
            self._wl_sig = None
            self._refresh_whitelist()

    def _add_web_whitelist(self):
        from ..platform_utils import normalize_domain

        raw = self.web_input.text().strip()
        if not raw:
            return
        domain = normalize_domain(raw)
        if not domain:
            return
        self.engine.add_web_whitelist(domain)
        self.web_input.clear()
        self._web_sig = None
        self._refresh_web_whitelist()

    def _remove_web_whitelist(self, domain: str):
        self.engine.remove_web_whitelist(domain)
        self._web_sig = None
        self._refresh_web_whitelist()

    def _save_grace(self, value: int):
        self.engine.store.settings["web_grace_sec"] = int(value)
        self.engine.store.save()

    def _add_supervise_app(self):
        name = self.sup_input.text().strip()
        if not name:
            return
        self.engine.add_supervise_whitelist(name)
        self.sup_input.clear()
        self._sup_sig = None
        self._refresh_supervise()

    def _pick_supervise_app(self):
        dlg = AppPickerDialog(self, multi=True, existing=self.engine.supervise_whitelist())
        if dlg.exec_():
            for name in dlg.result_apps:
                self.engine.add_supervise_whitelist(name)
            self._sup_sig = None
            self._refresh_supervise()

    def _remove_supervise_app(self, name: str):
        self.engine.remove_supervise_whitelist(name)
        self._sup_sig = None
        self._refresh_supervise()

    def _add_supervise_web(self):
        raw = self.sup_web_input.text().strip()
        if not raw:
            return
        self.engine.add_supervise_web_whitelist(raw)
        self.sup_web_input.clear()
        self._sup_web_sig = None
        self._refresh_supervise()

    def _remove_supervise_web(self, domain: str):
        self.engine.remove_supervise_web_whitelist(domain)
        self._sup_web_sig = None
        self._refresh_supervise()

    def _sync_supervise_from_lock(self):
        apps, sites = self.engine.sync_supervise_whitelist()
        self._sup_sig = None
        self._sup_web_sig = None
        if apps or sites:
            self._sync_note = f"已同步 {apps} 个应用、{sites} 个网站"
        else:
            self._sync_note = "锁机白名单里没有新的项可同步"
        self._sync_note_until = time.time() + 4.0
        self._refresh_supervise()

    def _refresh_supervise(self):
        apps = self.engine.supervise_whitelist()
        domains = self.engine.supervise_web_whitelist()

        sig = tuple(apps)
        if sig != getattr(self, "_sup_sig", None):
            self._sup_sig = sig
            while self.sup_box.count():
                item = self.sup_box.takeAt(0)
                w = item.widget()
                if w:
                    w.setParent(None)
                    w.deleteLater()
            self.sup_empty.setVisible(not apps)
            for name in apps:
                self.sup_box.addWidget(
                    self._kv_row(name, theme.BLUE, lambda _, n=name: self._remove_supervise_app(n))
                )
                self.sup_box.addWidget(hline())

        sig2 = tuple(domains)
        if sig2 != getattr(self, "_sup_web_sig", None):
            self._sup_web_sig = sig2
            while self.sup_web_box.count():
                item = self.sup_web_box.takeAt(0)
                w = item.widget()
                if w:
                    w.setParent(None)
                    w.deleteLater()
            self.sup_web_empty.setVisible(not domains)
            for domain in domains:
                self.sup_web_box.addWidget(
                    self._kv_row(domain, theme.ORANGE, lambda _, d=domain: self._remove_supervise_web(d))
                )
                self.sup_web_box.addWidget(hline())

        if time.time() < getattr(self, "_sync_note_until", 0.0):
            self.sup_hint.setText(self._sync_note)
        else:
            self.sup_hint.setText(
                f"{len(apps)} 个应用 / {len(domains)} 个网站不计时间控制" if (apps or domains) else ""
            )

    def _kv_row(self, text: str, color: str, on_remove) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 7, 2, 7)
        lay.setSpacing(8)
        dot = QLabel("●")
        dot.setStyleSheet(f"color:{color};font-size:9px;")
        lay.addWidget(dot)
        lay.addWidget(label(text, size=13))
        lay.addStretch(1)
        rm = QPushButton("移出")
        rm.setObjectName("LinkBtn")
        rm.setCursor(Qt.PointingHandCursor)
        rm.setStyleSheet(f"color:{theme.RED};")
        rm.clicked.connect(on_remove)
        lay.addWidget(rm)
        return row

    def _refresh_web_whitelist(self):
        wl = self.engine.store.settings.get("web_whitelist", []) or []
        sig = tuple(wl)
        if sig == getattr(self, "_web_sig", None):
            return
        self._web_sig = sig

        while self.web_box.count():
            item = self.web_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.web_empty.setVisible(not wl)
        self.web_hint.setText(f"已放行 {len(wl)} 个网站" if wl else "")
        for domain in wl:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 7, 2, 7)
            lay.setSpacing(8)
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{theme.BLUE};font-size:9px;")
            lay.addWidget(dot)
            lay.addWidget(label(domain, size=13))
            aliases = self.engine.aliases_for(domain)
            if aliases:
                lay.addWidget(label("认作 " + " / ".join(aliases[:2]), size=11, color=theme.MUTED))
            lay.addStretch(1)
            rm = QPushButton("移出")
            rm.setObjectName("LinkBtn")
            rm.setCursor(Qt.PointingHandCursor)
            rm.setStyleSheet(f"color:{theme.RED};")
            rm.clicked.connect(lambda _, d=domain: self._remove_web_whitelist(d))
            lay.addWidget(rm)
            self.web_box.addWidget(row)
            self.web_box.addWidget(hline())

    def _remove_whitelist(self, name: str):
        wl = self.engine.store.settings.get("whitelist", [])
        if name in wl:
            wl.remove(name)
            self.engine.store.save()
        self._wl_sig = None
        self._refresh_whitelist()

    def _refresh_whitelist(self):
        wl = self.engine.store.settings.get("whitelist", [])
        sig = tuple(wl)
        if sig == getattr(self, "_wl_sig", None):
            return
        self._wl_sig = sig

        while self.wl_box.count():
            item = self.wl_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.wl_empty.setVisible(not wl)
        self.wl_hint.setText(f"已放行 {len(wl)} 个应用" if wl else "")
        for name in wl:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 7, 2, 7)
            lay.setSpacing(8)
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{theme.GREEN};font-size:9px;")
            lay.addWidget(dot)
            lay.addWidget(label(name, size=13))
            lay.addStretch(1)
            rm = QPushButton("移出")
            rm.setObjectName("LinkBtn")
            rm.setCursor(Qt.PointingHandCursor)
            rm.setStyleSheet(f"color:{theme.RED};")
            rm.clicked.connect(lambda _, n=name: self._remove_whitelist(n))
            lay.addWidget(rm)
            self.wl_box.addWidget(row)
            self.wl_box.addWidget(hline())

    def _checkin(self):
        ok, gain = self.engine.store.checkin()
        if ok:
            self.checkin_btn.setText(f"已打卡 +{gain}")
            self.checkin_btn.setEnabled(False)
        else:
            self.checkin_btn.setText("今天已打卡")
            self.checkin_btn.setEnabled(False)
        self.update_ui()

    def _build_sync_card(self):
        card = Card()
        head = QHBoxLayout()
        head.addWidget(label("局域网同步", size=15, bold=True))
        head.addWidget(InfoDot(
            "同一局域网里的设备会出现在下面。第一次连接需要对方点确认，之后自动连接。"
            "同步是双向合并：两边都改过的内容取最后修改的那一份，两边最终一致，不会来回覆盖。"
            "程序白名单和应用时间控制只在本机生效，不同系统的应用名对不上，不参与同步。"
        ))
        head.addStretch(1)
        self.sync_sw = Switch(checked=False)
        self.sync_sw.toggled.connect(self._toggle_sync)
        head.addWidget(self.sync_sw)
        card.body().addLayout(head)
        card.body().addWidget(hline())

        self.sync_empty = label(
            "打开开关后，同一局域网里的设备会出现在这里", size=12, color=theme.MUTED
        )
        card.body().addWidget(self.sync_empty)

        self.dev_box = QVBoxLayout()
        self.dev_box.setSpacing(0)
        card.body().addLayout(self.dev_box)

        card.body().addWidget(hline())
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(label("同步内容", size=13, color=theme.MUTED))
        self.item_checks: dict[str, QCheckBox] = {}
        for key, text in SYNC_ITEMS.items():
            cb = QCheckBox(text)
            cb.setCursor(Qt.PointingHandCursor)
            cb.toggled.connect(self._save_sync_items)
            self.item_checks[key] = cb
            row.addWidget(cb)
        row.addStretch(1)
        card.body().addLayout(row)

        arow = QHBoxLayout()
        arow.addWidget(label("自动同步", size=13, color=theme.MUTED))
        arow.addWidget(InfoDot("配对过的设备在线时，每 5 分钟自动同步一次。"))
        arow.addStretch(1)
        self.auto_sw = Switch(checked=True)
        self.auto_sw.toggled.connect(self._save_sync_auto)
        arow.addWidget(self.auto_sw)
        card.body().addLayout(arow)

        self.add(card)
        self._sync = None

    def set_sync(self, manager):
        self._sync = manager
        manager.devices_changed.connect(self._refresh_devices)
        manager.sync_done.connect(self._on_sync_done)

        items = manager.store.settings.get("sync_items") or []
        self.sync_sw.blockSignals(True)
        self.sync_sw.setChecked(manager.enabled())
        self.sync_sw.blockSignals(False)
        for key, cb in self.item_checks.items():
            cb.blockSignals(True)
            cb.setChecked(key in items)
            cb.blockSignals(False)
        self.auto_sw.blockSignals(True)
        self.auto_sw.setChecked(bool(manager.store.settings.get("sync_auto")))
        self.auto_sw.blockSignals(False)
        if manager.enabled():
            manager.start()

    def _toggle_sync(self, on: bool):
        self.engine.store.settings["sync_enabled"] = bool(on)
        self.engine.store.save()
        if self._sync is None:
            return
        if on:
            self._sync.start()
        else:
            self._sync.stop()
            self._refresh_devices([])

    def _save_sync_items(self):
        if self._sync is None:
            return
        picked = [k for k, cb in self.item_checks.items() if cb.isChecked()]
        self.engine.store.settings["sync_items"] = picked
        self.engine.store.save()

    def _save_sync_auto(self, on: bool):
        self.engine.store.settings["sync_auto"] = bool(on)
        self.engine.store.save()
        if self._sync is not None:
            self._sync.restart()

    def _refresh_devices(self, rows: list):
        while self.dev_box.count():
            item = self.dev_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.sync_empty.setVisible(not rows)
        for d in rows:
            self.dev_box.addWidget(self._device_row(d))

    def _device_row(self, d: dict) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 8, 2, 8)
        lay.setSpacing(8)

        dot = QLabel("●")
        dot.setStyleSheet(
            f"color:{theme.GREEN if d.get('trusted') else theme.LINE};font-size:9px;"
        )
        lay.addWidget(dot)
        lay.addWidget(label(d.get("name") or "未知设备", size=13))

        meta = d.get("ip") or ""
        if d.get("ver"):
            meta = f"{meta}　版本 {d['ver']}" if meta else f"版本 {d['ver']}"
        if d.get("offline"):
            meta = "已配对，当前不在线"
        if meta:
            lay.addWidget(label(meta, size=11, color=theme.MUTED))
        lay.addStretch(1)

        did = d.get("id", "")
        if d.get("trusted"):
            btn = QPushButton("同步")
            btn.setObjectName("LinkBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(f"color:{theme.GREEN_D};font-weight:600;")
            btn.clicked.connect(lambda _, i=did: self._sync_now(i))
            if d.get("offline"):
                btn.setVisible(False)
            lay.addWidget(btn)

            off = QPushButton("解除")
            off.setObjectName("LinkBtn")
            off.setCursor(Qt.PointingHandCursor)
            off.setStyleSheet(f"color:{theme.RED};")
            off.clicked.connect(lambda _, i=did: self._unpair(i))
            lay.addWidget(off)
        else:
            btn = QPushButton("配对")
            btn.setObjectName("LinkBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(f"color:{theme.GREEN_D};font-weight:600;")
            btn.clicked.connect(lambda _, i=did: self._pair(i))
            lay.addWidget(btn)
        return w

    def _pair(self, device_id: str):
        if self._sync is not None:
            self._sync.pair(device_id)
            self.engine.notice.emit("已发出配对请求，等对方确认")

    def _sync_now(self, device_id: str):
        if self._sync is not None:
            self._sync.sync_now(device_id)
            self.engine.notice.emit("正在同步…")

    def _unpair(self, device_id: str):
        if self._sync is not None:
            self._sync.unpair(device_id)
            self.engine.notice.emit("已解除配对")

    def _on_sync_done(self, device_id: str, ok: bool, msg: str):
        self.engine.notice.emit(msg)

    def _show_about(self):
        from ..dialogs import AboutDialog

        AboutDialog(self).exec_()

    def _open_dir(self):
        path = str(data_dir())
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", path])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            pass

    def update_ui(self):
        p = self.engine.store.profile
        self.points_lb.setText(str(int(p.get("points", 0))))
        self.streak_lb.setText(f"连续打卡 {int(p.get('streak', 0))} 天")
        checked = p.get("last_checkin") == today_key()
        self.checkin_btn.setEnabled(not checked)
        if checked:
            self.checkin_btn.setText("今天已打卡")
            self.checkin_btn.setObjectName("Ghost")
        else:
            self.checkin_btn.setText("今日打卡")
            self.checkin_btn.setObjectName("Primary")
        self.checkin_btn.setStyleSheet("")
        cost = int(self.engine.store.settings.get("skip_cost", 10))
        self.points_hint.setToolTip(f"积分可以用于跳过锁机，跳过一次消耗 {cost} 积分。")
        now = time.time()
        if now - getattr(self, "_auto_checked", 0.0) > 5.0:
            self._auto_checked = now
            actual = autostart_enabled()
            if self.auto_switch.isChecked() != actual:
                self._apply_switch(actual)
        self._refresh_supervise()
        self._refresh_whitelist()
        self._refresh_web_whitelist()
