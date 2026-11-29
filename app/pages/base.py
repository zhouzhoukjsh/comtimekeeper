# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from .. import theme
from ..widgets import InfoDot


class Page(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(26, 20, 26, 0)
        self.root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(10)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title_lb = QLabel(title)
        self.title_lb.setStyleSheet(f"font-size:20px;font-weight:700;color:{theme.INK};")
        title_row.addWidget(self.title_lb)
        if subtitle:
            self.sub_dot = InfoDot(subtitle, size=17)
            title_row.addWidget(self.sub_dot)
        title_row.addStretch(1)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addLayout(title_row)
        head.addLayout(col)
        head.addStretch(1)
        self.head_right = QHBoxLayout()
        self.head_right.setSpacing(8)
        head.addLayout(self.head_right)
        self.root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.body = QWidget()
        self.body.setObjectName("ScrollBody")
        self.vbox = QVBoxLayout(self.body)
        self.vbox.setContentsMargins(0, 2, 6, 22)
        self.vbox.setSpacing(14)
        self.scroll.setWidget(self.body)
        self.root.addWidget(self.scroll, 1)

    def add(self, w):
        self.vbox.addWidget(w)
        return w

    def add_layout(self, lay):
        self.vbox.addLayout(lay)

    def stretch(self):
        self.vbox.addStretch(1)
