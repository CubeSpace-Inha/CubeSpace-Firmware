import contextlib
import hashlib
import io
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
    def setUp(self):
        quiet = contextlib.redirect_stderr(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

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

    def test_window_ok(self):
        self.assertTrue(ota.window_ok(8064, 128, 0))   # 끝이 정확히 8192
        self.assertFalse(ota.window_ok(8192, 128, 0))  # 끝 8320
        self.assertFalse(ota.window_ok(8065, 128, 0))
        self.assertTrue(ota.window_ok(12160, 128, 4096))

    def test_cube_fail_marks_aborted(self):
        ctx = {'cube_aborted': False}
        self.assertEqual(ota.cube_fail(ctx, 4), 1)
        self.assertTrue(ctx['cube_aborted'])

    def test_upload_sends_otax_on_failure(self):
        class FakePad:
            def __init__(self, events):
                self.events, self.sent, self.mtu = list(events), [], {}
            def send(self, line):
                self.sent.append(line)
            def event(self, timeout):
                return self.events.pop(0) if self.events else None
        data = b'\xE9' + MARKER
        orig = ota.wait_link
        self.addCleanup(setattr, ota, 'wait_link', orig)
        ota.wait_link = lambda pad, slot: True
        # BEGIN 거절(O,..,0,0): otax를 보낸다
        pad = FakePad([('O', 1, 0, False)])
        self.assertEqual(ota.upload(pad, 1, data), 1)
        self.assertEqual(pad.sent[-1], b'otax,1\n')
        # 큐브가 U 5로 알린 실패: otax 없음
        pad = FakePad([('U', 1, 5, 1)])
        self.assertEqual(ota.upload(pad, 1, data), 1)
        self.assertNotIn(b'otax,1\n', pad.sent)
        # 칸 연결 없음: BEGIN 전이라 otax 없음
        ota.wait_link = lambda pad, slot: False
        pad = FakePad([])
        self.assertEqual(ota.upload(pad, 1, data), 2)
        self.assertEqual(pad.sent, [])

    def test_upload_confirm_after_restart(self):
        class FakePad:
            def __init__(self, events):
                self.events, self.sent, self.mtu = list(events), [], {}
            def send(self, line):
                self.sent.append(line)
            def event(self, timeout):
                return self.events.pop(0) if self.events else None
        data = b'\xE9' + MARKER
        total = len(data)
        sha4 = int.from_bytes(hashlib.sha256(data).digest()[:4], 'little')
        orig = ota.wait_link
        self.addCleanup(setattr, ota, 'wait_link', orig)
        ota.wait_link = lambda pad, slot: True
        start = [('O', 1, 0, True), ('U', 1, 1, 0), ('O', 1, 0, True)]  # 시작 결과 · 준비됨 · 조각 결과
        ended = start + [('O', 1, total, True), ('U', 1, 3, 0)]

        def run(events):
            pad, out, err = FakePad(events), io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = ota.upload(pad, 1, data)
            return code, out.getvalue(), err.getvalue()

        # 같은 칸 확정
        code, out, _ = run(ended + [('U', 1, 4, sha4)])
        self.assertEqual(code, 0)
        self.assertNotIn('다시 붙었습니다', out)
        # 다른 칸으로 다시 붙어 확정: 받고 새 칸을 알린다
        code, out, _ = run(ended + [('C', '3', 'up', 'AA:BB'), ('U', 3, 4, sha4)])
        self.assertEqual(code, 0)
        self.assertIn('칸 3', out)
        # 다른 칸의 다른 이미지 확정은 무시 → 시간이 지나 되돌아감 보고
        code, _, err = run(ended + [('U', 3, 4, sha4 ^ 1)])
        self.assertEqual(code, 1)
        self.assertIn('이전 펌웨어로 돌아간', err)
        self.assertIn('60 s', err)
        # 끝 명령 결과 전의 다른 칸 확정은 받지 않는다
        code, _, _ = run(start + [('U', 3, 4, sha4)])
        self.assertEqual(code, 1)
        # 다시 붙었지만 확정이 없음
        code, _, err = run(ended + [('C', '2', 'up', 'AA:BB')])
        self.assertEqual(code, 1)
        self.assertIn('다시 붙었지만 확정이 오지 않았습니다', err)
        self.assertIn('이전 펌웨어로 돌아간', err)
        # 끝 명령 결과 전에 시간이 지남: 되돌아감이 아니다
        code, _, err = run(start)
        self.assertEqual(code, 1)
        self.assertIn('90초', err)

    def test_port_busy_message(self):
        path = '/nonexistent/cube-ota-test-port'
        with self.assertRaises(SystemExit) as cm:
            ota.open_port(path)
        self.assertIn(path, str(cm.exception))


if __name__ == '__main__':
    unittest.main()
