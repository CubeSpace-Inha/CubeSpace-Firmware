"""pad_log.py 시험: python3 -m unittest measure/test_pad_log.py"""
import csv
import io
import os
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import pad_log  # noqa: E402

VALUES = [200 + i for i in range(77)]
F_LINE = "F,1234," + ",".join(map(str, VALUES))


class ParseFrame(unittest.TestCase):
    def test_frame_line(self):
        self.assertEqual(pad_log.parse_frame(F_LINE + "\r\n"), (1234, VALUES))

    def test_record_file_line_has_time_and_tab_in_front(self):
        self.assertEqual(pad_log.parse_frame("5000\t" + F_LINE), (1234, VALUES))

    def test_other_lines_and_broken_frames_are_skipped(self):
        for line in ["H,pad-1,aa:bb,1,2,3,4,5,6,7", "# boot reset 1", "", "F,1,2,3", F_LINE + ",9", F_LINE[:-1] + "x"]:
            self.assertIsNone(pad_log.parse_frame(line), line)


class Row(unittest.TestCase):
    def test_header_and_row_line_up(self):
        row = pad_log.row(1234, VALUES)
        self.assertEqual(len(row), len(pad_log.HEADER))
        self.assertEqual(pad_log.HEADER[:3], ["ms", "min", "max"])
        self.assertEqual(pad_log.HEADER[3], "r0c0")
        self.assertEqual(pad_log.HEADER[3 + 11], "r1c0")  # 행 우선: 센서 번호 = 행 × 11 + 열
        self.assertEqual(pad_log.HEADER[-1], "r6c10")
        self.assertEqual(row[:4], [1234, 200, 276, 200])


class Save(unittest.TestCase):
    def test_each_frame_is_written_and_shown(self):
        shown, f = [], io.StringIO()
        n = pad_log.save([F_LINE, "# boot", F_LINE.replace("F,1234", "F,1284")], f, lambda n, mv: shown.append((n, mv)))
        self.assertEqual(n, 2)
        self.assertEqual(shown, [(1, VALUES), (2, VALUES)])
        self.assertEqual([line.split(",")[0] for line in f.getvalue().splitlines()], ["ms", "1234", "1284"])

    def test_quiet_when_not_shown(self):
        f = io.StringIO()
        self.assertEqual(pad_log.save([F_LINE], f), 1)
        self.assertEqual(len(f.getvalue().splitlines()), 2)


class Grid(unittest.TestCase):
    def test_every_sensor_has_a_fixed_place(self):
        # 센서 7 × 11을 패드에 놓인 모양 그대로(첫 줄 = 패드 먼 쪽, 왼쪽 = 왼쪽). 값이 바뀌어도 자리는 그대로다
        a = pad_log.grid(1, VALUES)
        b = pad_log.grid(250, [0] * 38 + [1500] + [7] * 38)
        self.assertEqual(len(a), 1 + 7 + 1)  # 열 이름, 센서 일곱 줄, 요약
        self.assertEqual([len(x) for x in a[:8]], [len(x) for x in b[:8]])
        self.assertEqual(a[0].split(), [f"c{c}" for c in range(11)])
        self.assertEqual(a[1].split(), ["r0"] + [str(v) for v in VALUES[:11]])
        self.assertEqual(a[7].split(), ["r6"] + [str(v) for v in VALUES[66:]])
        self.assertEqual(b[4].split()[6], "1500")  # 센서 38 = r3c5
        self.assertIn("r3c5 +1500 mV", b[8])
        self.assertIn("250", b[8])


class Run(unittest.TestCase):
    def run_tool(self, source, out):
        script = os.path.join(os.path.dirname(__file__), "pad_log.py")
        return subprocess.run([sys.executable, script, out, "--port", source], capture_output=True, text=True, timeout=20)

    def test_record_file_to_csv(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "rec.txt"), os.path.join(d, "out.csv")
            with open(src, "w") as f:
                f.write("0\tH,pad-1,aa:bb,1,2,3,4,5,6,7\n10\t" + F_LINE + "\n60\t" + F_LINE.replace("F,1234", "F,1284") + "\n")
            r = self.run_tool(src, out)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(out, newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], pad_log.HEADER)
            self.assertEqual([row[0] for row in rows[1:]], ["1234", "1284"])
            self.assertEqual(rows[1][3:], [str(v) for v in VALUES])

    def test_existing_csv_is_kept_and_next_free_name_is_used(self):
        # 다시 실행해도 멈추지 않는다: 앞서 잰 파일은 그대로 두고 -2, -3 …을 붙인 이름에 쓴다
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "rec.txt"), os.path.join(d, "out.csv")
            open(src, "w").write(F_LINE + "\n")
            open(out, "w").write("keep")
            for name in ["out-2.csv", "out-3.csv"]:
                r = self.run_tool(src, out)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(name, r.stdout)
                self.assertEqual(len(open(os.path.join(d, name)).read().splitlines()), 2)
            self.assertEqual(open(out).read(), "keep")

    @unittest.skipIf(os.name != "posix", "가짜 시리얼(pty)은 POSIX에서만")
    def test_serial_port_to_csv(self):
        # 가짜 시리얼 포트(pty)에 패드처럼 줄을 흘리고, 포트가 닫히면 도구가 끝나는지 본다
        try:
            master, slave = os.openpty()
        except PermissionError:
            self.skipTest("이 환경은 pty를 못 만든다(샌드박스)")
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.csv")

            def feed():
                os.write(master, ("# boot\n" + F_LINE + "\n" + F_LINE.replace("F,1234", "F,1284") + "\n").encode())
                threading.Event().wait(0.5)
                os.close(master)

            t = threading.Thread(target=feed)
            t.start()
            r = self.run_tool(os.ttyname(slave), out)
            t.join()
            os.close(slave)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(out, newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual([row[0] for row in rows[1:]], ["1234", "1284"])


if __name__ == "__main__":
    unittest.main()
