# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

SYSTEM_WHITELIST = [
    "explorer", "dwm", "csrss", "winlogon", "logonui", "lockapp",
    "shellhost", "shellexperiencehost", "startmenuexperiencehost",
    "searchhost", "searchapp", "textinputhost", "applicationframehost",
    "systemsettings", "taskview",
    "dde-shell", "dde-desktop", "dde-dock", "dde-launcher", "dde-launchpad",
    "dde-osd", "dde-lock", "dde-control-center", "dde-session", "dde-polkit",
    "kwin_x11", "kwin_wayland", "kwin", "plasmashell", "gnome-shell",
    "gnome-session", "mutter", "budgie-panel", "xfce4-panel", "xfdesktop",
    "lxpanel", "pcmanfm-desktop", "cinnamon", "mate-panel", "sway", "i3",
    "xorg", "xwayland", "compiz", "picom", "compton", "ksmserver",
    "sogoupinyin", "sogou-qimpanel", "fcitx", "ibus", "mozc", "onboard",
    "kylin-virtual-keyboard",
]

BROWSER_HINTS = [
    "chrome", "chromium", "firefox", "edge", "msedge", "safari", "opera",
    "brave", "vivaldi", "browser", "360se", "360chrome", "qqbrowser",
    "liebao", "maxthon", "arc", "yandex", "uc浏览器",
]


def is_browser(app: str, title: str = "") -> bool:
    hay = f"{app} {title}".lower()
    return any(h in hay for h in BROWSER_HINTS)


SITE_ALIAS = {
    "bilibili.com": ["哔哩哔哩", "bilibili", "b站"],
    "youtube.com": ["youtube", "油管"],
    "baidu.com": ["百度"],
    "weibo.com": ["微博"],
    "zhihu.com": ["知乎"],
    "douyin.com": ["抖音"],
    "kuaishou.com": ["快手"],
    "xiaohongshu.com": ["小红书"],
    "douban.com": ["豆瓣"],
    "taobao.com": ["淘宝"],
    "tmall.com": ["天猫"],
    "jd.com": ["京东"],
    "pinduoduo.com": ["拼多多"],
    "iqiyi.com": ["爱奇艺"],
    "youku.com": ["优酷"],
    "v.qq.com": ["腾讯视频"],
    "qq.com": ["腾讯", "qq"],
    "163.com": ["网易"],
    "music.163.com": ["网易云音乐"],
    "github.com": ["github"],
    "twitter.com": ["twitter"],
    "x.com": ["twitter", "x.com"],
    "instagram.com": ["instagram"],
    "tiktok.com": ["tiktok"],
    "netflix.com": ["netflix"],
    "twitch.tv": ["twitch"],
    "reddit.com": ["reddit"],
    "pixiv.net": ["pixiv"],
    "bilibili.tv": ["bilibili"],
    "douban.com.cn": ["豆瓣"],
}


_SITE_NAME_NOISE = {
    "首页", "主页", "官网", "官方网站", "登录", "注册", "欢迎", "百度一下", "搜索",
    "home", "index", "welcome", "login", "sign in",
}


