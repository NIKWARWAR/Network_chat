import socket
import subprocess
import time
import unittest
from pathlib import Path


class DebuggerTests(unittest.TestCase):
    def test_threads(self):
        source = Path("src/network.cpp").read_text().splitlines()
        line = next(i for i, text in enumerate(source, 1) if "auto packet = read_packet" in text)
        commands = ["set debuginfod enabled off", "set print thread-events off",
                    f"break src/network.cpp:{line} if client >= 0", "run",
                    "info breakpoints", "info threads", "thread apply all bt 12", "continue"]
        args = ["gdb", "-nx", "-batch"]
        for command in commands:
            args.extend(["-ex", command])
        args.extend(["--args", "./radar", "127.0.0.22", "1205", "Ivan", "127.0.0.21"])
        with Path("docs/gdb.txt").open("w+") as log, \
             subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log) as debugger:
            try:
                for attempt in range(100):
                    self.assertIsNone(debugger.poll())
                    try:
                        client = socket.create_connection(("127.0.0.21", 49500), timeout=10)
                        break
                    except ConnectionRefusedError:
                        time.sleep(0.1)
                else:
                    self.fail("Сервер под GDB не запустился")
                with client, client.makefile("rb") as reply:
                    client.sendall(b"ITTOP|1|MSG|1206|Petr|Debug\n")
                    self.assertEqual(reply.readline(), b"ITTOP|1|ACK|1205|Ivan|\n")
                debugger.communicate(b"/exit\n", timeout=10)
                self.assertEqual(debugger.returncode, 0)
                log.seek(0)
                output = log.read()
                for name in ("run (", "listen_udp", "listen_tcp", "broadcast"):
                    self.assertIn("ChatApp::" + name, output)
                self.assertIn("client >= 0", output)
            finally:
                if debugger.poll() is None:
                    debugger.kill()


if __name__ == "__main__":
    unittest.main()
