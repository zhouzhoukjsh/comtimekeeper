# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from datetime import date, datetime, timedelta

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from .. import theme
from ..platform_utils import friendly_app_name
from ..store import today_key
from ..widgets import BarChart, Card, StatTile, hline, label
from .base import Page

PALETTE = ["#16A05A", "#3EAE7A", "#5BC08E", "#79CEA1", "#96DBB5", "#2468E8", "#5B8DEF", "#8A5CF6", "#F59A18"]
LOCK_COLOR = "#C0392B"
IDLE_COLOR = "#D8DFE8"


def app_color(name: str) -> str:
    if not name:
        return IDLE_COLOR
    h = 0
    for ch in name:
        h = (h * 131 + ord(ch)) % 9973
    return PALETTE[h % len(PALETTE)]


class AppBar(QWidget):

    def __init__(self, name: str, seconds: int, ratio: float, color: str = theme.GREEN, parent=None):
        super().__init__(parent)
        self.name = name
        self.seconds = seconds
        self.ratio = max(0.02, min(1.0, ratio))
        self.color = color
        self.setFixedHeight(38)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        bar_h = 22
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, (self.height() - bar_h) / 2, w, bar_h), 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F2F5F9"))
        p.drawPath(path)

        fill = QPainterPath()
        fill.addRoundedRect(QRectF(0, (self.height() - bar_h) / 2, max(4.0, w * self.ratio), bar_h), 6, 6)
        c = QColor(self.color)
        c.setAlpha(52)
        p.setBrush(c)
        p.drawPath(fill)

        f = theme.ui_font()
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.INK))
        p.drawText(QRectF(12, 0, w - 120, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.name)

        p.setPen(QColor(theme.MUTED))
        mins = self.seconds // 60
        txt = f"{mins} 分钟" if mins else f"{self.seconds} 秒"
        p.drawText(QRectF(w - 110, 0, 98, self.height()), Qt.AlignVCenter | Qt.AlignRight, txt)


class TimelineBar(QWidget):

    H = 108
    IDLE_TRACK_Y = 22
    BAR_Y, BAR_H = 30, 26
    LOCK_TRACK_Y = 64
    SCALE_Y = 88
    TRACK_IDLE_COLOR = "#8496AB"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.H)
        self.segments: list = []
        self.day = today_key()

    def set_segments(self, segments: list, day: str):
        self.segments = segments
        self.day = day
        self.update()

    def _draw_track(self, p: QPainter, spans: list, y: int, color: str,
                    base_w: float, text: str, text_above: bool):
        spans = [(x1, x2) for x1, x2 in spans if x2 - x1 >= 1.0]
        if not spans:
            return
        widest = max(range(len(spans)), key=lambda i: spans[i][1] - spans[i][0])

        f = theme.ui_font()
        f.setPixelSize(12)
        p.setFont(f)
        last_right = -1e9
        for i, (x1, x2) in enumerate(spans):
            tip = y + 6 if text_above else y - 6
            p.setPen(QPen(QColor(color), 3, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(int(x1), y, int(max(x1 + 1, x2)), y)
            p.setPen(QPen(QColor(color), 1.4))
            p.drawLine(int(x1), y, int(x1), tip)
            p.drawLine(int(x2), y, int(x2), tip)

            if i != widest and x2 - x1 < 34:
                continue
            cx = (x1 + x2) / 2
            rect = QRectF(cx - 26, y - 17 if text_above else y + 4, 52, 15)
            if rect.left() < 2:
                rect.moveLeft(2)
            if rect.right() > base_w:
                rect.moveRight(base_w)
            if rect.left() < last_right + 4:
                continue
            last_right = rect.right()
            p.setPen(QColor(color))
            p.drawText(rect, Qt.AlignCenter, text)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        bar_y, bar_h = self.BAR_Y, self.BAR_H
        base_w = max(10, w - 2)
        start_of_day = datetime.strptime(self.day, "%Y-%m-%d").timestamp()
        end_of_day = start_of_day + 86400

        def span_x(s, e):
            s = max(s, start_of_day)
            e = min(e, end_of_day)
            if e <= s:
                return None
            return ((s - start_of_day) / 86400 * base_w + 1,
                    (e - start_of_day) / 86400 * base_w + 1)

        idle_spans, lock_spans = [], []
        for seg in self.segments:
            s, e, kind, name = seg[0], seg[1], seg[2], seg[3]
            xs = span_x(s, e)
            if xs is None:
                continue
            if kind == "idle":
                idle_spans.append(xs)
            elif kind == "lock":
                lock_spans.append(xs)

        self._draw_track(p, idle_spans, self.IDLE_TRACK_Y, self.TRACK_IDLE_COLOR,
                          base_w, "离开", text_above=True)
        self._draw_track(p, lock_spans, self.LOCK_TRACK_Y, LOCK_COLOR,
                          base_w, "锁机", text_above=False)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F1F4F9"))
        p.drawRoundedRect(QRectF(1, bar_y, base_w, bar_h), 7, 7)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(1, bar_y, base_w, bar_h), 7, 7)
        p.setClipPath(clip)
        for seg in self.segments:
            s, e, kind, name = seg[0], seg[1], seg[2], seg[3]
            app = seg[4] if len(seg) > 4 else ""
            xs = span_x(s, e)
            if xs is None:
                continue
            x1, x2 = xs
            who = app or (name if kind == "app" else "")
            p.setBrush(QColor(app_color(who)))
            p.drawRect(QRectF(x1, bar_y, max(1.2, x2 - x1), bar_h))
        p.setClipping(False)

        p.setPen(QColor("#E2E8F0"))
        f = theme.ui_font()
        f.setPixelSize(10)
        for hour in range(0, 25, 6):
            x = hour / 24 * base_w + 1
            p.drawLine(int(x), self.SCALE_Y, int(x), self.SCALE_Y + 4)
        p.setPen(QColor(theme.MUTED))
        p.setFont(f)
        for hour in range(0, 25, 6):
            x = hour / 24 * base_w + 1
            align = Qt.AlignLeft if hour == 0 else (Qt.AlignRight if hour == 24 else Qt.AlignHCenter)
            p.drawText(QRectF(x - 26, self.SCALE_Y + 6, 52, 16), align | Qt.AlignVCenter, f"{hour:02d}:00")

        if self.day == today_key():
            now = datetime.now()
            nx = (now.hour * 3600 + now.minute * 60 + now.second) / 86400 * base_w + 1
            p.setPen(QColor(theme.INK))
            p.drawLine(int(nx), bar_y - 4, int(nx), bar_y + bar_h)


class SegRow(QWidget):
    def __init__(self, s: int, e: int, kind: str, name: str, parent=None):
        super().__init__(parent)
        self.setFixedHeight(40)
        self.s, self.e, self.kind, self.name = s, e, kind, name

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        color = (LOCK_COLOR if self.kind == "lock"
                 else (TimelineBar.TRACK_IDLE_COLOR if self.kind == "idle" else app_color(self.name)))

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(0, h / 2 - 5, 4, 10), 2, 2)

        f = theme.ui_font()
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        t1 = datetime.fromtimestamp(self.s).strftime("%H:%M")
        t2 = datetime.fromtimestamp(self.e).strftime("%H:%M")
        p.drawText(QRectF(14, 0, 105, h), Qt.AlignVCenter | Qt.AlignLeft, f"{t1} - {t2}")

        bold = QFont(f)
        bold.setBold(True)
        p.setFont(bold)
        p.setPen(QColor(LOCK_COLOR if self.kind == "lock" else theme.INK))
        if self.kind == "lock":
            title = f"锁机，{self.name}" if self.name else "锁机中"
        elif self.kind == "idle":
            title = "离开"
        else:
            title = friendly_app_name(self.name)
        p.drawText(QRectF(126, 0, max(60, w - 260), h), Qt.AlignVCenter | Qt.AlignLeft, title)

        p.setPen(QColor(theme.MUTED))
        p.setFont(f)
        dur = max(0, self.e - self.s)
        if dur >= 3600:
            txt = f"{dur // 3600} 小时 {dur % 3600 // 60} 分"
        elif dur >= 60:
            txt = f"{dur // 60} 分" if dur % 60 == 0 else f"{dur // 60} 分 {dur % 60} 秒"
        else:
            txt = f"{dur} 秒"
        p.drawText(QRectF(w - 120, 0, 112, h), Qt.AlignVCenter | Qt.AlignRight, txt)


