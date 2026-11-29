# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, pyqtProperty, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import theme


class Card(QFrame):

    def __init__(self, parent=None, padding: int = 18, spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("Card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(padding, padding, padding, padding)
        self._lay.setSpacing(spacing)

    def body(self) -> QVBoxLayout:
        return self._lay

    def add(self, w):
        self._lay.addWidget(w)
        return w


def shadow(widget: QWidget, radius: int = 24, dy: int = 4, alpha: int = 26):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(radius)
    eff.setOffset(0, dy)
    eff.setColor(QColor(20, 33, 61, alpha))
    widget.setGraphicsEffect(eff)
    return widget


def label(text: str, object_name: str = "", size: int | None = None, bold: bool = False, color: str | None = None) -> QLabel:
    lb = QLabel(text)
    if object_name:
        lb.setObjectName(object_name)
    css = []
    if size:
        css.append(f"font-size:{size}px;")
    if bold:
        css.append("font-weight:700;")
    if color:
        css.append(f"color:{color};")
    if css:
        lb.setStyleSheet("".join(css))
    return lb


class Switch(QAbstractButton):

    def __init__(self, parent=None, checked: bool = False):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

    def get_offset(self):
        return self._offset

    def set_offset(self, v):
        self._offset = v
        self.update()

    offset = pyqtProperty(float, fget=get_offset, fset=set_offset)

    def nextCheckState(self):
        super().nextCheckState()
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if self.isChecked() else 0.0)
        self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = h / 2
        on = QColor(theme.GREEN)
        off = QColor("#D5DBE5")
        track = QColor(
            int(off.red() + (on.red() - off.red()) * self._offset),
            int(off.green() + (on.green() - off.green()) * self._offset),
            int(off.blue() + (on.blue() - off.blue()) * self._offset),
        )
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        kr = r - 3
        cx = 3 + kr + (w - 2 * (3 + kr)) * self._offset
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(cx - kr, 3, kr * 2, kr * 2))


class RingTimer(QWidget):

    def __init__(self, parent=None, diameter: int = 220):
        super().__init__(parent)
        self.setMinimumSize(diameter, diameter)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.diameter = diameter
        self.setFixedSize(diameter, diameter)
        self.progress = 0.0
        self.main_text = "25:00"
        self.sub_text = "点击开始"
        self.mode_color = theme.GREEN
        self.caption = ""

    def set_state(self, progress: float, main: str, sub: str, color: str | None = None, caption: str = ""):
        self.progress = max(0.0, min(1.0, progress))
        self.main_text = main
        self.sub_text = sub
        self.caption = caption
        if color:
            self.mode_color = color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        d = min(self.width(), self.height())
        pad = 12
        rect = QRectF(pad, pad, d - 2 * pad, d - 2 * pad)

        pen = QPen(QColor("#EDF1F6"), 14, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 0, 360 * 16)

        if self.progress > 0:
            pen.setColor(QColor(self.mode_color))
            p.setPen(pen)
            span = int(-360 * 16 * self.progress)
            p.drawArc(rect, 90 * 16, span)

        p.setPen(QColor(theme.INK))
        f = theme.ui_font()
        f.setPixelSize(int(d * 0.19))
        f.setBold(True)
        p.setFont(f)
        rect_txt = QRectF(0, d * 0.30, d, d * 0.26)
        p.drawText(rect_txt, Qt.AlignCenter, self.main_text)

        p.setPen(QColor(theme.MUTED))
        f2 = theme.ui_font()
        f2.setPixelSize(13)
        p.setFont(f2)
        p.drawText(QRectF(0, d * 0.52, d, 22), Qt.AlignCenter, self.sub_text)

        if self.caption:
            p.setPen(QColor(theme.GREEN_D))
            f3 = theme.ui_font()
            f3.setPixelSize(12)
            f3.setBold(True)
            p.setFont(f3)
            p.drawText(QRectF(0, d * 0.63, d, 20), Qt.AlignCenter, self.caption)


class ProgressBar(QWidget):

    def __init__(self, parent=None, height: int = 8, color: str = theme.GREEN):
        super().__init__(parent)
        self.setFixedHeight(height)
        self._value = 0
        self._max = 100
        self.color = color

    def set_range(self, maximum: int, value: int = 0):
        self._max = max(1, maximum)
        self._value = max(0, min(value, self._max))
        self.update()

    def set_value(self, value: int):
        self.set_range(self._max, value)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = h / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#EDF1F6"))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        if self._value <= 0:
            return
        fw = max(h, w * self._value / self._max)
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(QRectF(0, 0, fw, h), r, r)


