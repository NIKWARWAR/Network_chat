"""Дополнительные проверки протокола и списка пользователей."""
import unittest
from test_unit import valid_id, valid_name, encode, parse, create, destroy, update, cleanup, count, find


class AdditionalProtocolTests(unittest.TestCase):
    def test_id_boundaries(self):
        for value in (b'', b'123', b'1234_a', b'1234-1', b' 1234'):
            with self.subTest(value=value):
                self.assertFalse(valid_id(value))
        self.assertTrue(valid_id(b'1234'))
        self.assertTrue(valid_id(b'1234_12'))

    def test_name_control_characters(self):
        for value in (b'', b'\t', b'A\nB', b'A\x7fB'):
            with self.subTest(value=value):
                self.assertFalse(valid_name(value))
        self.assertTrue(valid_name(b'Ivan Petrov'))

    def test_empty_message(self):
        self.assertEqual(encode(b'MSG', b'1205', b'Ivan', b''), b'')
        self.assertIsNone(parse(b'ITTOP|1|MSG|1205|Ivan|'))

    def test_encode_size(self):
        prefix = b'ITTOP|1|MSG|1205|Ivan|'
        payload = b'a' * (8192 - len(prefix))
        self.assertEqual(encode(b'MSG', b'1205', b'Ivan', payload), prefix + payload + b'\n')
        self.assertEqual(encode(b'MSG', b'1205', b'Ivan', payload + b'a'), b'')

    def test_round_trip(self):
        for kind in (b'HELLO', b'BYE', b'ACK', b'MSG'):
            with self.subTest(kind=kind):
                payload = 'Привет | мир'.encode() if kind == b'MSG' else b''
                line = encode(kind, b'1205', b'Ivan', payload)
                self.assertTrue(line)
                self.assertEqual(parse(line.rstrip(b'\n')), payload)

    def test_invalid_signature(self):
        self.assertIsNone(parse(b'OTHER|1|HELLO|1205|Ivan|'))


class AdditionalPeerTests(unittest.TestCase):
    def setUp(self):
        self.peers = create()
        self.addCleanup(destroy, self.peers)

    def test_empty_table(self):
        self.assertEqual(count(self.peers), 0)
        self.assertIsNone(find(self.peers, b'1205'))

    def test_multiple_users(self):
        update(self.peers, b'1205', b'Ivan', b'127.0.0.1', 0)
        update(self.peers, b'1206', b'Petr', b'127.0.0.2', 0)
        self.assertEqual(count(self.peers), 2)
        self.assertEqual(find(self.peers, b'1206'), b'Petr')

    def test_refresh_timeout(self):
        update(self.peers, b'1205', b'Ivan', b'127.0.0.1', 0)
        update(self.peers, b'1205', b'Ivan', b'127.0.0.1', 9)
        cleanup(self.peers, 19)
        self.assertEqual(count(self.peers), 1)
        cleanup(self.peers, 20)
        self.assertEqual(count(self.peers), 0)

    def test_selective_cleanup(self):
        update(self.peers, b'1205', b'Ivan', b'127.0.0.1', 0)
        update(self.peers, b'1206', b'Petr', b'127.0.0.2', 5)
        cleanup(self.peers, 11)
        self.assertIsNone(find(self.peers, b'1205'))
        self.assertEqual(find(self.peers, b'1206'), b'Petr')
        self.assertEqual(count(self.peers), 1)
