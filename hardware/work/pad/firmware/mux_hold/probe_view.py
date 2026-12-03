#!/usr/bin/env python3
"""mux_hold 자동 측정 보기: 줄(먹스)마다 ch7·ch15, ch4·ch12를 나란히 놓고 판정한다.

실행: python3 probe_view.py [포트]   (포트를 빼면 /dev/cu.usbmodem*를 찾는다), 끝 = Ctrl+C
판정(빛이 닿은 줄만): ch15·ch12가 0 근처면 정상, ch15 ≈ ch7 또는 ch12 ≈ ch4면 그 순간 S3이 안 올라간 것.
표준 라이브러리만 쓴다.
"""
import glob, os, re, select, sys, termios, time

LIT = 50  # ch7·ch4가 이 값(mV)을 넘는 줄만 판정한다
LINE = re.compile(r"# probe\s+(\d+) us ch(\d+)\s*:((?:\s+\d+){7})")


def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    # 에코를 꺼야 받은 글자가 보드로 되돌아가지 않는다. HUPCL을 꺼서 닫을 때 DTR·RTS를 건드리지 않는다.
    a[0] = a[1] = a[3] = 0
    a[2] = (a[2] | termios.CLOCAL | termios.CREAD) & ~termios.HUPCL
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


def judge(lit, other):
    if lit < LIT:
        return None
    return other > lit / 2


def show(v):
    print(f"\n{time.strftime('%H:%M:%S')}  (mV, 300 us 대기 / 20 ms 대기)")
    print("  줄    ch7  ch15 |  ch4  ch12 | 20ms ch15 ch12 | 판정")
    for m in range(7):
        c7, c15, c4, c12 = (v[(300, c)][m] for c in (7, 15, 4, 12))
        s15, s12 = v[(20000, 15)][m], v[(20000, 12)][m]
        j = [x for x in (judge(c7, c15), judge(c4, c12)) if x is not None]
        verdict = "빛 부족" if not j else ("S3 문제" if any(j) else "정상")
        print(f"  mux{m} {c7:5d} {c15:5d} | {c4:4d} {c12:5d} |    {s15:5d} {s12:4d} | {verdict}")


def main():
    v, buf, fd = {}, b"", None
    while True:
        if fd is None:
            ports = [sys.argv[1]] if len(sys.argv) > 1 else sorted(glob.glob("/dev/cu.usbmodem*"))
            try:
                fd = open_port(ports[0]) if ports else None
            except OSError:
                fd = None
            if fd is None:
                time.sleep(0.3)
                continue
            print(f"[연결] {ports[0]}")
        if not select.select([fd], [], [], 0.5)[0]:
            continue
        try:
            chunk = os.read(fd, 8192)
        except OSError:
            chunk = b""
        if not chunk:  # 보드가 리셋되거나 뽑히면 다시 찾는다
            os.close(fd)
            fd = None
            print("[끊김] 다시 찾는 중")
            continue
        *lines, buf = (buf + chunk).split(b"\n")
        for raw in lines:
            m = LINE.match(raw.decode("utf-8", "replace").strip())
            if not m:
                continue
            v[(int(m[1]), int(m[2]))] = [int(x) for x in m[3].split()]
            if (int(m[1]), int(m[2])) == (20000, 12):  # 한 번의 측정에서 마지막 줄
                show(v)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
