#!/usr/bin/env python3
"""Локальный интерфейс к процессу radar. Запуск двойным щелчком или ./chat.py."""
import json
import os
import re
import subprocess
import threading
import time
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


class Chat:
    process = None
    user = None

    def close(self):
        if self.process:
            with self.process as child:
                child.stdin.close()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
            self.process = self.user = None

    def start(self, data):
        uid, name = data["id"].strip(), data["name"].strip()
        if not re.fullmatch(r"[0-9]{4,}(_[0-9]+)?", uid):
            raise ValueError("Введите ID из четырёх или более цифр, например 1205.")
        if not name or "|" in name:
            raise ValueError("Введите ник без символа |.")
        args = [str(ROOT / "radar"), data["broadcast"].strip() or "255.255.255.255",
                uid, name, data["ip"].strip() or "0.0.0.0"]
        self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, encoding="utf-8",
                                        errors="replace", env=dict(os.environ, RADAR_WEB="1"))
        self.messages = deque(maxlen=500)
        self.number = 0
        self.notice = ""
        self.read_until({"READY"})
        self.user = dict(id=uid, name=name)

    def record(self, uid, name, text, status):
        self.number += 1
        self.messages.append(dict(n=self.number, id=uid, name=name, text=text,
                                  status=status, time=time.strftime("%H:%M")))

    def read_until(self, expected):
        # Между командой и ответом могут прийти личные сообщения.
        for line in self.process.stdout:
            tag, *fields = line.rstrip("\n").split("\t")
            if tag in expected:
                return tag, fields
            if tag == "MSG":
                self.record(*fields, "incoming")
            elif tag == "ERROR":
                raise RuntimeError(fields[0])
            elif tag != "Работа завершена.":
                self.notice = tag
        raise RuntimeError(self.notice or "Чат завершил работу.")

    def command(self, line, expected):
        print(line, file=self.process.stdin, flush=True)
        return self.read_until(expected)

    def request(self, path, data):
        if path == "/logout":
            self.close()
        elif path == "/login":
            if self.user:
                raise ValueError("Чат уже открыт. Обновите страницу.")
            self.start(data)
        if not self.user:
            return {"user": None}
        if path == "/send":
            uid, text = data["id"], data["text"].strip()
            if not re.fullmatch(r"[0-9]{4,}(_[0-9]+)?", uid) or not text:
                raise ValueError("Выберите собеседника и введите сообщение.")
            status, _ = self.command(f"/msg {uid} {text}", {"ACK", "NO_ACK", "OFFLINE", "INVALID"})
            if status == "OFFLINE":
                raise ValueError("Собеседник вышел из сети.")
            if status == "INVALID":
                raise ValueError("Сообщение слишком длинное. Сократите текст.")
            self.record(uid, self.peers.get(uid, uid), text, status)
        _, fields = self.command("/list", {"PEERS"})
        peers = [dict(id=i, name=n, ip=a) for i, n, a in zip(*[iter(fields)] * 3)]
        self.peers = {p["id"]: p["name"] for p in peers}
        since = int(data.get("since", "0"))
        notice, self.notice = self.notice, ""
        return dict(user=self.user, peers=peers, notice=notice,
                    messages=[m for m in self.messages if m["n"] > since])


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime, code=200):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in FILES:
            return self.send_error(404)
        file, mime = FILES[self.path]
        self.reply((ROOT / "web" / file).read_bytes(), mime)

    def do_POST(self):
        if self.headers.get("Origin") != origin or self.headers.get("Host") != address:
            return self.send_error(403)
        if self.path not in ("/login", "/logout", "/state", "/send"):
            return self.send_error(404)
        try:
            size = int(self.headers["Content-Length"] or 0)
            if not 0 < size <= 65536:
                raise ValueError("Слишком большой запрос.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or any(
                    not isinstance(v, str) or re.search(r"[\x00-\x1f\x7f]", v)
                    for v in data.values()):
                raise ValueError("Недопустимые символы.")
            with lock:
                self.server.last_seen = time.monotonic()
                try:
                    result = chat.request(self.path, data)
                except (RuntimeError, OSError) as error:
                    chat.close()
                    result = dict(error=str(error), disconnected=True)
        except (KeyError, ValueError) as error:
            result = dict(error=str(error))
        self.reply(json.dumps(result).encode(), "application/json")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    subprocess.run(["make", "-s", "radar"], cwd=ROOT, check=True)
    chat = Chat()
    lock = threading.Lock()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        address = f"127.0.0.1:{server.server_port}"
        origin = "http://" + address
        print(origin, flush=True)
        webbrowser.open(origin)
        server.timeout = 1
        server.last_seen = time.monotonic()
        try:
            while time.monotonic() - server.last_seen < 120:
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            with lock:
                chat.close()
