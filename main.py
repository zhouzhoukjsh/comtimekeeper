# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QFontDatabase, QFontInfo
from PyQt5.QtWidgets import QApplication

from app.main_window import MainWindow
from app.platform_utils import migrate_autostart
from app.theme import make_app_icon
from app.store import Store


def pick_font() -> str:
    db = QFontDatabase()
    available = set(db.families())
    loose = ""
    for name in (
        "Microsoft YaHei UI",
        "Microsoft YaHei",
        "微软雅黑",
        "PingFang SC",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "Source Han Sans CN",
        "WenQuanYi Micro Hei",
        "Noto Sans SC",
        "Microsoft JhengHei",
        "SimHei",
        "SimSun",
        "DejaVu Sans",
    ):
        if name not in available:
            continue
        if QFontInfo(QFont(name)).exactMatch():
            return name
        if not loose:
            loose = name
    if loose:
        return loose
    try:
        fallback = db.systemFont(QFontDatabase.GeneralFont).family()
        if fallback:
            return fallback
    except Exception:
        pass
    return "Arial"


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("自律使用电脑")
    app.setApplicationDisplayName("自律使用电脑")
    app.setDesktopFileName("comtimekeeper")
    app.setOrganizationName("ComTimeKeeper")
    app.setFont(QFont(pick_font(), 10))
    app.setWindowIcon(make_app_icon())
    app.setQuitOnLastWindowClosed(False)

    migrate_autostart()
    store = Store()
    hidden = "--minimized" in sys.argv
    win = MainWindow(store, start_hidden=hidden)
    if hidden:
        win.minimize_to_tray()
    else:
        win.show()
    code = app.exec_()
    store.save()
    sys.exit(code)


if __name__ == "__main__":
    main()
