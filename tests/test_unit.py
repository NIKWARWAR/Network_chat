"""Проверки протокола и таблицы через функции из bridge.cpp."""
import ctypes as ct
import unittest
from pathlib import Path

lib = ct.CDLL(str(Path(__file__).with_name("libradar.so")))
text = ct.c_char_p
number = ct.c_int
handle = ct.c_void_p


def bind(name, result, *arguments):
    function = getattr(lib, name)
    function.argtypes = arguments
    function.restype = result
    return function


valid_id = bind("valid_id", number, text)
valid_name = bind("valid_name", number, text)
encode = bind("encode", text, text, text, text, text)
parse = bind("parse_payload", text, text)
create = bind("create_peers", handle)
destroy = bind("delete_peers", None, handle)
update = bind("update_peer", None, handle, text, text, text, number)
cleanup = bind("cleanup", None, handle, number)
count = bind("peer_count", number, handle)
find = bind("find_name", text, handle, text)


class ProtocolTests(unittest.TestCase):
    def test_id(self):
        for value, expected in [(b"1205", 1), (b"1205_1", 1), (b"1205_", 0),
                                (b"12_05", 0), (b"1205_1_2", 0)]:
            with self.subTest(value=value):
                self.assertEqual(valid_id(value), expected)

    def test_name(self):
        self.assertFalse(valid_name(b"A|B"))
        self.assertFalse(valid_name(b"  "))
        self.assertTrue(valid_name("Иван".encode()))

    def test_encode(self):
        self.assertEqual(encode(b"HELLO", b"1205", b"Ivan", b""), b"ITTOP|1|HELLO|1205|Ivan|")
        self.assertEqual(encode(b"BYE", b"1205", b"Ivan", b""), b"ITTOP|1|BYE|1205|Ivan|")
        self.assertEqual(encode(b"ACK", b"1206", b"Petr", b""), b"ITTOP|1|ACK|1206|Petr|\n")
        self.assertEqual(encode(b"MSG", b"1205", b"Ivan", b"a\nb"), b"")
        self.assertEqual(encode(b"MSG", b"1205", b"Ivan", "Привет".encode()),
                         "ITTOP|1|MSG|1205|Ivan|Привет\n".encode())

    def test_invalid(self):
        for line in [b"", b"garbage", b"ITTOP|1|HELLO|1205", b"ITTOP|1|HELLO|1205|Ivan",
                     b"ITTOP|2|HELLO|1205|Ivan|", b"ITTOP|1|BYE|1205|Ivan|bad",
                     b"ITTOP|1|ACK|1205|Ivan|bad", b"ITTOP|1|OTHER|1205|Ivan|"]:
            with self.subTest(line=line):
                self.assertIsNone(parse(line))

    def test_size(self):
        line = b"ITTOP|1|MSG|1205|Ivan|".ljust(8192, b"a")
        self.assertIsNotNone(parse(line))
        self.assertIsNone(parse(line + b"a"))

    def test_pipe(self):
        self.assertEqual(parse("ITTOP|1|MSG|1205|Иван|Привет | мир".encode()),
                         "Привет | мир".encode())


class PeerTests(unittest.TestCase):
    def setUp(self):
        self.peers = create()
        self.addCleanup(destroy, self.peers)
        update(self.peers, b"1205", b"Ivan", b"127.0.0.1", 0)

    def test_update(self):
        update(self.peers, b"1205", b"New", b"127.0.0.2", 1)
        self.assertEqual(count(self.peers), 1)
        self.assertEqual(find(self.peers, b"1205"), b"New")

    def test_expiration(self):
        cleanup(self.peers, 10)
        self.assertIsNotNone(find(self.peers, b"1205"))
        cleanup(self.peers, 11)
        self.assertIsNone(find(self.peers, b"1205"))
