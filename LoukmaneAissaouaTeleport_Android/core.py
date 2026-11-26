"""Networking core for Loukmane Aissaoua Teleport (standard library only).

- UDP broadcast  : every running copy announces itself on the Wi-Fi/LAN.
- HTTP server    : every copy can receive files (POST /upload).
- HTTP client    : send a file to any discovered peer.
"""
import http.client
import json
import os
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote

APP_NAME = "Loukmane Aissaoua Teleport"
DISCOVERY_PORT = 50555
TRANSFER_PORT = 50556
ANNOUNCE_EVERY = 2.0      # seconds
PEER_TIMEOUT = 7.0        # seconds without announcement -> peer is gone
CHUNK = 64 * 1024


def get_local_ip():
    """Best-effort local LAN IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def unique_path(folder, filename):
    """Never overwrite: photo.png -> photo (1).png"""
    filename = os.path.basename(filename) or "file"
    base, ext = os.path.splitext(filename)
    path = os.path.join(folder, filename)
    n = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    return path


class Teleport:
    def __init__(self, name, role, save_dir, on_receive=None,
                 transfer_port=TRANSFER_PORT, discovery_port=DISCOVERY_PORT):
        self.id = uuid.uuid4().hex
        self.name = name
        self.role = role                      # "Teacher" or "Student"
        self.save_dir = save_dir
        self.on_receive = on_receive or (lambda sender, filename, path: None)
        self.transfer_port = transfer_port
        self.discovery_port = discovery_port
        self.ip = get_local_ip()
        self._peers = {}
        self._lock = threading.Lock()
        self._running = False
        self._server = None
        os.makedirs(self.save_dir, exist_ok=True)

    # ------------------------------------------------------------ lifecycle
    def start(self):
        self._running = True
        self._start_server()
        threading.Thread(target=self._announce_loop, daemon=True).start()
        threading.Thread(target=self._listen_loop, daemon=True).start()

    def stop(self):
        self._running = False
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    # ------------------------------------------------------------ receiving
    def _start_server(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                body = APP_NAME.encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if self.path != "/upload":
                    self.send_error(404)
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    filename = unquote(self.headers.get("X-Filename", "file"))
                    sender = unquote(self.headers.get("X-Sender", "Unknown"))
                    dest = unique_path(outer.save_dir, filename)
                    remaining = length
                    with open(dest, "wb") as f:
                        while remaining > 0:
                            data = self.rfile.read(min(CHUNK, remaining))
                            if not data:
                                raise ConnectionError("connection lost")
                            f.write(data)
                            remaining -= len(data)
                    self.send_response(200)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    outer.on_receive(sender, os.path.basename(dest), dest)
                except Exception:
                    self.send_error(500)

        self._server = ThreadingHTTPServer(("", self.transfer_port), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    # ------------------------------------------------------------ discovery
    def _announce_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while self._running:
            msg = json.dumps({
                "app": APP_NAME, "id": self.id, "name": self.name,
                "role": self.role, "port": self.transfer_port,
            }).encode()
            self.ip = get_local_ip()
            targets = ["255.255.255.255"]
            parts = self.ip.split(".")
            if len(parts) == 4 and self.ip != "127.0.0.1":
                targets.append(".".join(parts[:3] + ["255"]))  # e.g. 192.168.1.255
            for target in targets:
                try:
                    sock.sendto(msg, (target, self.discovery_port))
                except OSError:
                    pass
            time.sleep(ANNOUNCE_EVERY)
        sock.close()

    def _listen_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", self.discovery_port))
        except OSError:
            return
        sock.settimeout(1.0)
        while self._running:
            try:
                data, (ip, _) = sock.recvfrom(4096)
                info = json.loads(data.decode())
            except socket.timeout:
                continue
            except (OSError, ValueError):
                continue
            if info.get("app") != APP_NAME or info.get("id") == self.id:
                continue
            with self._lock:
                self._peers[info["id"]] = {
                    "id": info["id"], "name": info.get("name", "?"),
                    "role": info.get("role", "?"), "ip": ip,
                    "port": int(info.get("port", TRANSFER_PORT)),
                    "seen": time.time(),
                }
        sock.close()

    def peers(self):
        now = time.time()
        with self._lock:
            self._peers = {k: v for k, v in self._peers.items()
                           if now - v["seen"] < PEER_TIMEOUT}
            return sorted(self._peers.values(),
                          key=lambda p: (p["role"], p["name"].lower()))

    # ------------------------------------------------------------ sending
    def send_file(self, peer, path, progress=None):
        size = os.path.getsize(path)
        conn = http.client.HTTPConnection(peer["ip"], peer["port"], timeout=20)
        try:
            conn.putrequest("POST", "/upload")
            conn.putheader("Content-Length", str(size))
            conn.putheader("X-Filename", quote(os.path.basename(path)))
            conn.putheader("X-Sender", quote(f"{self.name} ({self.role})"))
            conn.endheaders()
            sent = 0
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(CHUNK)
                    if not chunk:
                        break
                    conn.send(chunk)
                    sent += len(chunk)
                    if progress:
                        progress(sent, size)
            resp = conn.getresponse()
            resp.read()
            if resp.status != 200:
                raise RuntimeError(f"Receiver answered {resp.status}")
        finally:
            conn.close()
