import hashlib
import importlib.machinery
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_loader = importlib.machinery.SourceFileLoader('cube_ota', os.path.join(HERE, 'cube-ota.command'))
_spec = importlib.util.spec_from_loader('cube_ota', _loader)
ota = importlib.util.module_from_spec(_spec)
_loader.exec_module(ota)

MARKER = b'CUBESPACE_CUBE_OTA_V1'


class CubeOtaTest(unittest.TestCase):
    def test_check_image(self):
        self.assertIn('0', ota.check_image(b'') or '')
        self.assertIsNotNone(ota.check_image(b''))
        self.assertIn('표식', ota.check_image(b'\xE9' + b'\0' * 100))
        self.assertIn('0xE9', ota.check_image(b'\x00' + MARKER))
        self.assertIsNone(ota.check_image(b'\xE9' + b'\0' * 10 + MARKER))
        big = b'\xE9' + MARKER + b'\0' * (1280 * 1024 - len(MARKER))
        self.assertEqual(len(big), 1280 * 1024 + 1)
        self.assertIn('크기', ota.check_image(big))
        self.assertIsNone(ota.check_image(big[:-1]))

    def test_begin_line(self):
        data = b'\xE9' * 706848
        line = ota.begin_line(1, data)
        self.assertTrue(line.startswith(b'Q1000AC920'))
        self.assertEqual(len(line), 1 + 1 + 8 + 64 + 1)
        self.assertEqual(line[10:74], hashlib.sha256(data).hexdigest().encode())
        self.assertTrue(line.endswith(b'\n'))

    def test_data_lines(self):
        data = bytes(range(256)) + bytes(44)
        lines = list(ota.data_lines(2, data))
        self.assertEqual([p for p, _ in lines], [0, 128, 256])
        self.assertEqual(lines[0][1][:10], b'O200000000')
        self.assertEqual(lines[1][1][:10], b'O200000080')
        last = lines[2][1]
        self.assertEqual(len(last), 1 + 1 + 8 + 88 + 1)
        self.assertTrue(last.endswith(b'\n'))
        self.assertEqual(len(lines[0][1]), 1 + 1 + 8 + 256 + 1)

    def test_parse_line(self):
        self.assertEqual(ota.parse_line(b'U,3,2,4096\r\n'), ('U', 3, 2, 4096))
        self.assertEqual(ota.parse_line(b'O,1,256,0\n'), ('O', 1, 256, False))
        self.assertEqual(ota.parse_line(b'O,1,0,1\n'), ('O', 1, 0, True))
        self.assertEqual(ota.parse_line(b'C,2,up,AA:BB\n'), ('C', '2', 'up', 'AA:BB'))
        self.assertIsNone(ota.parse_line(b'garbage\n'))
        self.assertIsNone(ota.parse_line(b'U,x,2,3\n'))
        self.assertIsNone(ota.parse_line(b'\xff\xfe\n'))

    def test_port_busy_message(self):
        path = '/nonexistent/cube-ota-test-port'
        with self.assertRaises(SystemExit) as cm:
            ota.open_port(path)
        self.assertIn(path, str(cm.exception))


if __name__ == '__main__':
    unittest.main()
