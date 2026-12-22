"""Сравнение двух процессов до нагрузки и после 100 и 1000 доставок."""
import os
import socket
import subprocess
import time
from chat_process import Chat


def transfer(a, b, start, end):
    for i in range(start, end):
        a.send(f"/msg 1205_2 test-{i}")
        b.expect(f"[Иван / 1205_1] test-{i}")
        a.expect("Доставка подтверждена: 1205_2")


def measure(a, b, stage):
    time.sleep(0.15)
    print(f"\n{stage}   |   /proc/PID/status, fd, task")
    print(" PID        RSS (КиБ)      FD      Сокеты     Потоки")
    for chat in (a, b):
        print(" {:<10} {:<14} {:<7} {:<10} {}".format(*chat.sample()))
    if not os.getenv("RADAR"):
        ids = f"{a.process.pid},{b.process.pid}"
        report = subprocess.check_output(["top", "-b", "-n1", "-p", ids],
                                         env={**os.environ, "LC_ALL": "C"}, text=True)
        print("top -b -n1 -p " + ids)
        print(report[report.index("PID USER"):].rstrip())


def run():
    with Chat("127.0.0.11", "127.0.0.12", "1205_1", "Иван") as a, \
         Chat("127.0.0.12", "127.0.0.11", "1205_2", "Пётр") as b:
        time.sleep(3.3)
        transfer(a, b, -1, 0)
        measure(a, b, "После прогрева")
        transfer(a, b, 0, 100)
        measure(a, b, "100 MSG + 100 ACK")
        transfer(a, b, 100, 1000)
        measure(a, b, "1000 MSG + 1000 ACK")
        print("\nОстановка при ожидании входящих UDP и TCP")
        b.stop()
        print("Остановка с незавершённой строкой TCP")
        with socket.create_connection(("127.0.0.11", 49500), timeout=5) as client:
            client.sendall(b"incomplete")
            time.sleep(0.2)
            a.sample(3)
            a.stop()
    print("OK: 1000 доставок проверено, оба процесса завершились штатно.")


if __name__ == "__main__":
    run()
