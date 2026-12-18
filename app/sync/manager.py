# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import socket
import threading
import time
import uuid

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from .. import __version__
from ..store import Store
from . import merge as mg
from . import net
from .protocol import (
    DEVICE_TTL,
    LOCAL_ONLY_SETTINGS,
    LOCAL_ONLY_TASKS,
    decode_datagram,
    T_ERROR,
    T_PAIR,
    T_PAIR_DENY,
    T_PAIR_OK,
    T_SYNC,
    T_SYNC_OK,
    device_payload,
)


class SyncManager(QObject):
    devices_changed = pyqtSignal(list)
    pair_requested = pyqtSignal(dict)
    sync_done = pyqtSignal(str, bool, str)
    apply_requested = pyqtSignal()
    running_changed = pyqtSignal(bool)

    def __init__(self, store: Store, device_name: str = ""):
        super().__init__()
        self.store = store
        s = store.settings
        if not s.get("device_id"):
            s["device_id"] = uuid.uuid4().hex
        if not s.get("device_name"):
            s["device_name"] = device_name or socket.gethostname() or "本机"
        s.setdefault("sync_items", ["settings", "tasks", "pomodoro", "usage"])
        s.setdefault("sync_auto", True)
        s.setdefault("trusted_devices", {})
        s.setdefault("sync_enabled", False)

        self._devices: dict[str, dict] = {}
        self._stop = threading.Event()
        self._discovery: net.Discovery | None = None
        self._server: net.Server | None = None
        self._lock = threading.RLock()
        self._pair_ev = threading.Event()
        self._pair_ok = False
        self._apply_items: list[str] = []
        self._apply_payload: dict = {}
        self._apply_result: dict = {}
        self._apply_ev = threading.Event()
        self.apply_requested.connect(self._on_apply)

        self._tick = QTimer(self)
        self._tick.setInterval(3000)
        self._tick.timeout.connect(self._sweep)

        self._auto = QTimer(self)
        self._auto.setInterval(300_000)
        self._auto.timeout.connect(self._auto_sync)

    @property
    def device_id(self) -> str:
        return self.store.settings.get("device_id", "")

    @property
    def device_name(self) -> str:
        return self.store.settings.get("device_name", "本机")

    def trusted(self) -> dict:
        return self.store.settings.setdefault("trusted_devices", {})

    def enabled(self) -> bool:
        return bool(self.store.settings.get("sync_enabled"))

    def start(self) -> None:
        if self._discovery or not self.enabled():
            return
        payload = device_payload(self.device_id, self.device_name, __version__)
        self._discovery = net.Discovery(self._on_packet)
        self._discovery.start(payload)
        self._server = net.Server(self._handle)
        self._server.start()
        self._tick.start()
        if self.store.settings.get("sync_auto"):
            self._auto.start()
        self.running_changed.emit(True)

    def stop(self) -> None:
        self._tick.stop()
        self._auto.stop()
        if self._discovery:
            self._discovery.stop()
            self._discovery = None
        if self._server:
            self._server.stop()
            self._server = None
        self._devices.clear()
        self.devices_changed.emit([])
        self.running_changed.emit(False)

    def restart(self) -> None:
        self.stop()
        self.start()

    def _on_packet(self, data: bytes, ip: str) -> None:
        msg = decode_datagram(data)
        if msg is None:
            return
        if not isinstance(msg, dict):
            return
        if msg.get("t") not in (None, "discover"):
            return
        did = msg.get("id")
        if not did or did == self.device_id:
            return
        with self._lock:
            self._devices[did] = {
                "id": did,
                "name": msg.get("name") or "未知设备",
                "ip": ip,
                "ver": msg.get("ver") or "",
                "seen": time.time(),
            }
        self._emit_devices()

    def _sweep(self) -> None:
        now = time.time()
        changed = False
        with self._lock:
            for did in list(self._devices):
                if now - self._devices[did]["seen"] > DEVICE_TTL:
                    self._devices.pop(did, None)
                    changed = True
        if changed:
            self._emit_devices()

    def _emit_devices(self) -> None:
        with self._lock:
            rows = []
            trusted = self.trusted()
            for d in self._devices.values():
                item = dict(d)
                item["trusted"] = d["id"] in trusted
                rows.append(item)
            for did, rec in trusted.items():
                if did in self._devices:
                    continue
                rows.append({
                    "id": did, "name": rec.get("name", "已配对设备"),
                    "ip": "", "ver": rec.get("ver", ""), "seen": 0,
                    "trusted": True, "offline": True,
                })
        rows.sort(key=lambda r: (not r["trusted"], r["name"]))
        self.devices_changed.emit(rows)

    def _handle(self, req: dict, ip: str) -> dict:
        t = req.get("t")
        if t == T_PAIR:
            return self._handle_pair(req, ip)
        if t == T_SYNC:
            return self._handle_sync(req, ip)
        return {"t": T_ERROR, "msg": "未知请求"}

    def _handle_pair(self, req: dict, ip: str) -> dict:
        did = req.get("id")
        if not did:
            return {"t": T_PAIR_DENY}
        if self._pair_ev.is_set():
            return {"t": T_PAIR_DENY}
        self._pair_ev.clear()
        self._pair_ok = False
        self.pair_requested.emit(dict(req, ip=ip))
        ok = self._pair_ev.wait(60)
        if not (ok and self._pair_ok):
            return {"t": T_PAIR_DENY}
        token = uuid.uuid4().hex
        trusted = self.trusted()
        trusted[did] = {
            "name": req.get("name") or "已配对设备",
            "ver": req.get("ver") or "",
            "token": token,
            "paired_at": int(time.time()),
        }
        self.store.save()
        self._emit_devices()
        return {
            "t": T_PAIR_OK, "token": token, "id": self.device_id,
            "name": self.device_name, "ver": __version__,
        }

    def answer_pair(self, allow: bool) -> None:
        self._pair_ok = allow
        self._pair_ev.set()

    def _handle_sync(self, req: dict, ip: str) -> dict:
        did = req.get("id") or ""
        rec = self.trusted().get(did)
        if not rec or rec.get("token") != req.get("token"):
            return {"t": T_ERROR, "msg": "未配对或凭证失效"}
        items = [i for i in (req.get("items") or []) if isinstance(i, str)]
        payload = req.get("payload") or {}
        merged = self._apply_blocking(items, payload)
        return {"t": T_SYNC_OK, "items": items, "payload": merged}

    def _apply_blocking(self, items: list[str], payload: dict) -> dict:
        self._apply_items = items
        self._apply_payload = payload
        self._apply_result = {}
        self._apply_ev.clear()
        self.apply_requested.emit()
        if not self._apply_ev.wait(15):
            return {}
        return self._apply_result

    def _on_apply(self) -> None:
        try:
            self._apply_result = self._merge_into_local(self._apply_items, self._apply_payload)
        finally:
            self._apply_ev.set()

    def collect(self, items: list[str]) -> dict:
        st = self.store
        out: dict = {}
        if "settings" in items:
            out["settings"] = {
                k: v for k, v in st.settings.items() if k not in LOCAL_ONLY_SETTINGS
            }
        if "tasks" in items:
            out["tasks"] = {
                k: st.state.get(k, [])
                for k in ("supervise", "web_supervise", "sleep", "pomo_plans")
                if k not in LOCAL_ONLY_TASKS
            }
        if "pomodoro" in items:
            out["pomodoro"] = st.state.get("pomodoro_records", [])
        if "usage" in items:
            out["usage"] = st.state.get("usage", {})
        if "points" in items:
            out["points"] = dict(st.state.get("profile", {}))
        return out

    def _merge_into_local(self, items: list[str], payload: dict) -> dict:
        st = self.store
        if "settings" in items and isinstance(payload.get("settings"), dict):
            merged = mg.merge_settings(st.settings, payload["settings"], items)
            st.settings.clear()
            st.settings.update(merged)
        if "tasks" in items and isinstance(payload.get("tasks"), dict):
            for key in ("supervise", "web_supervise", "sleep", "pomo_plans"):
                if key in LOCAL_ONLY_TASKS:
                    continue
                if key in payload["tasks"]:
                    st.state[key] = mg.merge_task_lists(
                        st.state.get(key, []), payload["tasks"][key]
                    )
        if "pomodoro" in items and isinstance(payload.get("pomodoro"), list):
            st.state["pomodoro_records"] = mg.merge_records(
                st.state.get("pomodoro_records", []), payload["pomodoro"]
            )
        if "usage" in items and isinstance(payload.get("usage"), dict):
            st.state["usage"] = mg.merge_usage(
                st.state.get("usage", {}), payload["usage"]
            )
        if "points" in items and isinstance(payload.get("points"), dict):
            st.state["profile"] = mg.merge_profile(
                st.state.get("profile", {}), payload["points"]
            )
        st.save()
        return self.collect(items)

    def pair(self, device_id: str) -> None:
        dev = self._devices.get(device_id)
        if not dev or not dev.get("ip"):
            self.sync_done.emit(device_id, False, "设备不在线")
            return
        threading.Thread(target=self._do_pair, args=(dev,), daemon=True).start()

    def _do_pair(self, dev: dict) -> None:
        req = {"t": T_PAIR, "id": self.device_id,
               "name": self.device_name, "ver": __version__}
        resp = net.request(dev["ip"], req, timeout=70)
        if not resp or resp.get("t") != T_PAIR_OK:
            msg = "对方拒绝了" if resp and resp.get("t") == T_PAIR_DENY else "配对失败，对方可能没开同步"
            self.sync_done.emit(dev["id"], False, msg)
            return
        trusted = self.trusted()
        trusted[dev["id"]] = {
            "name": resp.get("name") or dev["name"],
            "ver": resp.get("ver") or "",
            "token": resp.get("token"),
            "paired_at": int(time.time()),
        }
        self.store.save()
        self.sync_done.emit(dev["id"], True, f"已配对「{trusted[dev['id']]['name']}」")
        self._emit_devices()

    def sync_now(self, device_id: str) -> None:
        threading.Thread(target=self._do_sync, args=(device_id,), daemon=True).start()

    def _do_sync(self, device_id: str) -> None:
        rec = self.trusted().get(device_id)
        if not rec:
            self.sync_done.emit(device_id, False, "还没配对")
            return
        dev = self._devices.get(device_id) or {}
        ip = dev.get("ip")
        if not ip:
            self.sync_done.emit(device_id, False, "设备不在线")
            return
        items = list(self.store.settings.get("sync_items") or [])
        if not items:
            self.sync_done.emit(device_id, False, "还没选要同步的内容")
            return
        payload = self.collect(items)
        resp = net.request(ip, {
            "t": T_SYNC, "id": self.device_id, "token": rec.get("token"),
            "items": items, "payload": payload,
        }, timeout=120)
        if not resp or resp.get("t") != T_SYNC_OK:
            msg = "同步失败"
            if resp and resp.get("msg"):
                msg = f"同步失败：{resp['msg']}"
            self.sync_done.emit(device_id, False, msg)
            return
        self._apply_items = items
        self._apply_payload = resp.get("payload") or {}
        self._apply_ev.clear()
        self._apply_result = {}
        self.apply_requested.emit()
        self._apply_ev.wait(15)
        rec["last_sync"] = int(time.time())
        self.store.save()
        self.sync_done.emit(device_id, True, f"已和「{rec.get('name')}」同步")

    def unpair(self, device_id: str) -> None:
        trusted = self.trusted()
        if device_id in trusted:
            trusted.pop(device_id)
            self.store.save()
            self._emit_devices()

    def _auto_sync(self) -> None:
        if not self.enabled() or not self.store.settings.get("sync_auto"):
            return
        for did, rec in list(self.trusted().items()):
            dev = self._devices.get(did)
            if dev and dev.get("ip"):
                self._do_sync(did)
                break
