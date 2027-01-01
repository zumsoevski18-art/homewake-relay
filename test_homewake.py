import unittest
from unittest.mock import patch, MagicMock
from homewake import magic_packet, network_target, authorized, send_wake

class HomeWakeTests(unittest.TestCase):
    def test_magic_packet_exact(self):
        expected = b"\xff" * 6 + bytes.fromhex("020000000001") * 16
        self.assertEqual(magic_packet("02:00:00:00:00:01"), expected)
        self.assertEqual(len(expected), 102)

    def test_invalid_mac(self):
        for bad in ("", "00:00:00", "not-a-mac", "FF00GG00FF00"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                magic_packet(bad)

    def test_lan(self):
        self.assertEqual(network_target("192.168.10.0/24"), "192.168.10.255")
        with self.assertRaises(ValueError):
            network_target("8.8.8.0/24")

    def test_owner_only(self):
        msg = {"chat": {"type": "private", "id": 123}, "from": {"id": 123}, "date": 1000}
        self.assertTrue(authorized(msg, 123, 1020))
        self.assertFalse(authorized(msg, 124, 1020))
        self.assertFalse(authorized(msg, 123, 1121))
        self.assertFalse(authorized(msg, 123, 999))
        self.assertFalse(authorized({}, 123, 1020))
        self.assertFalse(authorized({**msg, "chat": {"type": "group", "id": 123}}, 123, 1020))
        self.assertFalse(authorized({**msg, "from": {"id": 124}}, 123, 1020))

    @patch("homewake.time.sleep")
    @patch("homewake.socket.socket")
    def test_wake_udp(self, socket_factory, _sleep):
        sock = MagicMock()
        socket_factory.return_value.__enter__.return_value = sock
        send_wake("02:00:00:00:00:01", "192.168.10.255")
        self.assertEqual(sock.sendto.call_count, 3)
        sock.sendto.assert_called_with(magic_packet("020000000001"), ("192.168.10.255", 9))

if __name__ == "__main__":
    unittest.main()
