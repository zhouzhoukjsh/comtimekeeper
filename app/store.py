# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

APP_DIR_NAME = "ComTimeKeeper"
LEGACY_DIR_NAMES = ("PhoneKeeperPC",)


def data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    p = Path(base) / APP_DIR_NAME
    if not p.exists():
        for old in LEGACY_DIR_NAMES:
            legacy = Path(base) / old
            if legacy.is_dir():
                try:
                    import shutil

                    shutil.copytree(legacy, p)
                except Exception:
                    pass
                break
    p.mkdir(parents=True, exist_ok=True)
    return p


def today_key(d: date | None = None) -> str:
    return (d or date.today()).strftime("%Y-%m-%d")


DEFAULT_STATE = {
    "version": 1,
    "profile": {
        "points": 120,
        "streak": 0,
        "last_checkin": "",
        "total_pomos": 0,
        "total_focus_min": 0,
    },
    "settings": {
        "work_min": 25,
        "rest_min": 5,
        "cycles": 4,
        "skip_cost": 10,
        "pause_cost": 20,
        "idle_sec": 300,
        "manual_total_min": 120,
        "web_aliases": {},
        "motto": "你不需要更努力，只需要少刷一会儿。",
        "goal": "今天专注 2 小时",
        "sound": True,
        "strict": False,
        "whitelist": [],
        "web_whitelist": [],
        "web_grace_sec": 15,
        "sample_sec": 5,
    },
    "supervise": [],
    "sleep": [],
    "app_supervise": [],
    "web_supervise": [],
    "pomo_plans": [],
    "pomodoro_records": [],
    "usage": {},
}


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "data.json")
        self.state: dict = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                self.state = json.loads(self.path.read_text("utf-8"))
            except Exception:
                self.state = json.loads(json.dumps(DEFAULT_STATE))
        else:
            self.state = json.loads(json.dumps(DEFAULT_STATE))
        self._ensure_defaults()

    def _ensure_defaults(self):
        for k, v in DEFAULT_STATE.items():
            if k not in self.state:
                self.state[k] = json.loads(json.dumps(v))
        for k, v in DEFAULT_STATE["settings"].items():
            self.state["settings"].setdefault(k, v)
        for k, v in DEFAULT_STATE["profile"].items():
            self.state["profile"].setdefault(k, v)

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), "utf-8")
            tmp.replace(self.path)
        except Exception:
            pass

    @property
    def settings(self) -> dict:
        return self.state["settings"]

    @property
    def profile(self) -> dict:
        return self.state["profile"]

    def add_points(self, n: int) -> int:
        self.profile["points"] = max(0, int(self.profile.get("points", 0)) + int(n))
        self.save()
        return self.profile["points"]

    def spend_points(self, n: int, what: str = "") -> bool:
        if int(self.profile.get("points", 0)) < n:
            return False
        self.profile["points"] -= n
        self.log_event(f"spend:{what}", -n)
        self.save()
        return True

    def checkin(self) -> tuple[bool, int]:
        t = today_key()
        p = self.profile
        if p.get("last_checkin") == t:
            return False, 0
        y = today_key(date.today() - timedelta(days=1))
        p["streak"] = (p.get("streak") or 0) + 1 if p.get("last_checkin") == y else 1
        p["last_checkin"] = t
        gain = 5 + min(20, p["streak"] * 2)
        p["points"] = int(p.get("points", 0)) + gain
        self.day(t)["checkin"] = True
        self.log_event("checkin", gain)
        self.save()
        return True, gain

    def day(self, key: str | None = None) -> dict:
        key = key or today_key()
        usage = self.state["usage"]
        if key not in usage:
            usage[key] = {
                "apps": {},
                "active": 0,
                "locks": 0,
                "pomos": 0,
                "focus_min": 0,
                "checkin": False,
                "task_use": {},
                "app_use": {},
                "web_use": {},
                "segments": [],
            }
        d = usage[key]
        d.setdefault("apps", {})
        d.setdefault("task_use", {})
        d.setdefault("app_use", {})
        d.setdefault("web_use", {})
        d.setdefault("segments", [])
        for k, v in (("active", 0), ("locks", 0), ("pomos", 0), ("focus_min", 0), ("checkin", False)):
            d.setdefault(k, v)
        return d

    def add_segment(self, kind: str, label: str, ts: float | None = None, gap: float = 4.0,
                    app: str = ""):
        ts = float(ts or time.time())
        segs = self.day()["segments"]
        if segs:
            last = segs[-1]
            last_app = last[4] if len(last) > 4 else ""
            if last[2] == kind and last[3] == label and last_app == app and ts - last[1] <= gap:
                last[1] = int(ts)
                return
            if ts < last[1]:
                ts = last[1]
        segs.append([int(ts), int(ts), kind, label, app])
        if len(segs) > 3000:
            del segs[:-3000]

    def segments(self, day: str | None = None) -> list:
        return self.state["usage"].get(day or today_key(), {}).get("segments", [])

    def add_active(self, seconds: int, app: str | None = None):
        d = self.day()
        d["active"] += max(0, int(seconds))
        if app:
            d["apps"][app] = d["apps"].get(app, 0) + int(seconds)

    def add_lock_count(self, n: int = 1):
        self.day()["locks"] += n

    def add_focus(self, minutes: int, start_ts: float | None = None):
        d = self.day()
        d["pomos"] += 1
        d["focus_min"] += int(minutes)
        self.profile["total_pomos"] = int(self.profile.get("total_pomos", 0)) + 1
        self.profile["total_focus_min"] = int(self.profile.get("total_focus_min", 0)) + int(minutes)
        self.state["pomodoro_records"].insert(
            0,
            {
                "ts": int(start_ts or time.time()),
                "minutes": int(minutes),
                "tag": "",
                "kind": "focus",
            },
        )
        del self.state["pomodoro_records"][200:]
        self.save()

    def recent_days(self, n: int = 7) -> list[tuple[str, int, int]]:
        out = []
        for i in range(n - 1, -1, -1):
            d = date.today() - timedelta(days=i)
            k = today_key(d)
            u = self.state["usage"].get(k, {})
            out.append((k, int(u.get("active", 0)), int(u.get("locks", 0))))
        return out

    def top_apps(self, day: str | None = None, limit: int = 8) -> list[tuple[str, int]]:
        d = self.state["usage"].get(day or today_key(), {})
        apps = d.get("apps", {})
        items = sorted(apps.items(), key=lambda kv: kv[1], reverse=True)
        return [(k, int(v)) for k, v in items[:limit]]

    def log_event(self, kind: str, value: int):
        ev = self.state.setdefault("events", [])
        ev.insert(0, {"ts": int(time.time()), "kind": kind, "value": value})
        del ev[500:]

    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex[:8]

    def add_task(self, kind: str, task: dict) -> dict:
        task.setdefault("id", self.new_id())
        task.setdefault("enabled", True)
        task["updated_at"] = time.time()
        self.state[kind].insert(0, task)
        self.save()
        return task

    def update_task(self, kind: str, task: dict):
        task["updated_at"] = time.time()
        lst = self.state[kind]
        for i, t in enumerate(lst):
            if t.get("id") == task.get("id"):
                lst[i] = task
                break
        self.save()

    def delete_task(self, kind: str, task_id: str):
        self.state[kind] = [t for t in self.state[kind] if t.get("id") != task_id]
        self.save()

    def touch_settings(self) -> None:
        self.settings["settings_updated_at"] = time.time()

    def toggle_task(self, kind: str, task_id: str, enabled: bool):
        for t in self.state[kind]:
            if t.get("id") == task_id:
                t["enabled"] = enabled
        self.save()


