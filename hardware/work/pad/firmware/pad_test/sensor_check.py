#!/usr/bin/env python3
"""pad_test 센서 검사: 몇 초 동안 센서 7 × 11의 값을 모아, 센서마다 안정한지(흔들림)와 서로 비슷한지(균일성)를 본다.

실행: python3 sensor_check.py [초] [포트]   (초 기본 5, 포트를 빼면 /dev/cu.usbmodem*를 찾는다)
  1) 어둡게(빛 없이) 한 번: 흔들림과 영점을 본다.
  2) 패드 위를 고르게 밝힌 채(위에서 같은 거리로 IR 리모컨·백열등) 한 번: 균일성을 본다.
pad_view.py가 같은 포트를 열고 있으면 먼저 닫는다. 표준 라이브러리만 쓴다.

판정 기준은 시작값이다 [가정]. 실측으로 바꾼다:
  흔들림(최대 − 최소) > SPREAD_MV           → '흔들림'
  모든 값이 0인데 다른 센서 중앙값 > LIT_MV  → '반응 없음'
  밝힌 상태에서 평균이 중앙값의 ±OUTLIER 밖  → '낮음' / '높음'
"""
import glob, os, select, statistics, sys, termios, time

ROWS, COLS = 7, 11
SPREAD_MV = 20     # ADC 총 오차 ±10 mV(02-패드 3절)의 두 배
LIT_MV = 100       # 이보다 밝으면 '밝힌 상태'로 보고 균일성을 판정한다
OUTLIER = 0.5      # 중앙값의 ±50 %. 센서 켜짐 전류 등급 편차가 최대 7배라 넓게 잡음(02-패드 3절)


def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[0] = a[1] = a[3] = 0  # raw: 받은 글자가 보드로 되돌아가 키로 읽히지 않게(pad_view와 같음)
    a[2] = (a[2] | termios.CLOCAL | termios.CREAD) & ~termios.HUPCL
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


def collect(fd, seconds):
    rows, buf, end = [], b"", time.time() + seconds
    while time.time() < end:
        if select.select([fd], [], [], 0.1)[0]:
            buf += os.read(fd, 8192)
            *lines, buf = buf.split(b"\n")
            for raw in lines:
                f = raw.decode("utf-8", "replace").strip().split(",")
                if len(f) == 3 + ROWS * COLS + 1 and f[0].isdigit():
                    try:
                        rows.append([int(x) for x in f[3:3 + ROWS * COLS]])
                    except ValueError:
                        pass
    return rows


def table(title, vals, mark):
    print(f"\n{title}")
    print("       " + "".join(f"{'c' + str(c):>7}" for c in range(COLS)))
    for r in range(ROWS):
        cells = ""
        for c in range(COLS):
            i = r * COLS + c
            cells += f"{vals[i]:6d}{mark.get(i, ' ')}"
        print(f"  mux{r}" + cells)


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 5
    port = sys.argv[2] if len(sys.argv) > 2 else (sorted(glob.glob("/dev/cu.usbmodem*")) or [None])[0]
    if not port:
        sys.exit("포트 없음: USB가 꽂혔는지, pad_test가 올라갔는지 확인")
    fd = open_port(port)
    print(f"{port}에서 {secs:g}초 모으는 중… 패드를 건드리지 마세요")
    data = collect(fd, secs)
    os.close(fd)
    if len(data) < 10:
        sys.exit(f"받은 줄 {len(data)}개: pad_test가 돌고 있는지, pad_view가 포트를 잡고 있지 않은지 확인")

    n = ROWS * COLS
    col = [[row[i] for row in data] for i in range(n)]
    mean = [round(statistics.fmean(v)) for v in col]
    spread = [max(v) - min(v) for v in col]
    med = statistics.median(mean)
    lit = med > LIT_MV

    bad = {}
    for i in range(n):
        why = []
        if spread[i] > SPREAD_MV:
            why.append(f"흔들림 {spread[i]} mV")
        if max(col[i]) == 0 and med > LIT_MV:
            why.append("반응 없음(늘 0)")
        elif lit and abs(mean[i] - med) > OUTLIER * med:
            why.append(("낮음" if mean[i] < med else "높음") + f" {mean[i]} mV (중앙값 {med:.0f})")
        if why:
            bad[i] = why

    print(f"받은 줄 {len(data)}개 ({len(data) / secs:.1f}/s), 상태: {'밝힘 → 균일성도 판정' if lit else '어두움 → 흔들림만 판정'}")
    table("평균 (mV)   * = 문제", mean, {i: "*" for i in bad})
    table("흔들림 = 최대 − 최소 (mV)", spread, {i: "*" for i in bad if spread[i] > SPREAD_MV})
    if bad:
        print(f"\n문제 {len(bad)}개:")
        for i, why in bad.items():
            print(f"  mux{i // COLS} c{i % COLS}: {', '.join(why)}")
    else:
        print("\n문제 없음: 77개 모두 기준 안")


if __name__ == "__main__":
    main()
