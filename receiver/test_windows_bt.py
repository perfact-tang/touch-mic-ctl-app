import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from windows_bt import SocketPort, format_bt_addr, is_bluetooth_port, list_targets, parse_target


class WindowsBluetoothTest(unittest.TestCase):
    def test_format_bt_addr(self):
        self.assertEqual(format_bt_addr(0xE848B8C82000), "E8:48:B8:C8:20:00")

    def test_is_bluetooth_port_matches_localized_descriptions(self):
        self.assertTrue(is_bluetooth_port(SimpleNamespace(hwid="BTHENUM\\{00001101}", description="Serial")))
        self.assertTrue(is_bluetooth_port(SimpleNamespace(hwid="USB\\VID_1234", description="蓝牙链接上的标准串行 (COM4)")))
        self.assertTrue(is_bluetooth_port(SimpleNamespace(hwid="USB\\VID_1234", description="Standard Serial over Bluetooth link (COM5)")))
        self.assertFalse(is_bluetooth_port(SimpleNamespace(hwid="ACPI\\PNP0501\\1", description="通信端口 (COM1)")))

    def test_list_targets_includes_radios_and_bt_com_ports(self):
        radios = lambda: [("DESKTOP-HVJ3APP", "E8:48:B8:C8:20:00")]
        ports = lambda: [
            SimpleNamespace(device="COM1", hwid="ACPI\\PNP0501\\1", description="通信端口 (COM1)"),
            SimpleNamespace(device="COM5", hwid="USB\\VID_2357", description="蓝牙链接上的标准串行 (COM5)"),
        ]
        self.assertEqual(
            list_targets(radios_fn=radios, comports_fn=ports),
            ["Bluetooth (E8:48:B8:C8:20:00)", "COM5"],
        )

    def test_parse_target(self):
        self.assertEqual(parse_target("Bluetooth (E8:48:B8:C8:20:00)"), ("bt", "E8:48:B8:C8:20:00"))
        self.assertEqual(parse_target("bluetooth"), ("bt", "00:00:00:00:00:00"))
        self.assertEqual(parse_target("5"), ("com", "COM5"))
        self.assertEqual(parse_target("com12"), ("com", "COM12"))
        self.assertIsNone(parse_target(""))
        self.assertIsNone(parse_target("COM0"))

    def test_socket_port_raises_eof_on_close(self):
        sock = Mock()
        sock.recv.side_effect = [b"AB", b""]
        port = SocketPort(sock)
        with self.assertRaises(EOFError):
            port.read(4)


if __name__ == "__main__":
    unittest.main()