def fetch_site_aliases(domain: str, timeout: float = 6.0) -> list[str]:
    import re
    import urllib.request

    d = normalize_domain(domain)
    if not d or "." not in d:
        return []

    ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
    html = ""
    for scheme in ("https", "http"):
        try:
            req = urllib.request.Request(
                f"{scheme}://{d}/", headers={"User-Agent": ua, "Accept-Language": "zh-CN,zh;q=0.9"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                html = resp.read(300000).decode(resp.headers.get_content_charset() or "utf-8", "ignore")
            break
        except Exception:
            continue
    if not html:
        return []

    found: list[str] = []
    m = re.search(
        r'<meta[^>]+(?:property|name)=["\']og:site_name["\'][^>]+content=["\']([^"\']{1,40})',
        html, re.I,
    )
    if not m:
        m = re.search(
            r'<meta[^>]+content=["\']([^"\']{1,40})["\'][^>]+(?:property|name)=["\']og:site_name',
            html, re.I,
        )
    if m:
        found.append(m.group(1).strip())

    t = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if t:
        title = re.sub(r"\s+", " ", t.group(1)).strip()
        for part in re.split(r"\s*[-_|·—–]\s*", title):
            part = part.strip(" 　")
            if 2 <= len(part) <= 20:
                found.append(part)

    out: list[str] = []
    for name in found:
        low = name.lower()
        if low in _SITE_NAME_NOISE or name in _SITE_NAME_NOISE:
            continue
        if any(ch in name for ch in "，。！？、；：,.!?;:"):
            continue
        if name not in out:
            out.append(name)
    return out[:2]


def normalize_domain(text: str) -> str:
    s = (text or "").strip().lower()
    if not s:
        return ""
    if "://" in s:
        s = s.split("://", 1)[1]
    for sep in ("/", "?", "#", ":", " "):
        s = s.split(sep, 1)[0]
    s = s.strip(".")
    if s.startswith("www."):
        s = s[4:]
    return s


def domain_names(domain: str, extra: list[str] | None = None) -> list[str]:
    d = normalize_domain(domain)
    if not d:
        return []
    names = {d}
    parts = [x for x in d.split(".") if x]
    if len(parts) >= 2:
        root = parts[-2]
        if len(root) >= 3:
            names.add(root)
    for key, aliases in SITE_ALIAS.items():
        if d == key or d.endswith("." + key):
            names.update(a.lower() for a in aliases)
    for a in (extra or []):
        if a:
            names.add(a.lower())
    return [n for n in names if n]


def _simulate_show_desktop() -> bool:
    try:
        import subprocess
        subprocess.Popen(
            ["xdotool", "key", "super+d"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def _proc_name(pid: int) -> str:
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            exe = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if _kernel32.QueryFullProcessImageNameW(handle, 0, exe, ctypes.byref(size)):
                return os.path.splitext(os.path.basename(exe.value))[0]
        finally:
            _kernel32.CloseHandle(handle)
        return ""

    def _window_info(hwnd) -> dict:
        length = _user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        app = _proc_name(pid.value)
        return {"app": app or title, "title": title, "handle": int(hwnd)}

    def _win_foreground_app():
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return None
        info = _window_info(hwnd)
        return (info["app"], info["title"])

    def _win_idle_seconds() -> int:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if not _user32.GetLastInputInfo(ctypes.byref(info)):
            return 0
        return max(0, int((_kernel32.GetTickCount() - info.dwTime) / 1000))

    def foreground_app():
        return _win_foreground_app()

    def idle_seconds() -> int:
        return _win_idle_seconds()

    def list_running_windows() -> list[dict]:
        out = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def _cb(hwnd, _):
            if not _user32.IsWindowVisible(hwnd):
                return True
            if _user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            info = _window_info(hwnd)
            if info["title"]:
                out.append(info)
            return True

        _user32.EnumWindows(_cb, 0)
        return out

    def activate_window(handle: int) -> bool:
        SW_RESTORE = 9
        try:
            _user32.ShowWindow(handle, SW_RESTORE)
            _user32.SetForegroundWindow(handle)
            return True
        except Exception:
            return False

    def minimize_window(handle: int) -> bool:
        SW_MINIMIZE = 6
        try:
            _user32.ShowWindow(handle, SW_MINIMIZE)
            return True
        except Exception:
            return False

    def is_iconic_window(handle: int) -> bool:
        try:
            return bool(_user32.IsIconic(handle))
        except Exception:
            return False

    def restore_window(handle: int) -> bool:
        return activate_window(handle)

    def show_desktop() -> bool:
        try:
            VK_LWIN, VK_D, KEYUP = 0x5B, 0x44, 0x0002
            _user32.keybd_event(VK_LWIN, 0, 0, 0)
            _user32.keybd_event(VK_D, 0, 0, 0)
            _user32.keybd_event(VK_D, 0, KEYUP, 0)
            _user32.keybd_event(VK_LWIN, 0, KEYUP, 0)
            return True
        except Exception:
            return False

    def hide_desktop() -> bool:
        return True

    def desktop_shown() -> bool:
        return False


elif IS_MAC:
    """macOS：lsappinfo 取前台应用，AppleScript 取窗口标题，CoreGraphics 读空闲。

    标题要辅助功能权限，没授权时 osascript 会失败，按空字符串处理，
    不影响按应用名匹配的白名单。
    """

    import re as _re
    import subprocess as _sp
    import time as _time

    _mac_handles = {}
    _mac_title = {"ts": 0.0, "app": "", "title": ""}

    def _mac_run(cmd, timeout=2.5):
        try:
            r = _sp.run(cmd, capture_output=True, text=True, timeout=timeout)
            return r.returncode, (r.stdout or "").strip()
        except Exception:
            return -1, ""

    def _mac_osa(script, timeout=3.0):
        return _mac_run(["osascript", "-e", script], timeout)

    def _mac_front_name():
        _rc, asn = _mac_run(["lsappinfo", "front"])
        if not asn:
            return ""
        _rc, out = _mac_run(["lsappinfo", "info", "-only", "name", asn])
        vals = _re.findall(r'"\s*=\s*"([^"]*)"', out)
        if vals:
            return vals[-1]
        m = _re.search(r'name"?\s*=\s*"?([^"\n]+)', out)
        return m.group(1).strip() if m else ""

    def _mac_window_title(app):
        now = _time.time()
        if _mac_title["app"] == app and now - _mac_title["ts"] < 3.0:
            return _mac_title["title"]
        rc, title = _mac_osa(
            'tell application "System Events" to tell process "%s" '
            "to get title of front window" % app
        )
        if rc != 0 or title in ("missing value", "false"):
            title = ""
        _mac_title.update(ts=now, app=app, title=title)
        return title

    def foreground_app():
        app = _mac_front_name()
        if not app:
            return None
        title = _mac_window_title(app) if is_browser(app, "") else ""
        return (app, title)

    def idle_seconds() -> int:
        try:
            import ctypes

            cg = ctypes.CDLL(
                "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
            )
            cg.CGEventSourceSecondsSinceLastEventType.restype = ctypes.c_double
            cg.CGEventSourceSecondsSinceLastEventType.argtypes = [
                ctypes.c_int32,
                ctypes.c_uint32,
            ]
            secs = cg.CGEventSourceSecondsSinceLastEventType(0, 0xFFFFFFFF)
            return max(0, int(secs))
        except Exception:
            return 0

    def list_running_windows():
        rc, out = _mac_osa(
            'tell application "System Events" to get name of every process '
            "whose background only is false"
        )
        if rc != 0:
            return []
        _mac_handles.clear()
        rows = []
        for i, raw in enumerate(out.split(",")):
            name = raw.strip()
            if not name:
                continue
            handle = 0x4D430000 + i
            _mac_handles[handle] = name
            title = _mac_window_title(name) if is_browser(name, "") else name
            rows.append({"app": name, "title": title or name, "handle": handle})
        return rows

    def activate_window(handle: int) -> bool:
        name = _mac_handles.get(handle)
        if not name:
            return False
        rc, _out = _mac_osa('tell application "%s" to activate' % name)
        return rc == 0

    def minimize_window(handle: int) -> bool:
        name = _mac_handles.get(handle)
        if not name:
            return False
        rc, _out = _mac_osa(
            'tell application "System Events" to set miniaturized of front window '
            'of process "%s" to true' % name
        )
        return rc == 0

    def restore_window(handle: int) -> bool:
        name = _mac_handles.get(handle)
        if not name:
            return False
        rc, _out = _mac_osa(
            'tell application "System Events" to set miniaturized of front window '
            'of process "%s" to false' % name
        )
        return rc == 0

    def is_iconic_window(handle: int) -> bool:
        name = _mac_handles.get(handle)
        if not name:
            return False
        rc, out = _mac_osa(
            'tell application "System Events" to get miniaturized of front window '
            'of process "%s"' % name
        )
        return rc == 0 and out.strip().lower() == "true"

    def show_desktop() -> bool:
        rc, _out = _mac_osa('tell application "Finder" to activate')
        return rc == 0

    def hide_desktop() -> bool:
        return True

    def desktop_shown() -> bool:
        return _mac_front_name() == "Finder"

else:
    try:
        import Xlib.display
        import Xlib.protocol.event
        import Xlib.X

        _x11 = True
    except Exception:
        _x11 = False

    _dpy = None
    _last_ptr = None
    _last_fg = None
    _xss_state = None

    def _display():
        global _dpy
        if _dpy is None and _x11:
            try:
                _dpy = Xlib.display.Display()
            except Exception:
                _dpy = False
        return _dpy or None

    def _prop(win, atom_name, default=None):
        d = _display()
        if not d:
            return default
        try:
            atom = d.intern_atom(atom_name)
            p = win.get_full_property(atom, Xlib.X.AnyPropertyType)
            if p is None or not p.value:
                return default
            return p.value
        except Exception:
            return default

    def _decode(v):
        if isinstance(v, bytes):
            return v.split(b"\x00")[0].decode("utf-8", "ignore")
        if isinstance(v, list):
            v = v[0] if v else b""
            if isinstance(v, bytes):
                return v.split(b"\x00")[0].decode("utf-8", "ignore")
            return str(v)
        return str(v)

    def _decode_multi(v) -> list[str]:
        if isinstance(v, bytes):
            return [p.decode("utf-8", "ignore") for p in v.split(b"\x00") if p]
        if isinstance(v, list):
            return [_decode(x) for x in v]
        return [str(v)]

    def foreground_app():
        d = _display()
        if not d:
            return None
        try:
            root = d.screen().root
            active = _prop(root, "_NET_ACTIVE_WINDOW")
            if not active:
                return None
            win = d.create_resource_object("window", int(active[0]))
            if win.id in (0, root.id):
                return None
            title = ""
            raw_title = _prop(win, "_NET_WM_NAME")
            title = _decode(raw_title) if raw_title else _decode(_prop(win, "WM_NAME") or b"")
            cls = _prop(win, "WM_CLASS")
            app = ""
            if cls:
                parts = _decode_multi(cls)
                if parts:
                    app = parts[-1]
            if not app:
                app = title or "未知程序"
            return (app, title)
        except Exception:
            return None

    def idle_seconds() -> int:
        idle = _xss_idle_seconds()
        if idle is None:
            idle = _pointer_idle_seconds()
        elif idle > 0:
            global _last_fg
            try:
                fg = foreground_app()
            except Exception:
                fg = None
            if _last_fg is not None and fg is not None and fg != _last_fg:
                _last_fg = fg
                return 0
            _last_fg = fg
        return idle

    def _pointer_idle_seconds() -> int:
        d = _display()
        if not d:
            return 0
        global _last_ptr
        import time

        try:
            p = d.screen().root.query_pointer()
            cur = (p.root_x, p.root_y, foreground_app())
        except Exception:
            return 0
        now = time.time()
        if _last_ptr is None:
            _last_ptr = (cur, now)
            return 0
        last_cur, last_ts = _last_ptr
        if cur != last_cur:
            _last_ptr = (cur, now)
            return 0
        return int(now - last_ts)

    def _xss_idle_seconds() -> int | None:
        global _xss_state
        if _xss_state is False:
            return None
        if _xss_state is None:
            _xss_state = _init_xss()
            if not _xss_state:
                return None
        try:
            x11, xss, dpy, root, info = _xss_state
            if not xss.XScreenSaverQueryInfo(dpy, root, info):
                return None
            return max(0, int(info.contents.idle // 1000))
        except Exception:
            return None

    def _init_xss():
        import ctypes

        try:
            x11 = ctypes.CDLL("libX11.so.6")
            xss = ctypes.CDLL("libXss.so.1")
        except OSError:
            return False

        class _XScreenSaverInfo(ctypes.Structure):
            _fields_ = [
                ("window", ctypes.c_ulong),
                ("state", ctypes.c_int),
                ("kind", ctypes.c_int),
                ("til_or_since", ctypes.c_ulong),
                ("idle", ctypes.c_ulong),
                ("eventMask", ctypes.c_ulong),
            ]

        try:
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            dpy = x11.XOpenDisplay(None)
            if not dpy:
                return False
            x11.XDefaultRootWindow.restype = ctypes.c_ulong
            x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            root = x11.XDefaultRootWindow(dpy)

            xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(_XScreenSaverInfo)
            info = xss.XScreenSaverAllocInfo()
            xss.XScreenSaverQueryInfo.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.POINTER(_XScreenSaverInfo),
            ]
            if not info:
                return False
            return (x11, xss, dpy, root, info)
        except Exception:
            return False

    def _window_dict(d, wid: int) -> dict | None:
        try:
            win = d.create_resource_object("window", wid)
            attrs = win.get_attributes()
            if attrs.map_state != Xlib.X.IsViewable:
                return None
            title = _decode(_prop(win, "_NET_WM_NAME") or _prop(win, "WM_NAME") or b"")
            parts = _decode_multi(_prop(win, "WM_CLASS"))
            app = parts[-1] if parts else ""
            if not app and not title:
                return None
            return {"app": app or title, "title": title, "handle": int(wid)}
        except Exception:
            return None

    def list_running_windows() -> list[dict]:
        d = _display()
        if not d:
            return []
        try:
            root = d.screen().root
            clients = _prop(root, "_NET_CLIENT_LIST")
            out = []
            if clients:
                for wid in clients:
                    info = _window_dict(d, int(wid))
                    if info:
                        out.append(info)
            else:
                for w in root.query_tree().children:
                    info = _window_dict(d, w.id)
                    if info:
                        out.append(info)
            return out
        except Exception:
            return []

    def minimize_window(handle: int) -> bool:
        d = _display()
        if not d or not handle:
            return False
        try:
            win = d.create_resource_object("window", int(handle))
            root = d.screen().root
            ev = Xlib.protocol.event.ClientMessage(
                window=win,
                client_type=d.intern_atom("WM_CHANGE_STATE"),
                data=(32, [3, 0, 0, 0, 0]),
            )
            root.send_event(
                ev, event_mask=Xlib.X.SubstructureRedirectMask | Xlib.X.SubstructureNotifyMask
            )
            d.flush()
            return True
        except Exception:
            return False

    def restore_window(handle: int) -> bool:
        d = _display()
        if not d or not handle:
            return False
        try:
            win = d.create_resource_object("window", int(handle))
            win.map()
            d.flush()
        except Exception:
            pass
        return activate_window(handle)

    def is_iconic_window(handle: int) -> bool:
        d = _display()
        if not d or not handle:
            return False
        try:
            win = d.create_resource_object("window", int(handle))
            st = _prop(win, "WM_STATE")
            if st is not None:
                vals = st.tolist() if hasattr(st, "tolist") else (
                    list(st) if isinstance(st, (list, tuple)) else [st]
                )
                if vals:
                    return int(vals[0]) == 3
            hidden = d.intern_atom("_NET_WM_STATE_HIDDEN")
            states = _prop(win, "_NET_WM_STATE") or []
            return hidden in list(states)
        except Exception:
            return False

    def activate_window(handle: int) -> bool:
        d = _display()
        if not d or not handle:
            return False
        try:
            win = d.create_resource_object("window", int(handle))
            root = d.screen().root
            ev = Xlib.protocol.event.ClientMessage(
                window=win,
                client_type=d.intern_atom("_NET_ACTIVE_WINDOW"),
                data=(32, [1, Xlib.X.CurrentTime, 0, 0, 0]),
            )
            root.send_event(
                ev, event_mask=Xlib.X.SubstructureRedirectMask | Xlib.X.SubstructureNotifyMask
            )
            d.sync()
            try:
                win.set_input_focus(Xlib.X.RevertToParent, Xlib.X.CurrentTime)
                d.sync()
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _set_showing_desktop(on: bool) -> bool:
        d = _display()
        if not d:
            return False
        try:
            root = d.screen().root
            atom = d.intern_atom("_NET_SHOWING_DESKTOP")
            root.change_property(atom, Xlib.Xatom.CARDINAL, 32, [1 if on else 0])
            d.flush()
            d.sync()
            return True
        except Exception:
            return False

    def _showing_desktop() -> bool:
        d = _display()
        if not d:
            return False
        try:
            cur = _prop(d.screen().root, "_NET_SHOWING_DESKTOP")
            if cur is None:
                return False
            val = cur[0] if isinstance(cur, (list, tuple)) and cur else cur
            return bool(int(val))
        except Exception:
            return False

    def show_desktop() -> bool:
        return _simulate_show_desktop()

    def hide_desktop() -> bool:
        return True

    def desktop_shown() -> bool:
        return False


def open_url(url: str) -> bool:
    url = (url or "").strip()
    if not url:
        return False
    if "://" not in url:
        url = "https://" + url
    if IS_WINDOWS:
        try:
            os.startfile(url)
            return True
        except Exception:
            return False
    import subprocess

    for cmd in (["xdg-open", url], ["gio", "open", url]):
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except Exception:
            continue
    try:
        import webbrowser

        return bool(webbrowser.open(url))
    except Exception:
        return False


AUTOSTART_FILE = "comtimekeeper.desktop"
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE = "comtimekeeper"


def _launch_argv() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--minimized"]
    exe = sys.executable or "python3"
    if IS_WINDOWS:
        p = Path(exe)
        quiet = p.with_name("pythonw.exe")
        if quiet.exists():
            exe = str(quiet)
    script = os.path.abspath(sys.argv[0] or "")
    if not os.path.isfile(script):
        script = str(Path(__file__).resolve().parents[1] / "main.py")
    return [exe, script, "--minimized"]


LAUNCH_AGENT_LABEL = "comtimekeeper"


def autostart_file() -> Path:
    home = Path(os.path.expanduser("~"))
    if IS_MAC:
        return home / "Library" / "LaunchAgents" / f"{LAUNCH_AGENT_LABEL}.plist"
    return home / ".config" / "autostart" / AUTOSTART_FILE


def _launchagent_plist(argv: list[str]) -> str:
    from xml.sax.saxutils import escape

    args = "".join(f"\n            <string>{escape(a)}</string>" for a in argv)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n'
        "<dict>\n"
        "    <key>Label</key>\n"
        f"    <string>{LAUNCH_AGENT_LABEL}</string>\n"
        "    <key>ProgramArguments</key>\n"
        f"    <array>{args}\n    </array>\n"
        "    <key>RunAtLoad</key>\n"
        "    <true/>\n"
        "    <key>ProcessType</key>\n"
        "    <string>Interactive</string>\n"
        "</dict>\n"
        "</plist>\n"
    )


def autostart_enabled() -> bool:
    if IS_MAC:
        return

    if IS_WINDOWS:
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY)
            try:
                winreg.QueryValueEx(key, _RUN_VALUE)
                return True
            finally:
                winreg.CloseKey(key)
        except OSError:
            return False
    return autostart_file().exists()


def set_autostart(enabled: bool) -> bool:
    if IS_MAC:
        try:
            path = autostart_file()
            if not enabled:
                if path.exists():
                    path.unlink()
                return True
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_launchagent_plist(_launch_argv()), encoding="utf-8")
            return True
        except Exception:
            return False

    if IS_MAC:
        return

    if IS_WINDOWS:
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE)
            try:
                if enabled:
                    cmd = " ".join(f'"{a}"' for a in _launch_argv())
                    winreg.SetValueEx(key, _RUN_VALUE, 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, _RUN_VALUE)
                    except FileNotFoundError:
                        pass
            finally:
                winreg.CloseKey(key)
            return True
        except OSError:
            return False

    path = autostart_file()
    try:
        if not enabled:
            if path.exists():
                path.unlink()
            return True
        cmd = " ".join(shlex.quote(a) for a in _launch_argv())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=自律使用电脑\n"
            "Comment=番茄专注、玩机时间控制与长专注锁机\n"
            f"Exec={cmd}\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n",
            encoding="utf-8",
        )
        return True
    except Exception:
        return False