class BarChart(QWidget):

    def __init__(self, parent=None, height: int = 150):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.data: list[tuple[str, int]] = []
        self.color = theme.GREEN

    def set_data(self, data: list[tuple[str, int]], color: str | None = None):
        self.data = data
        if color:
            self.color = color
        self.update()

    def paintEvent(self, _):
        if not self.data:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        n = len(self.data)
        gap = 18
        slot = (w - 20) / max(1, n)
        bar_w = max(12.0, min(46.0, slot - gap))
        total_w = n * bar_w + (n - 1) * gap
        start_x = (w - total_w) / 2
        maxv = max(1, max(v for _, v in self.data))
        top_pad = 26
        bottom = 24
        plot_h = h - top_pad - bottom

        for i, (name, value) in enumerate(self.data):
            x = start_x + i * (bar_w + gap)
            bh = max(3, plot_h * value / maxv)
            y = top_pad + plot_h - bh
            path = QPainterPath()
            r = min(6, bar_w / 2)
            path.addRoundedRect(QRectF(x, y, bar_w, bh), r, r)
            c = QColor(self.color)
            if value == 0:
                c = QColor("#E9EEF5")
            p.setBrush(c)
            p.setPen(Qt.NoPen)
            p.drawPath(path)

            p.setPen(QColor(theme.MUTED))
            f = theme.ui_font()
            f.setPixelSize(10)
            p.setFont(f)
            if value > 0:
                txt = f"{value // 60}m" if value >= 60 else "<1m"
                p.drawText(QRectF(x - 10, y - 18, bar_w + 20, 16), Qt.AlignCenter, txt)

            p.setPen(QColor(theme.MUTED))
            f2 = theme.ui_font()
            f2.setPixelSize(11)
            p.setFont(f2)
            p.drawText(QRectF(x - 8, h - bottom + 6, bar_w + 16, 16), Qt.AlignCenter, name)


def draw_nav_icon(p: QPainter, rect: QRectF, kind: str, color: QColor,
                  pen_width: float | None = None):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    cx, cy = rect.center().x(), rect.center().y()
    s = min(rect.width(), rect.height())
    lw = pen_width if pen_width is not None else max(1.5, s * 0.085)
    pen = QPen(color, lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if kind == "timer":
        r = s / 2 - lw * 0.88
        top = cy + lw * 0.55
        p.drawEllipse(QRectF(cx - r, cy - r + lw * 0.55, r * 2, r * 2))
        p.drawLine(QPointF(cx, top), QPointF(cx, top - r * 0.62))
        p.drawLine(QPointF(cx, top), QPointF(cx + r * 0.45, top + r * 0.22))
        p.drawLine(QPointF(cx - s * 0.11, cy - r - lw * 0.28),
                   QPointF(cx + s * 0.11, cy - r - lw * 0.28))

    elif kind == "shield":
        w = s * 0.78
        h = s * 0.92
        left, top = cx - w / 2, cy - h / 2
        path = QPainterPath()
        path.moveTo(left, top + h * 0.14)
        path.quadTo(cx, top, left + w, top + h * 0.14)
        path.lineTo(left + w, top + h * 0.52)
        path.quadTo(left + w * 0.92, top + h * 0.86, cx, top + h)
        path.quadTo(left + w * 0.08, top + h * 0.86, left, top + h * 0.52)
        path.closeSubpath()
        p.drawPath(path)
        p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(QPointF(cx - w * 0.16, cy + h * 0.02), QPointF(cx - w * 0.02, cy + h * 0.15))
        p.drawLine(QPointF(cx - w * 0.02, cy + h * 0.15), QPointF(cx + w * 0.2, cy - h * 0.12))

    elif kind == "moon":
        r = s / 2 - lw * 0.6
        outer = QPainterPath()
        outer.addEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        inner = QPainterPath()
        inner.addEllipse(QRectF(cx - r + s * 0.30, cy - r - s * 0.06, r * 2, r * 2))
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawPath(outer.subtracted(inner))

    elif kind == "chart":
        w = s * 0.66
        base = cy + s * 0.38
        bw = w / 3.6
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        heights = (0.42, 0.68, 0.54)
        rad = s * 0.08
        for i, hh in enumerate(heights):
            x = cx - w / 2 + i * (bw * 1.3)
            p.drawRoundedRect(QRectF(x, base - s * hh, bw, s * hh), rad, rad)

    elif kind == "user":
        r = s * 0.22
        p.drawEllipse(QRectF(cx - r, cy - s * 0.42, r * 2, r * 2))
        path = QPainterPath()
        path.moveTo(cx - s * 0.34, cy + s * 0.42)
        path.arcTo(QRectF(cx - s * 0.34, cy + s * 0.01, s * 0.68, s * 0.75), 180, -180)
        p.setPen(pen)
        p.drawPath(path)
    p.restore()


class NavItem(QWidget):

    clicked = pyqtSignal()

    def __init__(self, kind: str, text: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.text = text
        self._checked = False
        self._hover = False
        self.setFixedSize(72, 60)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def set_checked(self, v: bool):
        self._checked = v
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        if self._checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.GREEN_L))
            p.drawRoundedRect(r, 12, 12)
            p.setBrush(QColor(theme.GREEN))
            p.drawRoundedRect(QRectF(0, 16, 3, self.height() - 32), 1.5, 1.5)
        elif self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#F2F5F9"))
            p.drawRoundedRect(r, 12, 12)

        color = QColor(theme.GREEN_D if self._checked else "#93A0B3")
        draw_nav_icon(p, QRectF(self.width() / 2 - 10, 12, 20, 20), self.kind, color)

        p.setPen(QColor(theme.GREEN_D if self._checked else theme.MUTED))
        f2 = theme.ui_font()
        f2.setPixelSize(11)
        f2.setBold(self._checked)
        p.setFont(f2)
        p.drawText(QRectF(0, 34, self.width(), 18), Qt.AlignCenter, self.text)


