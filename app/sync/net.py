# ZhouSys提醒您，本程序由AI生成
from __future__ import annotations

import ipaddress
import select
import socket
import threading
import time

from .protocol import (
    DISCOVER_INTERVAL,
    PORT,
    decode_frame,
    encode,
)


def private_ips() -> list[str]:
    found: set[str] = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            found.add(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in found if is_private(ip))


def is_private(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return addr.is_private and not addr.is_loopback and not addr.is_link_local


def broadcast_addr(ip: str) -> str:
    parts = ip.split(".")
    if len(parts) != 4:
        return "255.255.255.255"
    return ".".join(parts[:3] + ["255"])


class Discovery:

    def __init__(self, on_packet):
        self.on_packet = on_packet
        self._socks: list[socket.socket] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._owner = ""

    def start(self, payload: dict) -> None:
        self._owner = payload.get("id", "")
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.bind(("0.0.0.0", PORT))
            s.setblocking(False)
            self._socks.append(s)
        except OSError:
            return
        self._payload = payload
        self._thread = threading.Thread(target=self._loop, daemon=True, name="zsys-discover")
        self._thread.start()

    def _loop(self) -> None:
        last = 0.0
        while not self._stop.is_set():
            now = time.time()
            if now - last >= DISCOVER_INTERVAL:
                last = now
                self._broadcast()
            if not self._socks:
                break
            try:
                ready, _, _ = select.select(self._socks, [], [], 0.5)
            except (OSError, ValueError):
                time.sleep(0.5)
                continue
            for s in ready:
                try:
                    data, addr = s.recvfrom(4096)
                except OSError:
                    continue
                if not is_private(addr[0]):
                    continue
                self.on_packet(data, addr[0])

    def _broadcast(self) -> None:
        body = encode(self._payload)
        targets = {broadcast_addr(ip) for ip in private_ips()}
        targets.add("255.255.255.255")
        for s in self._socks:
            for target in targets:
                try:
                    s.sendto(body, (target, PORT))
                except OSError:
                    continue

    def stop(self) -> None:
        self._stop.set()
        for s in self._socks:
            try:
                s.close()
            except OSError:
                pass
        self._socks.clear()


class Server:

    def __init__(self, handler):
        self.handler = handler
        self._listeners: list[socket.socket] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        for ip in private_ips():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((ip, PORT))
                s.listen(8)
                s.setblocking(False)
                self._listeners.append(s)
            except OSError:
                continue
        if not self._listeners:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="zsys-server")
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            if not self._listeners:
                break
            try:
                ready, _, _ = select.select(self._listeners, [], [], 0.5)
            except (OSError, ValueError):
                time.sleep(0.5)
                continue
            for s in ready:
                try:
                    conn, addr = s.accept()
                except OSError:
                    continue
                if not is_private(addr[0]):
                    conn.close()
                    continue
                threading.Thread(
                    target=self._serve, args=(conn, addr[0]), daemon=True
                ).start()

    def _serve(self, conn: socket.socket, ip: str) -> None:
        try:
            conn.settimeout(90)
            req = decode_frame(conn)
            if not req:
                return
            resp = self.handler(req, ip) or {}
            conn.sendall(encode(resp))
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def stop(self) -> None:
        self._stop.set()
        for s in self._listeners:
            try:
                s.close()
            except OSError:
                pass
        self._listeners.clear()


def request(ip: str, msg: dict, timeout: float = 90.0) -> dict | None:
    try:
        with socket.create_connection((ip, PORT), timeout=min(10.0, timeout)) as s:
            s.settimeout(timeout)
            s.sendall(encode(msg))
            return decode_frame(s)
    except OSError:
        return None