LEGACY_AUTOSTART_FILES = ("phonekeeper-pc.desktop",)
_LEGACY_RUN_VALUE = "PhoneKeeperPC"


def migrate_autostart() -> None:
    if IS_MAC:
        return

    if IS_WINDOWS:
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_ALL_ACCESS)
            try:
                legacy_on = False
                try:
                    winreg.QueryValueEx(key, _LEGACY_RUN_VALUE)
                    legacy_on = True
                except FileNotFoundError:
                    pass
                if legacy_on:
                    try:
                        winreg.DeleteValue(key, _LEGACY_RUN_VALUE)
                    except FileNotFoundError:
                        pass
                    cmd = " ".join(f'"{a}"' for a in _launch_argv())
                    winreg.SetValueEx(key, _RUN_VALUE, 0, winreg.REG_SZ, cmd)
            finally:
                winreg.CloseKey(key)
        except OSError:
            pass
        return

    autodir = Path(os.path.expanduser("~")) / ".config" / "autostart"
    new = autodir / AUTOSTART_FILE
    for legacy_name in LEGACY_AUTOSTART_FILES:
        legacy = autodir / legacy_name
        if not legacy.exists():
            continue
        try:
            text = legacy.read_text(encoding="utf-8", errors="ignore")
            was_on = "X-GNOME-Autostart-enabled=false" not in text
            if was_on and not new.exists():
                set_autostart(True)
            legacy.unlink()
        except Exception:
            pass

    if new.exists():
        try:
            if "不做手机控" in new.read_text(encoding="utf-8", errors="ignore"):
                set_autostart(True)
        except Exception:
            pass


