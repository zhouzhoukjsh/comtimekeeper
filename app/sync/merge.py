# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

from datetime import date


def merge_settings(local: dict, remote: dict, items: list[str]) -> dict:
    from .protocol import LOCAL_ONLY_SETTINGS

    remote = remote or {}
    l_ts = float(local.get("settings_updated_at") or 0)
    r_ts = float(remote.get("settings_updated_at") or 0)
    base = local if l_ts >= r_ts else remote
    out = {}
    for k, v in base.items():
        if k in LOCAL_ONLY_SETTINGS:
            continue
        out[k] = v
    for k in LOCAL_ONLY_SETTINGS:
        if k in local:
            out[k] = local[k]
    out["settings_updated_at"] = max(l_ts, r_ts)
    return out


def merge_task_lists(local: list, remote: list) -> list:
    out = {}
    for t in local or []:
        if isinstance(t, dict) and t.get("id"):
            out[t["id"]] = t
    for t in remote or []:
        if not isinstance(t, dict) or not t.get("id"):
            continue
        tid = t["id"]
        cur = out.get(tid)
        if cur is None:
            out[tid] = t
        elif float(t.get("updated_at") or 0) > float(cur.get("updated_at") or 0):
            out[tid] = t
    rows = list(out.values())
    rows.sort(key=lambda r: float(r.get("updated_at") or 0), reverse=True)
    return rows


def merge_usage(local: dict, remote: dict) -> dict:
    out = {}
    for src in (local or {}, remote or {}):
        for day, apps in src.items():
            if not isinstance(apps, dict):
                continue
            slot = out.setdefault(day, {})
            for app, sec in apps.items():
                try:
                    sec = float(sec)
                except (TypeError, ValueError):
                    continue
                slot[app] = max(slot.get(app, 0.0), sec)
    return out


def merge_records(local: list, remote: list) -> list:
    out = []
    seen = set()
    for rec in list(local or []) + list(remote or []):
        if not isinstance(rec, dict):
            continue
        rid = rec.get("id") or (
            f"{rec.get('day')}-{rec.get('start')}-{rec.get('minutes')}"
        )
        if rid in seen:
            continue
        seen.add(rid)
        out.append(rec)
    out.sort(key=lambda r: str(r.get("day") or ""), reverse=True)
    return out


def merge_profile(local: dict, remote: dict) -> dict:
    out = dict(local or {})
    for k, v in (remote or {}).items():
        if isinstance(v, (int, float)) and isinstance(out.get(k), (int, float)):
            out[k] = max(out[k], v)
        elif isinstance(v, str) and isinstance(out.get(k), str):
            if v > out[k]:
                out[k] = v
        elif k not in out:
            out[k] = v
    return out


def merge_day_local(local: dict, remote: dict) -> dict:
    out = {}
    for src in (local or {}, remote or {}):
        for day, payload in src.items():
            if not isinstance(payload, dict):
                continue
            slot = out.setdefault(day, {})
            for k, v in payload.items():
                if isinstance(v, (int, float)):
                    slot[k] = max(float(slot.get(k, 0) or 0), float(v))
                elif isinstance(v, dict):
                    inner = slot.setdefault(k, {})
                    for kk, vv in v.items():
                        if isinstance(vv, (int, float)):
                            inner[kk] = max(float(inner.get(kk, 0) or 0), float(vv))
    return out


def today() -> str:
    return date.today().strftime("%Y-%m-%d")