class StatTile(QFrame):

    def __init__(self, title: str, value: str = "0", unit: str = "", accent: str = theme.GREEN, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedHeight(84)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(4)

        self.value_lb = QLabel(value)
        self.value_lb.setStyleSheet(f"font-size:22px;font-weight:700;color:{accent};")
        self.title_lb = QLabel(title)
        self.title_lb.setStyleSheet(f"font-size:12px;color:{theme.MUTED};")
        lay.addWidget(self.value_lb)
        if unit:
            row = QHBoxLayout()
            row.setSpacing(4)
            row.addWidget(self.title_lb)
            unit_lb = QLabel(unit)
            unit_lb.setStyleSheet(f"font-size:11px;color:{theme.MUTED};")
            row.addWidget(unit_lb)
            row.addStretch(1)
            lay.addLayout(row)
        else:
            lay.addWidget(self.title_lb)

    def set_value(self, v: str):
        self.value_lb.setText(v)


class TagLabel(QLabel):
    def __init__(self, text: str, fg: str = theme.GREEN_D, bg: str = theme.GREEN_L):
        super().__init__(text)
        self.setStyleSheet(
            f"color:{fg};background:{bg};border-radius:9px;padding:3px 9px;font-size:11px;font-weight:700;"
        )
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(20)


def hline() -> QFrame:
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f"background:{theme.LINE};")
    return f


def human_minutes(seconds: int) -> str:
    m = int(round(seconds / 60))
    if m < 60:
        return f"{m} 分钟"
    h = m // 60
    rest = m % 60
    return f"{h} 小时 {rest} 分" if rest else f"{h} 小时"


def progress_ratio(used: int, limit: int) -> float:
    if limit <= 0:
        return 0.0
    return max(0.0, min(1.0, used / limit))


def center(widget: QWidget, spacing: int = 0) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(spacing)
    row.addStretch(1)
    row.addWidget(widget)
    row.addStretch(1)
    return row


__all__ = [
    "Card",
    "Switch",
    "NavItem",
    "ProgressBar",
    "RingTimer",
    "BarChart",
    "StatTile",
    "TagLabel",
    "hline",
    "label",
    "shadow",
    "human_minutes",
    "center",
]


class InfoDot(QWidget):

    def __init__(self, text: str, size: int = 16, parent=None):
        super().__init__(parent)
        self.text = text
        self.setFixedSize(size, size)
        self.setCursor(Qt.WhatsThisCursor)
        self.setToolTip(text)
        self.setToolTipDuration(15000)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = float(self.width())
        col = QColor(theme.MUTED)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, max(1.0, s * 0.095)))
        p.drawEllipse(QRectF(s * 0.09, s * 0.09, s * 0.82, s * 0.82))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QRectF(s * 0.44, s * 0.26, s * 0.12, s * 0.12))
        p.drawRoundedRect(QRectF(s * 0.445, s * 0.46, s * 0.11, s * 0.30), s * 0.055, s * 0.055)


def info(text: str, size: int = 16) -> InfoDot:
    return InfoDot(text, size)
