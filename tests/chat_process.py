"""Запуск настоящего процесса radar и контроль его терминала."""
import os
import queue
import subprocess
import threading
import time
from pathlib import Path


class Chat:
    def __init__(self, ip, other, identity, name):
        self.command = [os.getenv("RADAR", "./radar"), other, identity, name, ip]
        self.lines = queue.Queue()

    def __enter__(self):
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        try:
            self.expect("/exit — выйти")
        except BaseException:
            self.close()
            raise
        return self

    def read_output(self):
        for line in self.process.stdout:
            self.lines.put(line.rstrip())
        self.lines.put(None)

    def send(self, line):
        print(line, file=self.process.stdin, flush=True)

    def expect(self, expected):
        deadline = time.monotonic() + 6
        while True:
            try:
                line = self.lines.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise AssertionError("Нет ответа: " + expected)
            if line is None:
                raise AssertionError("Чат завершился до ответа: " + expected)
            if line == expected:
                return line

    def sample(self, sockets=2):
        root = Path("/proc") / str(self.process.pid)
        links = [os.readlink(fd) for fd in (root / "fd").iterdir()]
        threads = len(list((root / "task").iterdir()))
        actual = sum(link.startswith("socket:") for link in links)
        rss = (root / "status").read_text().split("VmRSS:")[1].split()[0]
        if (threads, actual, len(links)) != (4, sockets, sockets + 3):
            raise AssertionError((threads, actual, links))
        return self.process.pid, int(rss), len(links), actual, threads

    def stop(self):
        start = time.monotonic()
        self.send("/exit")
        code = self.process.wait(timeout=2)
        if code != 0:
            raise AssertionError(f"Код завершения {code}")
        self.expect("Работа завершена.")
        print(f"PID {self.process.pid}: /exit, код {code}, {time.monotonic()-start:.3f} с")

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.reader.join(timeout=2)
        self.process.stdin.close()
        self.process.stdout.close()

    def __exit__(self, error_type, error, trace):
        try:
            if error_type is None and self.process.poll() is None:
                self.stop()
        finally:
            self.close()