def poweroff() -> bool:
    import subprocess

    if IS_WINDOWS:
        cmds = [["shutdown", "/s", "/t", "0"]]
    elif sys.platform == "darwin":
        cmds = [["osascript", "-e", 'tell application "System Events" to shut down']]
    else:
        cmds = [
            ["systemctl", "poweroff"],
            ["loginctl", "poweroff"],
            ["shutdown", "-h", "now"],
        ]
    for cmd in cmds:
        try:
            r = subprocess.run(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10
            )
            if r.returncode == 0:
                return True
        except Exception:
            continue
    return False


def friendly_app_name(app: str, title: str = "") -> str:
    table = {
        "phonekeeper": "自律使用电脑",
        "comtimekeeper": "自律使用电脑",
        "main.py": "自律使用电脑",
        "main": "自律使用电脑",
        "code": "VS Code",
        "code-oss": "VS Code",
        "chrome": "Chrome",
        "google-chrome": "Chrome",
        "chromium": "Chromium",
        "firefox": "Firefox",
        "msedge": "Edge",
        "microsoft-edge-stable": "Edge",
        "wechat": "微信",
        "weixin": "微信",
        "qq": "QQ",
        "dingtalk": "钉钉",
        "feishu": "飞书",
        "wemeetapp": "腾讯会议",
        "telegram-desktop": "Telegram",
        "discord": "Discord",
        "steam": "Steam",
        "explorer": "资源管理器",
        "nautilus": "文件管理器",
        "dolphin": "文件管理器",
        "thunar": "文件管理器",
        "dde-file-manager": "文件管理器",
        "wezterm": "终端",
        "alacritty": "终端",
        "kitty": "终端",
        "gnome-terminal-server": "终端",
        "konsole": "终端",
        "xfce4-terminal": "终端",
        "windowsterminal": "终端",
        "wt": "终端",
        "deepin-terminal": "终端",
        "bilibili": "哔哩哔哩",
        "cloudmusic": "网易云音乐",
        "qqmusic": "QQ音乐",
        "potplayermini64": "PotPlayer",
        "vlc": "VLC",
        "mpv": "播放器",
        "wps": "WPS",
        "winword": "Word",
        "excel": "Excel",
        "powerpnt": "PowerPoint",
        "notion": "Notion",
        "obsidian": "Obsidian",
        "typora": "Typora",
        "idea64": "IDEA",
        "pycharm64": "PyCharm",
        "photoshop": "Photoshop",
        "douyin": "抖音",
        "weibo": "微博",
        "zhihu": "知乎",
        "dde-control-center": "系统设置",
        "dde-launcher": "启动器",
        "dde-launchpad": "启动器",
        "dde-desktop": "桌面",
        "dde-dock": "任务栏",
        "edge": "Edge",
        "system-monitor": "系统监视器",
        "file-manager": "文件管理器",
        "dde-shell": "任务栏",
        "kwin_x11": "窗口管理器",
        "kwin_wayland": "窗口管理器",
        "kwin": "窗口管理器",
    }
    key = (app or "").lower()
    if key in table:
        return table[key]
    best = ""
    for k in table:
        if len(k) >= 4 and k in key and len(k) > len(best):
            best = k
    if best:
        return table[best]
    if not app:
        return (title or "未知程序")[:24]
    return app[:24]