class LegendDot(QWidget):
    def __init__(self, color: str, text: str, parent=None):
        super().__init__(parent)
        self.color = color
        self.text = text
        self.setFixedSize(76, 20)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(QRectF(2, 6, 8, 8), 4, 4)
        f = theme.ui_font()
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(16, 0, self.width() - 16, 20), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class StatsPage(Page):
    def __init__(self, engine, parent=None):
        super().__init__("统计", "看看时间都花在哪儿了", parent)
        self.engine = engine
        self.view_day = date.today()

        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.tab_buttons: list[QPushButton] = []
        for i, text in enumerate(("数据概览", "时间轴")):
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
        self.stack.addWidget(self._build_overview())
        self.stack.addWidget(self._build_timeline())
        self.add(self.stack)
        self.stretch()

        self._sig = None
        self._tl_sig = None
        self.update_ui()

    def _build_overview(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.t_active = StatTile("今日用机", "0 分", accent=theme.GREEN)
        self.t_avg = StatTile("近 7 天日均", "0 分", accent=theme.BLUE)
        self.t_locks = StatTile("今日锁机", "0 次", accent=theme.ORANGE)
        self.t_pomos = StatTile("今日番茄", "0 个", accent="#8A5CF6")
        for t in (self.t_active, self.t_avg, self.t_locks, self.t_pomos):
            tiles.addWidget(t)
        lay.addLayout(tiles)

        week = Card()
        head = QHBoxLayout()
        head.addWidget(label("近 7 天用机时长", size=15, bold=True))
        head.addStretch(1)
        self.week_hint = label("", size=12, color=theme.MUTED)
        head.addWidget(self.week_hint)
        week.body().addLayout(head)
        self.chart = BarChart(height=160)
        week.body().addWidget(self.chart)
        lay.addWidget(week)

        apps = Card()
        ahead = QHBoxLayout()
        ahead.addWidget(label("今日应用排行", size=15, bold=True))
        ahead.addStretch(1)
        self.apps_hint = label("", size=12, color=theme.MUTED)
        ahead.addWidget(self.apps_hint)
        apps.body().addLayout(ahead)
        apps.body().addWidget(hline())
        self.apps_box = QVBoxLayout()
        self.apps_box.setSpacing(2)
        apps.body().addLayout(self.apps_box)
        self.apps_empty = label("今天还没有使用记录", size=12, color=theme.MUTED)
        self.apps_empty.setContentsMargins(0, 18, 0, 18)
        self.apps_empty.setAlignment(Qt.AlignCenter)
        apps.body().addWidget(self.apps_empty)
        lay.addWidget(apps)
        lay.addStretch(1)
        return page

    def _build_timeline(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        head = Card()
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(label("时间轴", size=15, bold=True))
        top.addSpacing(12)
        self.day_buttons: list[QPushButton] = []
        for i, text in enumerate(("今天", "昨天")):
            b = QPushButton(text)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _, idx=i: self.set_day(idx))
            self.day_buttons.append(b)
            top.addWidget(b)
        top.addStretch(1)
        self.tl_hint = label("", size=12, color=theme.MUTED)
        top.addWidget(self.tl_hint)
        head.body().addLayout(top)

        self.timeline = TimelineBar()
        head.body().addWidget(self.timeline)

        legend = QHBoxLayout()
        legend.setSpacing(4)
        for color, text in ((theme.GREEN, "使用中"), (LOCK_COLOR, "锁机"),
                            (TimelineBar.TRACK_IDLE_COLOR, "离开")):
            legend.addWidget(LegendDot(color, text))
        legend.addStretch(1)
        head.body().addLayout(legend)
        lay.addWidget(head)

        list_card = Card()
        lhead = QHBoxLayout()
        lhead.addWidget(label("分段记录", size=15, bold=True))
        lhead.addStretch(1)
        self.seg_hint = label("", size=12, color=theme.MUTED)
        lhead.addWidget(self.seg_hint)
        list_card.body().addLayout(lhead)
        list_card.body().addWidget(hline())
        self.seg_box = QVBoxLayout()
        self.seg_box.setSpacing(0)
        list_card.body().addLayout(self.seg_box)
        self.seg_empty = label("这一天还没有记录", size=12, color=theme.MUTED)
        self.seg_empty.setContentsMargins(0, 20, 0, 20)
        self.seg_empty.setAlignment(Qt.AlignCenter)
        list_card.body().addWidget(self.seg_empty)
        lay.addWidget(list_card)
        lay.addStretch(1)
        return page

    def set_day(self, idx: int):
        self.view_day = date.today() - timedelta(days=idx)
        for i, b in enumerate(self.day_buttons):
            b.setChecked(i == idx)
        self._tl_sig = None
        self.update_ui()

    def switch_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.tab_buttons):
            b.setChecked(i == idx)
        self._tl_sig = None
        self.update_ui()

    def update_ui(self):
        self._update_overview()
        if self.stack.currentIndex() == 1:
            self._update_timeline()

    def _update_overview(self):
        d = self.engine.store.day()
        days = self.engine.store.recent_days(7)
        today_active = int(d.get("active", 0))
        avg = int(sum(v for _, v, _ in days) / 7)

        self.t_active.set_value(f"{today_active // 60} 分")
        self.t_avg.set_value(f"{avg // 60} 分")
        self.t_locks.set_value(str(int(d.get("locks", 0))))
        self.t_pomos.set_value(str(int(d.get("pomos", 0))))

        names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        data = []
        for key, active, _ in days:
            dt = datetime.strptime(key, "%Y-%m-%d")
            data.append((names[dt.weekday()], active))
        self.chart.set_data(data)
        total = sum(v for _, v, _ in days)
        self.week_hint.setText(f"近 7 天累计 {total // 3600} 小时 {total % 3600 // 60} 分")

        top = self.engine.store.top_apps(limit=8)
        sig = tuple((friendly_app_name(n), s) for n, s in top)
        if sig == self._sig:
            return
        self._sig = sig

        while self.apps_box.count():
            item = self.apps_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.apps_empty.setVisible(not top)
        if top:
            peak = max(s for _, s in top)
            self.apps_hint.setText(f"共 {len(top)} 个应用")
            for name, sec in top:
                self.apps_box.addWidget(AppBar(friendly_app_name(name), sec, sec / peak, app_color(name)))
        else:
            self.apps_hint.setText("")

    def _merged(self, day: str) -> list:
        segs = self.engine.store.segments(day)
        out = []
        for seg in segs:
            s, e, kind, name = seg[0], seg[1], seg[2], seg[3]
            app = seg[4] if len(seg) > 4 else ""
            if e - s < 20:
                continue
            if (out and out[-1][2] == kind and out[-1][3] == name
                    and out[-1][4] == app and s - out[-1][1] < 120):
                out[-1][1] = e
            else:
                out.append([s, e, kind, name, app])
        return out

    def _update_timeline(self):
        day = self.view_day.strftime("%Y-%m-%d")
        segs = self._merged(day)
        sig = (day, len(segs), segs[-1][1] if segs else 0)
        if sig == self._tl_sig:
            return
        self._tl_sig = sig

        self.timeline.set_segments(segs, day)

        total_active = sum(e - s for s, e, k, *_ in segs if k == "app")
        locked = sum(e - s for s, e, k, *_ in segs if k == "lock")
        self.tl_hint.setText(
            f"使用 {total_active // 3600} 时 {total_active % 3600 // 60} 分，锁机 {locked // 60} 分"
        )

        while self.seg_box.count():
            item = self.seg_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.seg_empty.setVisible(not segs)
        self.seg_hint.setText(f"共 {len(segs)} 段，只显示 20 秒以上的记录" if segs else "")
        for s, e, kind, name, *_ in segs:
            self.seg_box.addWidget(SegRow(s, e, kind, name))
