# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import json
import struct

PORT = 33221
DISCOVER_INTERVAL = 3.0
DEVICE_TTL = 20.0
MAX_FRAME = 4 * 1024 * 1024

T_DISCOVER = "discover"
T_PAIR = "pair"
T_PAIR_OK = "pair_ok"
T_PAIR_DENY = "pair_deny"
T_SYNC = "sync"
T_SYNC_OK = "sync_ok"
T_ERROR = "error"

SYNC_ITEMS = {
    "settings": "设置",
    "tasks": "任务配置",
    "pomodoro": "番茄记录",
    "usage": "使用统计",
    "points": "积分与签到",
}

LOCAL_ONLY_SETTINGS = {
    "device_id", "device_name", "sync_enabled", "sync_items", "sync_auto",
    "trusted_devices", "autostart", "web_aliases",
    "whitelist",
}

LOCAL_ONLY_TASKS = {"app_supervise"}


def encode(obj: dict) -> bytes:
    body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return struct.pack("!I", len(body)) + body


def decode_frame(sock) -> dict | None:
    head = _read_exact(sock, 4)
    if not head:
        return None
    (size,) = struct.unpack("!I", head)
    if size <= 0 or size > MAX_FRAME:
        return None
    body = _read_exact(sock, size)
    if body is None:
        return None
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _read_exact(sock, n: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except OSError:
            return None
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def decode_datagram(data: bytes) -> dict | None:
    if not data or len(data) < 4:
        return None
    (size,) = struct.unpack("!I", data[:4])
    if size <= 0 or size > MAX_FRAME or len(data) < 4 + size:
        return None
    try:
        obj = json.loads(data[4:4 + size].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def device_payload(device_id: str, name: str, version: str) -> dict:
    return {
        "t": T_DISCOVER, "id": device_id, "name": name,
        "ver": version, "port": PORT,
    }