def parse_hm(s: str) -> tuple[int, int]:
    try:
        h, m = s.split(":")[:2]
        return int(h), int(m)
    except Exception:
        return 0, 0


def hm_minutes(s: str) -> int:
    h, m = parse_hm(s)
    return h * 60 + m


def in_window(start: str, end: str, weekdays: list[int] | None, now: datetime | None = None) -> bool:
    now = now or datetime.now()
    s = hm_minutes(start)
    e = hm_minutes(end)
    cur = now.hour * 60 + now.minute
    if s == e:
        inside = True
        ref_day = now.weekday()
    elif s < e:
        inside = s <= cur < e
        ref_day = now.weekday()
    else:
        if cur < e:
            inside = True
            ref_day = (now.weekday() - 1) % 7
        elif cur >= s:
            inside = True
            ref_day = now.weekday()
        else:
            inside = False
            ref_day = now.weekday()
    if not inside:
        return False
    if weekdays and ref_day not in weekdays:
        return False
    return True


def window_end_ts(start: str, end: str, now: datetime | None = None) -> float:
    now = now or datetime.now()
    e_h, e_m = parse_hm(end)
    end_dt = now.replace(hour=e_h, minute=e_m, second=0, microsecond=0)
    if end_dt <= now:
        end_dt = end_dt + timedelta(days=1)
    return end_dt.timestamp()


def task_apps(task: dict) -> list[str]:
    apps = [a for a in (task.get("apps") or []) if a]
    if not apps and task.get("app"):
        apps = [task["app"]]
    return apps


def window_start_ts(start: str, weekdays: list[int] | None, now: datetime | None = None) -> float:
    now = now or datetime.now()
    s_h, s_m = parse_hm(start)
    for delta in range(0, 8):
        day = (now + timedelta(days=delta)).date()
        cand = datetime.combine(day, datetime.min.time()).replace(hour=s_h, minute=s_m)
        if cand <= now:
            continue
        if weekdays and cand.weekday() not in weekdays:
            continue
        return cand.timestamp()
    return 0.0


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}小时{m:02d}分"
    if m:
        return f"{m}分{s:02d}秒"
    return f"{s}秒"


def fmt_clock(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
