# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

GREEN = "#16A05A"
GREEN_D = "#0C7F43"
GREEN_L = "#EFFAF3"
BLUE = "#2468E8"
BLUE_L = "#F2F6FF"
ORANGE = "#F59A18"
ORANGE_L = "#FFF7EA"
RED = "#EF4B43"
RED_L = "#FFF2F1"
INK = "#14213D"
MUTED = "#687184"
LINE = "#E6EAF1"
PAGE = "#F5F7FB"
CARD = "#FFFFFF"

FONT_STACK = '"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif'


def app_font_family() -> str:
    try:
        from PyQt5.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            family = app.font().family()
            if family:
                return family
    except Exception:
        pass
    return "Microsoft YaHei"


def ui_font(base=None):
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import QApplication

    if base is not None:
        return QFont(base)
    app = QApplication.instance()
    if app is not None:
        return QFont(app.font())
    return QFont()


def font_qss() -> str:
    return f'* {{ font-family: "{app_font_family()}"; }}'


def app_qss(font_family: str | None = None) -> str:
    family = font_family or app_font_family()
    return f"""
    * {{
        font-family: "{family}";
        font-size: 13px;
        color: {INK};
    }}
    QWidget#Root {{ background: {PAGE}; }}

    /* ---------- 侧边导航 ---------- */
    QWidget#Sidebar {{
        background: {CARD};
        border-right: 1px solid {LINE};
    }}
    QLabel#BrandLogo {{
        font-size: 22px;
        font-weight: 700;
        color: {GREEN};
    }}
    QLabel#BrandName {{
        font-size: 11px;
        color: {MUTED};
    }}
    QPushButton#NavBtn {{
        background: transparent;
        border: none;
        border-radius: 10px;
        color: {MUTED};
        font-size: 13px;
        padding: 8px 0 8px 0;
        text-align: center;
    }}
    QPushButton#NavBtn:hover {{ background: {PAGE}; color: {INK}; }}
    QPushButton#NavBtn:checked {{
        background: {GREEN_L};
        color: {GREEN_D};
        font-weight: 700;
    }}

    /* ---------- 卡片 ---------- */
    QFrame#Card {{
        background: {CARD};
        border: 1px solid {LINE};
        border-radius: 14px;
    }}
    QLabel#CardTitle {{ font-size: 15px; font-weight: 700; }}
    QLabel#Muted {{ color: {MUTED}; }}
    QLabel#Tiny {{ color: {MUTED}; font-size: 11px; }}
    QLabel#H1 {{ font-size: 22px; font-weight: 700; }}
    QLabel#H2 {{ font-size: 17px; font-weight: 700; }}

    /* ---------- 按钮 ---------- */
    QPushButton#Primary {{
        background: {GREEN};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 9px 20px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#Primary:hover {{ background: {GREEN_D}; }}
    QPushButton#Primary:disabled {{ background: #BFD9CB; color: #F2F7F4; }}
    QPushButton#Ghost {{
        background: {CARD};
        color: {INK};
        border: 1px solid {LINE};
        border-radius: 10px;
        padding: 8px 16px;
    }}
    QPushButton#Ghost:hover {{ border-color: {GREEN}; color: {GREEN_D}; }}
    QPushButton#Danger {{
        background: {RED_L};
        color: {RED};
        border: none;
        border-radius: 10px;
        padding: 6px 12px;
    }}
    QPushButton#Danger:hover {{ background: #FFE3E1; }}
    QPushButton#LinkBtn {{
        background: transparent;
        border: none;
        color: {GREEN_D};
        padding: 2px 4px;
    }}
    QPushButton#LinkBtn:hover {{ text-decoration: underline; }}
    QPushButton#Chip {{
        background: {PAGE};
        border: 1px solid {LINE};
        border-radius: 14px;
        padding: 5px 14px;
        color: {MUTED};
    }}
    QPushButton#Chip:checked {{
        background: {GREEN_L};
        border-color: {GREEN};
        color: {GREEN_D};
        font-weight: 700;
    }}

    /* ---------- 输入 ---------- */
    QSpinBox, QLineEdit, QTimeEdit, QComboBox, QPlainTextEdit {{
        background: {PAGE};
        border: 1px solid {LINE};
        border-radius: 8px;
        padding: 6px 8px;
        selection-background-color: {GREEN};
    }}
    QSpinBox:focus, QLineEdit:focus, QTimeEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
        border-color: {GREEN};
        background: {CARD};
    }}
    QComboBox QAbstractItemView {{
        background: {CARD};
        border: 1px solid {LINE};
        selection-background-color: {GREEN_L};
        selection-color: {GREEN_D};
        outline: none;
    }}
    QSpinBox::up-button, QSpinBox::down-button,
    QTimeEdit::up-button, QTimeEdit::down-button,
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        width: 0px;
        height: 0px;
        border: none;
    }}

    /* ---------- 列表 ---------- */
    QScrollArea {{ background: transparent; border: none; }}
    QWidget#ScrollBody {{ background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: 8px; margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #D3DAE5; border-radius: 4px; min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{ background: #B9C3D2; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QToolTip {{
        background: {INK}; color: #FFFFFF; border: none;
        padding: 6px 8px; border-radius: 6px;
    }}
    """


def make_app_icon(size: int = 128):
    from PyQt5.QtCore import QPointF, QRectF, Qt
    from PyQt5.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap

    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#1FB36B"))
    grad.setColorAt(1.0, QColor("#0C7F43"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    r = size * 0.26
    p.drawRoundedRect(QRectF(0, 0, size, size), r, r)

    s = float(size)
    pen = QPen(QColor("#FFFFFF"), s * 0.062, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(s * 0.19, s * 0.23, s * 0.62, s * 0.40), s * 0.055, s * 0.055)

    p.drawLine(QPointF(s * 0.50, s * 0.63), QPointF(s * 0.50, s * 0.73))
    p.drawLine(QPointF(s * 0.33, s * 0.755), QPointF(s * 0.67, s * 0.755))

    tick = QPen(QColor("#FFFFFF"), s * 0.072, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(tick)
    p.drawPolyline(
        QPointF(s * 0.355, s * 0.445),
        QPointF(s * 0.450, s * 0.530),
        QPointF(s * 0.640, s * 0.345),
    )
    p.end()
    return QIcon(pm)
