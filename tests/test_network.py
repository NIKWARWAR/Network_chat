import socket
import subprocess
import sys
import time
import unittest
from chat_process import Chat
from resources import transfer

first = "127.0.0.11"
second = "127.0.0.12"
port = 49500


def connect():
    return socket.create_connection((first, port), timeout=5)


class NetworkTests(unittest.TestCase):
    def test_hello(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.bind((second, port))
            udp.settimeout(6)
            with Chat(first, second, "1205_1", "Иван") as a:
                hello = "ITTOP|1|HELLO|1205_1|Иван|".encode()
                self.assertEqual(udp.recv(256), hello)
                start = time.monotonic()
                for i in range(3):
                    udp.sendto(f"ITTOP|1|HELLO|121{i}|Test{i}|".encode(), (first, port))
                udp.sendto(hello, (first, port))
                self.assertEqual(udp.recv(256), hello)
                interval = time.monotonic() - start
                print(f"HELLO {interval:.3f} с")
                self.assertTrue(2.9 <= interval <= 3.5)
                a.send("/list")
                a.expect("Онлайн: 3")
                a.expect("1212  Test2  " + second)
                time.sleep(7.8)
                a.send("/list")
                a.expect("Онлайн: 0")

    def test_broken(self):
        with Chat(first, second, "1205_1", "Ivan") as a:
            print("\nПроверка 49500/UDP и 49500/TCP на", first, flush=True)
            subprocess.run([sys.executable, "tests/broken.py", first], check=True, timeout=15)
            a.send("/list")
            print(a.expect("Онлайн: 0"))
            with connect() as client:
                client.sendall(b"ITTOP|1|MSG|1206|Test|Still working\n")
                with client.makefile("rb") as reply:
                    ack = reply.readline()
                self.assertEqual(ack, b"ITTOP|1|ACK|1205_1|Ivan|\n")
                print(a.expect("[Test / 1206] Still working"))
                print("Ответ:", ack.decode().strip())

    def test_exchange(self):
        with Chat(first, second, "1205_1", "Иван") as a:
            with Chat(second, first, "1205_2", "Пётр") as b:
                time.sleep(3.4)
                a.send("/list")
                a.expect("1205_2  Пётр  " + second)
                b.send("/msg 1205_1 Привет | мир")
                a.expect("[Пётр / 1205_2] Привет | мир")
                b.expect("Доставка подтверждена: 1205_1")
                time.sleep(0.15)
                print("До серии:", a.sample(), b.sample())
                transfer(a, b, 0, 100)
                time.sleep(0.15)
                print("После 100 MSG:", a.sample(), b.sample())
            time.sleep(0.25)
            a.send("/list")
            a.expect("Онлайн: 0")

    def test_split_and_stop(self):
        with Chat(first, second, "1205_1", "Иван") as a:
            with connect() as client:
                client.sendall(b"ITTOP|1|MS")
                time.sleep(0.1)
                client.sendall(b"G|1206|Test|parts\n")
                with client.makefile("rb") as reply:
                    self.assertEqual(reply.readline(), "ITTOP|1|ACK|1205_1|Иван|\n".encode())
                a.expect("[Test / 1206] parts")
            with connect() as unfinished:
                unfinished.sendall(b"incomplete")
                time.sleep(0.15)
                a.sample(3)
                a.stop()

    def test_simultaneous(self):
        with socket.create_server((second, port)) as server, \
             socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp, \
             Chat(first, second, "1205", "Ivan") as a:
            server.settimeout(5)
            udp.bind((second, port))
            print("Ожидание:", a.sample())
            udp.sendto(b"ITTOP|1|HELLO|1206|Test|", (first, port))
            with connect() as incoming:
                incoming.sendall(b"ITTOP|1|MSG|1206|Test|part")
                time.sleep(0.2)
                print("Приём:", a.sample(3))
                a.send("/msg 1206 Hi")
                outgoing, _ = server.accept()
                with outgoing:
                    outgoing.settimeout(5)
                    print("Приём и отправка:", a.sample(4))
                    with outgoing.makefile("rb") as message:
                        self.assertEqual(message.readline(), b"ITTOP|1|MSG|1205|Ivan|Hi\n")
                    outgoing.sendall(b"ITTOP|1|ACK|1206|Test|\n")
                    a.expect("Доставка подтверждена: 1206")
                    incoming.sendall(b"two\n")
                    a.expect("[Test / 1206] parttwo")
                    time.sleep(0.15)
                    print("После обмена:", a.sample())


if __name__ == "__main__":
    unittest.main()
