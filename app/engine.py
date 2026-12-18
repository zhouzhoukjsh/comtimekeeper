# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import time

from PyQt5.QtCore import QObject, pyqtSignal

from .platform_utils import (
    SYSTEM_WHITELIST,
    domain_names,
    foreground_app,
    friendly_app_name,
    idle_seconds,
    is_browser,
    normalize_domain,
)
from .store import Store, in_window, task_apps, today_key, window_end_ts, window_start_ts

REASON_FOCUS = "focus"
REASON_SLEEP = "sleep"
REASON_SUPERVISE = "supervise"
REASON_APP = "app"
REASON_WEB = "web"

POMO_CUSTOM = "custom"
POMO_CYCLE = "cycle"
POMO_TOTAL_MANUAL = "total_manual"
POMO_TOTAL_FIXED = "total_fixed"

POMO_LABELS = {
    POMO_CUSTOM: "自定义轮次",
    POMO_CYCLE: "固定循环",
    POMO_TOTAL_MANUAL: "累计手动休息",
    POMO_TOTAL_FIXED: "累计固定休息",
}


class Engine(QObject):
    changed = pyqtSignal()
    lock_changed = pyqtSignal()
    focus_done = pyqtSignal(int)
    notice = pyqtSignal(str)
    aliases_fetched = pyqtSignal(str, list)

    def __init__(self, store: Store):
        super().__init__()
        self.store = store

        self.mode = "idle"
        self.plan: dict | None = None
        self.focus_start_ts = 0.0
        self.focus_end_ts = 0.0
        self.seg_len = 0
        self.worked_total = 0.0
        self.rest_until = 0.0
        self.rest_total = 0.0
        self.rest_manual = False

        self.lock: dict | None = None
        self.bypass = False

        self.pomo_prompt: dict | None = None
        self.pomo_snooze: dict[str, float] = {}

        self._pending_save = 0
        self._last_sample = 0.0
        self.current_app = ""
        self.current_title = ""
        self.raw_app = ""
        self.idle = 0
        self.last_bypass_ts = 0.0
        self.bypass_hold_until = 0.0
        self.web_offsite_since = 0.0
        self.web_override = False

    @property
    def locked(self) -> bool:
        return self.lock is not None

    @property
    def lock_covering(self) -> bool:
        if not self.locked:
            return False
        if self.web_override:
            return True
        return not self.bypass

    @property
    def is_active_user(self) -> bool:
        return (not self.lock_covering) and self.idle < int(self.store.settings.get("idle_sec", 300))

    def lock_remaining(self) -> int:
        if not self.lock or not self.lock.get("until"):
            return 0
        return max(0, int(self.lock["until"] - time.time()))

    def focus_remaining(self) -> int:
        if self.mode != "focus":
            return 0
        plan = self.plan or {}
        if plan.get("kind") == POMO_TOTAL_MANUAL and plan.get("span"):
            elapsed = time.time() - float(plan.get("start_ts") or time.time())
            return max(0, int(float(plan["span"]) - elapsed))
        if not self.focus_end_ts:
            return int(time.time() - self.focus_start_ts)
        return max(0, int(self.focus_end_ts - time.time()))

    def focus_total_len(self) -> int:
        plan = self.plan or {}
        if plan.get("kind") == POMO_TOTAL_MANUAL and plan.get("span"):
            return int(plan["span"])
        return int(self.seg_len or 0)

    def rest_remaining(self) -> int:
        if self.mode != "rest":
            return 0
        if self.rest_manual:
            return -1
        return max(0, int(self.rest_until - time.time()))

    def plan_progress(self) -> tuple[int, int, str]:
        if not self.plan:
            return 0, 0, ""
        kind = self.plan["kind"]
        if kind in (POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED):
            return int(self.worked_total // 60), 0, "分钟"
        if kind in (POMO_CYCLE, POMO_CUSTOM):
            total = len(self.plan.get("rounds") or [])
            return int(self.plan.get("idx", 0)), max(1, total), "轮"
        if kind == "countup":
            return 0, 0, ""
        return 0, 1, "轮"

    def whitelist(self) -> list[str]:
        return [w for w in (self.store.settings.get("whitelist") or []) if w]

    def _match_whitelist(self, app: str, raw: str = "", extra: list[str] | None = None) -> bool:
        if not app and not raw:
            return False
        hay = f"{app} {raw}".lower()
        pool = [w.lower() for w in (extra if extra is not None else self.whitelist())]
        pool += [w.lower() for w in SYSTEM_WHITELIST]
        names = {(app or "").lower(), (raw or "").lower()}
        for w in pool:
            if not w:
                continue
            if w in names if len(w) < 3 else w in hay:
                return True
        return False

    def web_whitelist(self) -> list[str]:
        return [w for w in (self.store.settings.get("web_whitelist") or []) if w]

    def aliases_for(self, domain: str) -> list[str]:
        table = self.store.settings.get("web_aliases") or {}
        return list(table.get(normalize_domain(domain)) or [])

    def learn_site_alias(self, domain: str, aliases: list[str]):
        d = normalize_domain(domain)
        if not d or not aliases:
            return
        table = self.store.settings.setdefault("web_aliases", {})
        merged = list(dict.fromkeys(list(table.get(d) or []) + list(aliases)))
        if table.get(d) != merged:
            table[d] = merged
            self.store.save()
            self.changed.emit()

    def add_web_whitelist(self, domain: str):
        d = normalize_domain(domain)
        if not d:
            return
        wl = self.store.settings.setdefault("web_whitelist", [])
        if d in wl:
            return
        wl.append(d)
        self.store.touch_settings()
        self.store.save()
        self._learn_alias_async(d)

    def _learn_alias_async(self, domain: str):
        if self.aliases_for(domain):
            return
        import threading

        def work():
            try:
                from .platform_utils import fetch_site_aliases

                names = fetch_site_aliases(domain)
            except Exception:
                names = []
            if names:
                self.aliases_fetched.emit(domain, names)

        threading.Thread(target=work, daemon=True).start()

    def all_web_domains(self) -> list[str]:
        out: list[str] = []
        out += [w for w in (self.store.settings.get("web_whitelist") or []) if w]
        out += [w for w in (self.store.settings.get("supervise_web_whitelist") or []) if w]
        for t in self.store.state.get("web_supervise", []):
            out += [d for d in (t.get("domains") or []) if d]
        return list(dict.fromkeys(out))

    def learn_domains(self, domains) -> None:
        for d in (domains or []):
            if d:
                self._learn_alias_async(d)

    def fill_missing_aliases(self, limit: int = 5):
        todo = [w for w in self.all_web_domains() if not self.aliases_for(w)][:limit]
        if not todo:
            return
        import threading

        def work():
            from .platform_utils import fetch_site_aliases

            for d in todo:
                try:
                    names = fetch_site_aliases(d)
                except Exception:
                    names = []
                if names:
                    self.aliases_fetched.emit(d, names)

        threading.Thread(target=work, daemon=True).start()

    def remove_web_whitelist(self, domain: str):
        wl = self.store.settings.setdefault("web_whitelist", [])
        if domain in wl:
            wl.remove(domain)
            self.store.save()

    def web_page_allowed(self) -> bool:
        if not self.web_whitelist():
            return False
        if not is_browser(self.raw_app, self.current_title):
            return False
        hay = f"{self.current_title or ''} {self.current_app or ''} {self.raw_app or ''}".lower()
        for dm in self.web_whitelist():
            for name in domain_names(dm, self.aliases_for(dm)):
                if name and name in hay:
                    return True
        return False

    def _refresh_web_guard(self, now: float, in_browser: bool):
        if not self.web_whitelist() or not in_browser:
            self.web_offsite_since = 0.0
            self.web_override = False
            return
        if self.web_page_allowed():
            self.bypass = True
            self.last_bypass_ts = now
            self.web_offsite_since = 0.0
            self.web_override = False
            return
        self.bypass = True
        if not self.web_offsite_since:
            self.web_offsite_since = now
        grace = max(1, int(self.store.settings.get("web_grace_sec", 15)))
        if now - self.web_offsite_since >= grace:
            self.bypass = False
            self.web_override = True

    def is_countup(self) -> bool:
        return bool(self.plan) and self.plan.get("kind") == "countup"

    def web_grace_left(self) -> int:
        if not self.locked or not self.web_offsite_since:
            return 0
        grace = max(1, int(self.store.settings.get("web_grace_sec", 15)))
        return max(0, int(self.web_offsite_since + grace - time.time()))

    def sleep_soon(self, within: int = 60) -> dict | None:
        if self.locked or self.mode != "idle":
            return None
        now = time.time()
        best: dict | None = None
        for task in self.store.state.get("sleep", []):
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if in_window(task["start"], task["end"], task.get("weekdays")):
                continue
            start_ts = window_start_ts(task["start"], task.get("weekdays"))
            if not start_ts:
                continue
            left = int(start_ts - now)
            if not (0 < left <= within):
                continue
            if best is None or left < best["left"]:
                best = {
                    "name": task.get("name") or "长专注计划",
                    "left": left,
                    "id": task.get("id", ""),
                }
        return best

    def supervise_status(self) -> dict | None:
        items = self.supervise_statuses()
        return items[0] if items else None

    def supervise_statuses(self) -> list[dict]:
        day = self.store.day()
        out: list[dict] = []
        paused = self.pause_reason()

        for task in self.store.state.get("supervise", []):
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if not in_window(task["start"], task["end"], task.get("weekdays")):
                continue
            used = int(day["task_use"].get(task.get("id", ""), 0))
            if task.get("type") == "total":
                left = int(task.get("total_min", 60)) * 60 - used
                desc = "时段内累计可用"
            else:
                left = int(task.get("play_min", 45)) * 60 - used
                desc = "距离锁机还有"
            out.append({
                "kind": "玩机时间控制",
                "name": task.get("name") or "玩机时间控制",
                "left": max(0, left),
                "desc": desc,
                "id": task.get("id", ""),
                "paused": paused,
            })

        for task in self.store.state.get("app_supervise", []):
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if not in_window(task["start"], task["end"], task.get("weekdays")):
                continue
            if not self._app_matches(task_apps(task), self.current_app, self.raw_app):
                continue
            used = int(day["app_use"].get(task.get("id", ""), 0))
            if task.get("type") == "total":
                left = int(task.get("total_min", 30)) * 60 - used
                desc = "这个应用今天还能用"
            else:
                left = int(task.get("play_min", 20)) * 60 - used
                desc = "这个应用距离锁机还有"
            out.append({
                "kind": "应用时间控制",
                "name": task.get("name") or "应用时间控制，" + " / ".join(task_apps(task)),
                "left": max(0, left),
                "desc": desc,
                "id": task.get("id", ""),
                "paused": paused,
            })

        hay = f"{self.current_title or ''} {self.current_app or ''} {self.raw_app or ''}".lower()
        for task in self.store.state.get("web_supervise", []):
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if not in_window(task["start"], task["end"], task.get("weekdays")):
                continue
            names: list[str] = []
            for dm in task.get("domains") or task.get("sites") or []:
                names.extend(domain_names(dm, self.aliases_for(dm)))
            if not any(n and n in hay for n in names):
                continue
            used = int(day["web_use"].get(task.get("id", ""), 0))
            if task.get("type") == "total":
                left = int(task.get("total_min", 20)) * 60 - used
                desc = "这个网站今天还能看"
            else:
                left = int(task.get("play_min", 10)) * 60 - used
                desc = "这个网站距离锁机还有"
            out.append({
                "kind": "网页时间控制",
                "name": task.get("name") or "网页时间控制",
                "left": max(0, left),
                "desc": desc,
                "id": task.get("id", ""),
                "paused": paused,
            })

        out.sort(key=lambda x: (x["left"], x["name"]))
        return out

    def request_cover(self):
        if not self.locked:
            return
        self.bypass = False
        self.web_override = False
        self.bypass_hold_until = 0.0

    def hold_bypass(self, seconds: float = 5.0):
        now = time.time()
        self.bypass = True
        self.web_override = False
        self.last_bypass_ts = now
        self.bypass_hold_until = now + max(0.0, float(seconds))

    def _is_self_window(self) -> bool:
        raw = (self.raw_app or "").lower()
        return (
            "main.py" in raw
            or "phonekeeper" in raw
            or "comtimekeeper" in raw
            or "自律使用电脑" in (self.current_app or "")
        )

    def _refresh_bypass(self):
        if not self.lock:
            self.bypass = False
            return
        if time.time() < self.bypass_hold_until:
            self.bypass = True
            return
        self.bypass = self._match_whitelist(self.current_app, self.raw_app)
        if self.bypass:
            self.last_bypass_ts = time.time()

    def should_grab_focus(self) -> bool:
        if not self.lock or self.bypass:
            return False
        return time.time() - self.last_bypass_ts > 1.5

    def whitelist_hit(self) -> str:
        pool = [w for w in (self.store.settings.get("supervise_whitelist") or []) if w]
        pool += list(SYSTEM_WHITELIST)
        hay = f"{self.current_app or ''} {self.raw_app or ''}".lower()
        names = {(self.current_app or "").lower(), (self.raw_app or "").lower()}
        for w in pool:
            lw = w.lower()
            if not lw:
                continue
            if (lw in names if len(lw) < 3 else lw in hay):
                return w
        wl = [w for w in (self.store.settings.get("supervise_web_whitelist") or []) if w]
        if wl and is_browser(self.raw_app, self.current_title):
            page = f"{self.current_title or ''} {self.raw_app or ''}".lower()
            for dm in wl:
                for name in domain_names(dm, self.aliases_for(dm)):
                    if name and name in page:
                        return name
        return ""

    def pause_reason(self) -> str:
        if self.lock_covering:
            return "锁机中"
        limit = int(self.store.settings.get("idle_sec", 300))
        if self.idle >= limit:
            minutes = max(1, self.idle // 60)
            return f"键鼠 {minutes} 分钟没动"
        hit = self.whitelist_hit()
        if hit:
            return f"白名单：{hit}"
        return ""

    def on_whitelist_now(self) -> bool:
        return bool(self.whitelist_hit())

    def supervise_page_allowed(self) -> bool:
        wl = [w for w in (self.store.settings.get("supervise_web_whitelist") or []) if w]
        if not wl:
            return False
        if not is_browser(self.raw_app, self.current_title):
            return False
        hay = f"{self.current_title or ''} {self.current_app or ''} {self.raw_app or ''}".lower()
        for dm in wl:
            for name in domain_names(dm, self.aliases_for(dm)):
                if name and name in hay:
                    return True
        return False

    def add_whitelist(self, name: str):
        name = (name or "").strip()
        if not name:
            return
        wl = self.store.settings.setdefault("whitelist", [])
        if name not in wl:
            wl.append(name)
            self.store.save()

    def supervise_whitelist(self) -> list[str]:
        return [w for w in (self.store.settings.get("supervise_whitelist") or []) if w]

    def add_supervise_whitelist(self, name: str):
        name = (name or "").strip()
        if not name:
            return
        wl = self.store.settings.setdefault("supervise_whitelist", [])
        if name not in wl:
            wl.append(name)
            self.store.save()

    def remove_supervise_whitelist(self, name: str):
        wl = self.store.settings.setdefault("supervise_whitelist", [])
        if name in wl:
            wl.remove(name)
            self.store.save()

    def supervise_web_whitelist(self) -> list[str]:
        return [w for w in (self.store.settings.get("supervise_web_whitelist") or []) if w]

    def add_supervise_web_whitelist(self, domain: str):
        d = normalize_domain(domain)
        if not d:
            return
        wl = self.store.settings.setdefault("supervise_web_whitelist", [])
        if d not in wl:
            wl.append(d)
            self.store.touch_settings()
            self.store.save()
            self._learn_alias_async(d)

    def remove_supervise_web_whitelist(self, domain: str):
        wl = self.store.settings.setdefault("supervise_web_whitelist", [])
        if domain in wl:
            wl.remove(domain)
            self.store.save()

    def sync_supervise_whitelist(self) -> tuple[int, int]:
        apps = self.store.settings.setdefault("supervise_whitelist", [])
        sites = self.store.settings.setdefault("supervise_web_whitelist", [])
        added_apps = added_sites = 0
        for name in self.whitelist():
            if name not in apps:
                apps.append(name)
                added_apps += 1
        for domain in self.web_whitelist():
            if domain not in sites:
                sites.append(domain)
                added_sites += 1
        if added_apps or added_sites:
            self.store.save()
        return added_apps, added_sites

    def start_pomodoro(self, kind: str, work_min: int, rest_min: int = 5,
                       cycles: int = 1, total_min: int = 0, rounds: list[dict] | None = None,
                       source_name: str = "", source_id: str = ""):
        if self.locked:
            return
        kind = kind if kind in POMO_LABELS else POMO_CUSTOM
        work_min = max(1, int(work_min))
        rest_min = max(1, int(rest_min))
        cycles = max(1, int(cycles))
        total_min = max(0, int(total_min))
        if kind == POMO_TOTAL_FIXED and total_min <= 0:
            total_min = 60

        if kind == POMO_CUSTOM:
            seq = [
                {"work": max(1, int(r.get("work", work_min))), "rest": max(1, int(r.get("rest", rest_min)))}
                for r in (rounds or [{"work": work_min, "rest": rest_min}])
            ]
        elif kind == POMO_CYCLE:
            seq = [{"work": work_min, "rest": rest_min} for _ in range(cycles)]
        else:
            seq = []

        self.plan = {
            "kind": kind,
            "work": work_min,
            "rest": rest_min,
            "rounds": seq,
            "idx": 0,
            "cycles": len(seq),
            "total": total_min,
            "done": 0,
            "rest_pool": 0.0,
            "rest_used": 0.0,
            "earn": 0,
        }
        if kind == POMO_TOTAL_MANUAL:
            self.plan["earn"] = rest_min
            self.plan["span"] = max(0, int(total_min) * 60)
            self.plan["start_ts"] = time.time()
        elif kind == POMO_TOTAL_FIXED:
            self.plan["rest_pool"] = float(total_min * 60)
        if source_name:
            self.plan["source"] = "plan"
            self.plan["source_name"] = source_name
            self.plan["source_id"] = source_id
        self.worked_total = 0.0
        self._begin_work()
        self.store.save()
        self.changed.emit()

    def _begin_work(self):
        plan = self.plan
        if not plan:
            return
        kind = plan["kind"]
        if kind in (POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED):
            seg = max(60.0, plan["work"] * 60)
            span = float(plan.get("span") or 0)
            if kind == POMO_TOTAL_MANUAL and span:
                left = span - (time.time() - float(plan.get("start_ts") or time.time()))
                seg = max(60.0, min(seg, left))
        else:
            seq = plan.get("rounds") or []
            idx = min(plan.get("idx", 0), len(seq) - 1) if seq else 0
            work = seq[idx]["work"] if seq else plan["work"]
            seg = work * 60

        deadline = float(plan.get("deadline") or 0)
        if deadline:
            left = deadline - time.time()
            if left > 0:
                seg = max(60.0, min(seg, left))

        self.mode = "focus"
        self.seg_len = seg
        self.rest_total = 0.0
        self.focus_start_ts = time.time()
        self.focus_end_ts = self.focus_start_ts + seg
        self.rest_manual = False
        self.rest_until = 0
        lock_name = plan.get("source_name") or "番茄专注"
        rounds = plan.get("rounds") or []
        if len(rounds) > 1:
            idx = min(plan.get("idx", 0), len(rounds) - 1)
            lock_name = f"{lock_name}，第 {idx + 1}/{len(rounds)} 轮"
        self._start_lock(REASON_FOCUS, lock_name, self.focus_end_ts, "", allow_skip=True)

    def start_countup(self):
        if self.locked:
            return
        self.plan = {"kind": "countup", "work": 0, "rest": 0, "rounds": [], "idx": 0,
                     "cycles": 1, "total": 0, "done": 0}
        self.mode = "focus"
        self.seg_len = 0
        self.focus_start_ts = time.time()
        self.focus_end_ts = 0
        self.worked_total = 0.0
        self._start_lock(REASON_FOCUS, "正计时专注", None, "", allow_skip=True)
        self.changed.emit()

    def stop_focus(self, record: bool = True) -> int:
        if self.mode == "idle":
            return 0
        started = self.focus_start_ts
        in_rest = self.mode == "rest"
        if self.mode == "focus":
            elapsed = int((time.time() - self.focus_start_ts) / 60)
        else:
            elapsed = int(self.worked_total / 60)

        if record and in_rest:
            cost = int(self.store.settings.get("skip_cost", 10))
            points = int(self.store.profile.get("points", 0))
            paid = max(0, min(cost, points))
            if paid:
                self.store.add_points(-paid)
                self.store.log_event("quit_in_rest", -paid)
            self.notice.emit(f"休息中结束了番茄，记一次违约（-{paid} 积分）")

        self.mode = "idle"
        self.plan = None
        self.focus_end_ts = 0
        self.rest_until = 0
        self.rest_total = 0.0
        self.rest_manual = False
        if record and elapsed >= 1:
            self.store.add_focus(elapsed, started)
        if self.lock and self.lock["reason"] == REASON_FOCUS:
            self._end_lock(silent=True)
        self.changed.emit()
        return elapsed

    def has_rest_pool(self) -> bool:
        return bool(self.plan) and self.plan.get("kind") in (POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED)

    def rest_pool_minutes(self) -> int:
        if not self.has_rest_pool():
            return 0
        return max(0, int(self.plan.get("rest_pool", 0) // 60))

    def rest_pool_text(self) -> str:
        if not self.has_rest_pool():
            return ""
        left = self.rest_pool_minutes()
        if self.plan.get("kind") == POMO_TOTAL_MANUAL:
            return f"休息 {left} 分钟"
        return f"休息 {left} 分钟"

    def take_rest(self, minutes: int) -> tuple[bool, str]:
        if not self.has_rest_pool():
            return False, "这个番茄没有休息额度"
        if self.mode != "focus":
            return False, "现在不在专注中"
        pool = self.rest_pool_minutes()
        if pool <= 0:
            return False, "休息额度还没攒够，先工作一会儿"
        minutes = max(1, min(int(minutes), pool))

        worked_sec = max(0.0, time.time() - (self.focus_start_ts or time.time()))
        if worked_sec >= 60:
            self.store.add_focus(int(worked_sec // 60), self.focus_start_ts)
            self.worked_total += worked_sec

        self.plan["rest_pool"] = max(0.0, self.plan.get("rest_pool", 0.0) - minutes * 60)
        self.plan["rest_used"] = self.plan.get("rest_used", 0.0) + minutes * 60

        self.mode = "rest"
        self.rest_manual = False
        self.rest_total = float(minutes * 60)
        self.rest_until = time.time() + minutes * 60
        self._end_lock()
        left = self.rest_pool_minutes()
        self.notice.emit(f"休息 {minutes} 分钟，额度还剩 {left} 分钟")
        self.changed.emit()
        self.store.save()
        return True, f"休息 {minutes} 分钟"

    def resume_from_rest(self) -> tuple[bool, str]:
        if self.mode != "rest":
            return False, "现在不在休息中"
        if self.rest_manual:
            return False, "手动休息直接点「继续专注」就行，没有剩余时间"
        left = max(0, int((self.rest_until or 0) - time.time()))
        plan = self.plan
        if not plan:
            self.mode = "idle"
            self.changed.emit()
            return True, "继续专注"

        if self.has_rest_pool():
            plan["rest_pool"] = plan.get("rest_pool", 0.0) + left
            where = "休息额度"
        else:
            plan["carry_rest"] = plan.get("carry_rest", 0.0) + left
            where = "下一次休息"

        self.rest_total = 0.0
        self.rest_until = 0
        self._begin_work()
        if left >= 60:
            msg = f"继续专注，剩下 {left // 60} 分 {left % 60} 秒已加到{where}"
        elif left > 0:
            msg = f"继续专注，剩下 {left} 秒已加到{where}"
        else:
            msg = "继续专注"
        self.notice.emit(msg)
        self.changed.emit()
        self.store.save()
        return True, msg

    def resume_work(self):
        if self.mode != "rest":
            return
        self._begin_work()
        self.notice.emit("继续工作")
        self.changed.emit()

    def _start_lock(self, reason: str, name: str, until: float | None, task_id: str = "", allow_skip: bool = True):
        if self.lock and self.lock.get("reason") == reason and self.lock.get("task_id") == task_id:
            self.lock["until"] = until
            return
        self.lock = {
            "reason": reason,
            "name": name,
            "task_id": task_id,
            "until": until,
            "start": time.time(),
            "allow_skip": allow_skip,
            "app_at_start": self.current_app or "桌面",
        }
        self.bypass = False
        self.bypass_hold_until = 0.0
        self._refresh_bypass()
        self.store.add_lock_count(1)
        self.store.save()
        self.lock_changed.emit()
        self.changed.emit()

    def _end_lock(self, silent: bool = False):
        self.lock = None
        self.bypass = False
        self.bypass_hold_until = 0.0
        self.lock_changed.emit()
        if not silent:
            self.changed.emit()

    def try_skip_lock(self) -> tuple[bool, str]:
        if not self.lock:
            return False, "当前没有锁机"
        cost = int(self.store.settings.get("skip_cost", 10))
        if not self.store.spend_points(cost, "skip_lock"):
            return False, f"积分不足，跳过锁机需要 {cost} 积分"
        name = self.lock["name"]
        reason = self.lock["reason"]
        key = self.lock.get("task_id") or reason
        until = self.lock.get("until") or (time.time() + 30 * 60)
        quiet = self.store.state.setdefault("quiet", {})

        snapshot = None
        if reason == REASON_FOCUS and self.plan:
            import json as _json

            snapshot = _json.loads(_json.dumps(self.plan))
            snapshot["worked_total"] = self.worked_total

        quiet[key] = max(until, time.time() + 60)
        if snapshot:
            self.store.state["skipped"] = {
                "name": name,
                "ts": time.time(),
                "cost": int(cost),
                "refund": max(0, int(cost) - 1),
                "quiet_key": key,
                "plan": snapshot,
            }
        self.store.save()
        self._end_lock()
        if reason == REASON_FOCUS:
            self.mode = "idle"
            self.plan = None
        if snapshot:
            self.notice.emit(f"已消耗 {cost} 积分，跳过「{name}」；想接着做可以去番茄页恢复（退回 {max(0, cost - 1)} 分）")
        else:
            self.notice.emit(f"已消耗 {cost} 积分，跳过「{name}」")
        return True, f"已跳过「{name}」"

    def force_unlock(self, penalty: int = 5) -> str:
        if not self.lock:
            return ""
        name = self.lock.get("name") or "锁机"
        key = self.lock.get("task_id") or self.lock.get("reason", "")
        until = self.lock.get("until") or (time.time() + 30 * 60)
        quiet = self.store.state.setdefault("quiet", {})
        quiet[key] = max(until, time.time() + 60)
        self.store.add_points(-penalty)
        self.store.log_event("panic_exit", -penalty)
        self.store.save()
        self._end_lock()
        if self.mode in ("focus", "rest"):
            self.mode = "idle"
            self.plan = None
        return name

    def skipped_info(self) -> dict | None:
        info = self.store.state.get("skipped") or {}
        if not info or not info.get("plan"):
            return None
        if time.time() - float(info.get("ts", 0)) > 2 * 3600:
            return None
        return info

    def restore_skipped(self) -> tuple[bool, str]:
        info = self.skipped_info()
        if not info:
            return False, "没有可恢复的番茄"
        if self.locked:
            msg = "正在锁机，先结束当前这一轮"
            self.notice.emit(msg)
            return False, msg
        if self.mode in ("focus", "countup"):
            msg = "已有番茄在进行中，先结束它再恢复"
            self.notice.emit(msg)
            return False, msg

        refund = int(info.get("refund", 0))
        if refund > 0:
            self.store.add_points(refund)
            self.store.log_event("restore_skip", refund)

        key = info.get("quiet_key") or ""
        if key:
            self.store.state.get("quiet", {}).pop(key, None)

        plan = dict(info.get("plan") or {})
        self.store.state["skipped"] = {}
        if plan.get("kind") not in POMO_LABELS:
            self.store.save()
            self.changed.emit()
            return True, f"已恢复，退回 {refund} 积分"

        self.plan = plan
        self.plan["finishing"] = False
        self.worked_total = float(plan.get("worked_total") or 0)
        self._begin_work()
        name = info.get("name") or "番茄"
        self.notice.emit(f"已恢复「{name}」，退回 {refund} 积分")
        self.store.save()
        self.changed.emit()
        return True, f"已恢复「{name}」，退回 {refund} 积分"

    def _is_quiet(self, key: str) -> bool:
        quiet = self.store.state.get("quiet") or {}
        until = quiet.get(key, 0)
        if until and time.time() < until:
            return True
        if until:
            quiet.pop(key, None)
        return False

    def _finish_plan(self, msg: str = "番茄完成，辛苦了"):
        self._end_lock(silent=True)
        self.mode = "idle"
        self.plan = None
        self.rest_total = 0.0
        self.notice.emit(msg)
        self.changed.emit()

    def _after_work(self):
        plan = self.plan
        if not plan:
            self.mode = "idle"
            self.changed.emit()
            return

        worked = max(1, int((time.time() - self.focus_start_ts) / 60))
        started = self.focus_start_ts
        self.store.add_focus(worked, started)
        self.focus_done.emit(worked)
        self.worked_total += self.seg_len or worked * 60

        kind = plan["kind"]
        if kind in (POMO_TOTAL_MANUAL, POMO_TOTAL_FIXED):
            plan["done"] = plan.get("done", 0) + 1
            earned = int(plan.get("earn", 0))
            if earned:
                plan["rest_pool"] = plan.get("rest_pool", 0.0) + earned * 60
            span = float(plan.get("span") or 0)
            if kind == POMO_TOTAL_MANUAL and span:
                elapsed = time.time() - float(plan.get("start_ts") or time.time())
                if elapsed >= span - 1:
                    self._finish_plan("到设定总时长了，收工")
                    return
            self._begin_work()
            if earned:
                self.notice.emit(
                    f"攒下 {earned} 分钟休息，现在可休息 {int(plan.get('rest_pool', 0) // 60)} 分钟"
                )
            self.changed.emit()
            return

        self._end_lock(silent=True)
        if kind in (POMO_CUSTOM, POMO_CYCLE):
            seq = plan.get("rounds") or []
            cur = seq[plan["idx"]] if plan["idx"] < len(seq) else {"rest": plan["rest"]}
            rest_min = int(cur.get("rest", plan["rest"]))
            carry = float(plan.pop("carry_rest", 0.0) or 0.0)
            plan["idx"] = plan.get("idx", 0) + 1
            plan["done"] = plan["idx"]
            plan["finishing"] = plan["idx"] >= len(seq)
            self.mode = "rest"
            self.rest_manual = False
            self.rest_total = float(rest_min * 60) + carry
            self.rest_until = time.time() + self.rest_total
            extra = f"（含上次提前结束攒下的 {int(carry // 60)} 分 {int(carry % 60)} 秒）" if carry else ""
            self.notice.emit(f"休息 {rest_min} 分钟{extra}，休息期间不锁屏")
            self.changed.emit()
            return

        self.changed.emit()

    def _after_rest(self):
        plan = self.plan
        if not plan or plan.get("finishing"):
            self.mode = "idle"
            self.plan = None
            self.rest_total = 0.0
            self.notice.emit("番茄完成，辛苦了")
            self.changed.emit()
            return
        self._begin_work()
        self.notice.emit("继续工作")
        self.changed.emit()

    def _check_pomo_plans(self, now_ts: float):
        if self.pomo_prompt:
            p = self.pomo_prompt["plan"]
            if (self.mode != "idle" or self.locked
                    or not in_window(p["start"], p["end"], p.get("weekdays"))):
                self.pomo_prompt = None
                self.changed.emit()

        if self.mode != "idle" or self.locked:
            return
        fired = self.store.state.setdefault("pomo_plan_fired", {})
        today = today_key()
        for plan in self.store.state.get("pomo_plans", []):
            if not plan.get("enabled"):
                continue
            if not in_window(plan["start"], plan["end"], plan.get("weekdays")):
                continue
            pid = plan.get("id", "")
            if fired.get(pid) == today:
                continue
            if self.pomo_prompt and self.pomo_prompt["id"] == pid:
                continue
            if plan.get("trigger", "auto") == "ask":
                if self.pomo_prompt:
                    continue
                if now_ts < self.pomo_snooze.get(pid, 0):
                    continue
                self.pomo_prompt = {
                    "id": pid,
                    "name": plan.get("name") or "定时番茄",
                    "plan": plan,
                    "ts": now_ts,
                }
                self.notice.emit(f"定时番茄「{self.pomo_prompt['name']}」到点了，要现在开始吗")
                self.changed.emit()
                return
            fired[pid] = today
            self.notice.emit(f"定时番茄「{plan.get('name')}」开始")
            self._start_plan(plan)
            self.store.save()
            return

    def _start_plan(self, plan: dict):
        kind = plan.get("kind") or (POMO_CYCLE if int(plan.get("cycles", 1)) > 1 else POMO_CUSTOM)
        self.start_pomodoro(
            kind,
            int(plan.get("work_min", 25)),
            int(plan.get("rest_min", 5)),
            int(plan.get("cycles", 1)),
            int(plan.get("total_min", 0)),
            rounds=plan.get("rounds") or [],
            source_name=plan.get("name") or "定时番茄",
            source_id=plan.get("id", ""),
        )
        end_ts = 0.0
        if plan.get("end"):
            end_ts = window_end_ts(plan["start"], plan["end"])
        if end_ts and self.plan:
            self.plan["deadline"] = end_ts
            if kind == POMO_TOTAL_MANUAL:
                self.plan["span"] = max(60, int(end_ts - float(self.plan.get("start_ts") or time.time())))

    def run_plan_now(self, plan: dict) -> bool:
        if self.mode != "idle" or self.locked:
            self.notice.emit("现在有番茄或锁机在进行中，先结束它")
            return False
        pid = plan.get("id", "")
        if pid:
            self.store.state.setdefault("pomo_plan_fired", {})[pid] = today_key()
            self.pomo_snooze.pop(pid, None)
            self.store.state.get("quiet", {}).pop(pid, None)
        self.notice.emit(f"定时番茄「{plan.get('name') or '定时番茄'}」开始")
        self._start_plan(plan)
        self.store.save()
        return True

    def run_pending_pomodoro(self) -> bool:
        p = self.pomo_prompt
        if not p:
            return False
        if self.mode != "idle" or self.locked:
            self.notice.emit("现在有番茄或锁机在进行中，先结束它")
            return False
        self.store.state.setdefault("pomo_plan_fired", {})[p["id"]] = today_key()
        self.pomo_prompt = None
        self.pomo_snooze.pop(p["id"], None)
        self.notice.emit(f"定时番茄「{p['name']}」开始")
        self._start_plan(p["plan"])
        self.store.save()
        return True

    def snooze_pending_pomodoro(self, minutes: int) -> bool:
        p = self.pomo_prompt
        if not p:
            return False
        minutes = max(1, int(minutes))
        self.pomo_snooze[p["id"]] = time.time() + minutes * 60
        self.pomo_prompt = None
        self.notice.emit(f"「{p['name']}」延后 {minutes} 分钟提醒")
        self.changed.emit()
        return True

    def tick(self):
        now = time.time()
        self._update_presence(now)

        if self.mode == "focus" and self.plan and self.plan.get("deadline"):
            if now >= float(self.plan["deadline"]):
                self._finish_plan("到触发时段结束时间了，收工")
                return

        if self.mode == "focus" and self.focus_end_ts and now >= self.focus_end_ts:
            self._after_work()

        if self.mode == "rest" and not self.rest_manual and self.rest_until and now >= self.rest_until:
            self._after_rest()

        if self.lock and self.lock["reason"] != REASON_FOCUS and self.lock.get("until") and now >= self.lock["until"]:
            name = self.lock["name"]
            self._end_lock()
            self.notice.emit(f"「{name}」已结束，可以继续使用电脑了")

        self._check_pomo_plans(now)

        if self.locked:
            self.changed.emit()
            return

        for task in self.store.state["sleep"]:
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if in_window(task["start"], task["end"], task.get("weekdays")):
                self._start_lock(
                    REASON_SLEEP,
                    task.get("name") or "长专注计划",
                    window_end_ts(task["start"], task["end"]),
                    task.get("id", ""),
                )
                return

        if self.is_active_user and not self.on_whitelist_now():
            day = self.store.day()
            for task in self.store.state["supervise"]:
                if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                    continue
                if not in_window(task["start"], task["end"], task.get("weekdays")):
                    continue
                tid = task.get("id", "")
                used = day["task_use"].get(tid, 0) + 1
                day["task_use"][tid] = used
                if task.get("type") == "total":
                    limit = int(task.get("total_min", 60)) * 60
                    if used >= limit:
                        self._start_lock(
                            REASON_SUPERVISE,
                            task.get("name") or "累计玩机限制",
                            window_end_ts(task["start"], task["end"]),
                            tid,
                        )
                        return
                else:
                    play = int(task.get("play_min", 45)) * 60
                    if used >= play:
                        day["task_use"][tid] = 0
                        self._start_lock(
                            REASON_SUPERVISE,
                            task.get("name") or "连续玩机限制",
                            time.time() + int(task.get("rest_min", 5)) * 60,
                            tid,
                        )
                        return

            app = self.current_app
            if app:
                for task in self.store.state.get("app_supervise", []):
                    if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                        continue
                    if not in_window(task["start"], task["end"], task.get("weekdays")):
                        continue
                    if not self._app_matches(task_apps(task), app, self.raw_app):
                        continue
                    tid = task.get("id", "")
                    used = day["app_use"].get(tid, 0) + 1
                    day["app_use"][tid] = used
                    if task.get("type") == "total":
                        limit = int(task.get("total_min", 30)) * 60
                        if used >= limit:
                            self._start_lock(
                                REASON_APP,
                                task.get("name") or f"{app} 用量限制",
                                window_end_ts(task["start"], task["end"]),
                                tid,
                            )
                            return
                    else:
                        play = int(task.get("play_min", 20)) * 60
                        if used >= play:
                            day["app_use"][tid] = 0
                            self._start_lock(
                                REASON_APP,
                                task.get("name") or f"{app} 连续使用限制",
                                time.time() + int(task.get("rest_min", 5)) * 60,
                                tid,
                            )
                            return

            self._check_web_supervise(day)
            if self.locked:
                return
        self.changed.emit()

    def _check_web_supervise(self, day: dict):
        if not is_browser(self.raw_app, self.current_title):
            return
        hay = f"{self.current_title or ''} {self.current_app or ''} {self.raw_app or ''}".lower()
        for task in self.store.state.get("web_supervise", []):
            if not task.get("enabled") or self._is_quiet(task.get("id", "")):
                continue
            if not in_window(task["start"], task["end"], task.get("weekdays")):
                continue
            domains = task.get("domains") or task.get("sites") or []
            names: list[str] = []
            for dm in domains:
                names.extend(domain_names(dm, self.aliases_for(dm)))
            if not names:
                continue
            hit = next((n for n in names if n and n in hay), "")
            if not hit:
                continue
            tid = task.get("id", "")
            used = day["web_use"].get(tid, 0) + 1
            day["web_use"][tid] = used
            if task.get("type") == "total":
                limit = int(task.get("total_min", 20)) * 60
                if used >= limit:
                    self._start_lock(
                        REASON_WEB,
                        task.get("name") or f"网页时间控制，{hit}",
                        window_end_ts(task["start"], task["end"]),
                        tid,
                    )
                    return
            else:
                play = int(task.get("play_min", 10)) * 60
                if used >= play:
                    day["web_use"][tid] = 0
                    self._start_lock(
                        REASON_WEB,
                        task.get("name") or f"网页时间控制，{hit}",
                        time.time() + int(task.get("rest_min", 5)) * 60,
                        tid,
                    )
                    return

    @staticmethod
    def _app_matches(pattern, app: str, raw: str = "") -> bool:
        if isinstance(pattern, (list, tuple)):
            return not pattern or any(Engine._app_matches(p, app, raw) for p in pattern)
        if not pattern:
            return True
        p = pattern.strip().lower()
        for target in (app.lower(), (raw or "").lower()):
            if target and (p in target or target in p):
                return True
        return False

    def _update_presence(self, now: float):
        try:
            self.idle = idle_seconds()
        except Exception:
            self.idle = 0

        app_name = ""
        title = ""
        raw = ""
        try:
            info = foreground_app()
            if info:
                raw = info[0] or ""
                title = info[1] or ""
                app_name = friendly_app_name(info[0], info[1])
        except Exception:
            app_name = ""
        self.current_app = app_name
        self.current_title = title
        self.raw_app = raw

        idle_limit = int(self.store.settings.get("idle_sec", 300))
        in_browser = is_browser(self.raw_app, self.current_title)
        if not self.locked:
            self.bypass = False
            self.web_offsite_since = 0.0
            self.web_override = False
            self.bypass_hold_until = 0.0
        elif self._is_self_window():
            pass
        else:
            self._refresh_bypass()
            self._refresh_web_guard(now, in_browser)

        if self.lock_covering:
            self.store.add_segment(
                "lock", self.lock["name"], now,
                app=self.lock.get("app_at_start") or app_name or "桌面",
            )
        elif self.idle >= idle_limit:
            self.store.add_segment("idle", "离开", now, app=app_name or "桌面")
        else:
            self.store.add_segment("app", app_name or "桌面", now)

        if self.lock_covering or self.idle >= idle_limit:
            return
        if now - self._last_sample < 1.0:
            return
        self._last_sample = now
        self.store.add_active(1, app_name or "桌面")
        self._pending_save += 1
        if self._pending_save >= 20:
            self._pending_save = 0
            self.store.save()

    def flush(self):
        self.store.save()

    def summary(self) -> dict:
        d = self.store.day()
        return {
            "active": int(d.get("active", 0)),
            "locks": int(d.get("locks", 0)),
            "pomos": int(d.get("pomos", 0)),
            "focus_min": int(d.get("focus_min", 0)),
            "points": int(self.store.profile.get("points", 0)),
            "streak": int(self.store.profile.get("streak", 0)),
            "checked": bool(self.store.profile.get("last_checkin") == today_key()),
        }

    def active_task_text(self) -> str:
        if self.mode == "focus":
            return "专注中，锁屏"
        if self.mode == "rest":
            return "休息中"
        if self.lock:
            if self.bypass:
                return "锁机中，白名单放行"
            return f"锁机中，{self.lock['name']}"
        for task in self.store.state["supervise"]:
            if task.get("enabled") and in_window(task["start"], task["end"], task.get("weekdays")):
                return f"时间控制中，{task.get('name')}"
        for task in self.store.state.get("app_supervise", []):
            if task.get("enabled") and in_window(task["start"], task["end"], task.get("weekdays")):
                return "应用时间控制，" + " / ".join(task_apps(task))
        for task in self.store.state.get("web_supervise", []):
            if task.get("enabled") and in_window(task["start"], task["end"], task.get("weekdays")):
                return f"网页时间控制，{task.get('name')}"
        return "自由使用"
