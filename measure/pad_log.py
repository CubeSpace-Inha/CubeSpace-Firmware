#!/usr/bin/env python3
"""패드 센서 값(77개, mV)을 실시간으로 보이며 CSV로 저장한다.

패드는 50 ms마다 `F,<ms>,<v0..v76>` 줄을 USB 시리얼로 낸다(libraries/CubeSpaceProto/pad_out.h po_frame).
그 줄만 골라 한 프레임을 한 행으로 쓴다. 다른 줄(H · C · E · # …)은 버린다.
포트에서 읽는 동안에는 센서 7 × 11을 패드에 놓인 모양 그대로 화면에 적고, 센서마다 고정된 자리에서 값만 바뀐다.

    python3 measure/pad_log.py ~/pad.csv                      # 꽂힌 패드를 찾아 읽는다. Ctrl+C로 끝낸다
    python3 measure/pad_log.py ~/pad.csv --port /dev/cu.usbmodem2101
    python3 measure/pad_log.py ~/pad.csv --port rec.txt       # pad-usb --record 로 남긴 파일을 바꾼다

열: ms(패드가 켜진 뒤 시각), min · max(그 프레임의 가장 어두운 · 밝은 센서), r0c0 … r6c10.
r = 행 0 ~ 6(0 = 사용자에게서 먼 쪽), c = 열 0 ~ 10(0 = 왼쪽). 패드가 PC에 내는 순서 그대로다(행 × 11 + 열).
패드를 180° 돌려 놓고 쓰는 펌웨어(pad_fw.ino ROTATED_180)에서는 판의 센서로 먹스 6 − r, 채널 10 − c다(docs/01-하드웨어/02-패드.md 2절).

시리얼 포트는 한 프로그램만 열 수 있다. 앱(pad-usb)이 붙어 있는 동안에는 pad-usb의 --record 파일을 쓴다.
기록 원본은 저장소 밖에 둔다(measure/README.md). 추가 설치 없이 돈다(macOS · Linux, 시리얼은 termios).
"""
import argparse
import csv
import glob
import os
import stat
import sys
import time

ROWS, COLS = 7, 11
HEADER = ["ms", "min", "max"] + [f"r{r}c{c}" for r in range(ROWS) for c in range(COLS)]


def parse_frame(line):
    """F 줄이면 (ms, 센서 77개), 아니면 None. pad-usb 기록 파일의 '<ms>\\t' 머리는 떼고 본다."""
    parts = line.strip().split("\t")[-1].split(",")
    if len(parts) != 2 + ROWS * COLS or parts[0] != "F" or not all(p.isdecimal() for p in parts[1:]):
        return None
    return int(parts[1]), [int(p) for p in parts[2:]]


def row(ms, mv):
    return [ms, min(mv), max(mv)] + mv


def open_serial(path):
    import tty

    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOCTTY)
    except OSError as e:
        sys.exit(f"{path} 을(를) 못 엽니다: {e.strerror}. 앱(pad-usb)이 쓰는 중이면 pad-usb --record 파일을 --port 에 주세요.")
    tty.setraw(fd)  # 줄 편집 · 글자 바꿈 없이 그대로
    return fd


def serial_lines(fd):
    """열린 시리얼 포트에서 줄을 읽는다. 포트가 닫히면(패드를 뽑으면) 끝난다."""
    try:
        buf = b""
        while True:
            try:
                chunk = os.read(fd, 4096)
            except OSError:  # 뽑힘
                return
            if not chunk:
                return
            buf += chunk
            *done, buf = buf.split(b"\n")
            for raw in done:
                yield raw.decode("ascii", "replace")
    finally:
        os.close(fd)


def find_port():
    ports = sorted(glob.glob("/dev/cu.usbmodem*") + glob.glob("/dev/ttyACM*"))
    if len(ports) == 1:
        return ports[0]
    sys.exit(("USB 시리얼 포트가 없습니다. 패드를 꽂으세요." if not ports else "포트가 여럿입니다. --port 로 고르세요: " + ", ".join(ports)))


def save(lines, f, show=None):
    """줄에서 센서 프레임만 골라 CSV로 쓰고 쓴 행 수를 돌려준다. show가 있으면 프레임마다 show(행 수, 센서 값)를 부른다."""
    w = csv.writer(f)
    w.writerow(HEADER)
    n, flushed = 0, time.monotonic()
    try:
        for line in lines:
            frame = parse_frame(line)
            if not frame:
                continue
            ms, mv = frame
            w.writerow(row(ms, mv))
            n += 1
            if show:
                show(n, mv)
            if time.monotonic() - flushed >= 1:  # 중간에 뽑혀도 1 s 전까지는 파일에 남게
                flushed = time.monotonic()
                f.flush()
    except KeyboardInterrupt:
        pass
    return n


def grid(n, mv):
    """센서 값을 패드에 놓인 모양 그대로 적은 글줄(열 이름, 센서 일곱 줄, 요약). 첫 줄이 사용자에게서 먼 쪽, 왼쪽이 왼쪽이다.
    칸 너비가 같아 값이 바뀌어도 센서마다 자리가 그대로다."""
    out = ["  " + "".join(f"{'c' + str(c):>5}" for c in range(COLS))]
    for r in range(ROWS):
        out.append(f"r{r}" + "".join(f"{v:5d}" for v in mv[r * COLS : (r + 1) * COLS]))
    top = mv.index(max(mv))
    out.append(f"{n}행  바닥 {min(mv)} mV  가장 밝은 센서 r{top // COLS}c{top % COLS} +{max(mv) - min(mv)} mV")
    return out


def draw(text, again):
    """글줄을 같은 자리에 다시 쓴다: 두 번째부터는 커서를 그 줄 수만큼 올리고, 줄마다 남은 글자를 지운다(터미널 제어 문자)."""
    sys.stdout.write((f"\x1b[{len(text)}A" if again else "") + "".join(line + "\x1b[K\n" for line in text))
    sys.stdout.flush()


def free_path(path):
    """이미 있는 파일은 덮어쓰지 않는다: 이름 뒤에 -2, -3 …을 붙인 빈 이름을 돌려준다(앞서 잰 값을 지키면서 바로 다시 잴 수 있게)."""
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(path):
        path = f"{stem}-{n}{ext}"
        n += 1
    return path


def main():
    ap = argparse.ArgumentParser(description="패드 센서 값(77개, mV)을 실시간으로 보이며 CSV로 저장한다")
    ap.add_argument("out", help="만들 CSV 파일(이미 있으면 이름 뒤에 -2, -3 …을 붙인다)")
    ap.add_argument("--port", help="시리얼 포트, 또는 pad-usb --record 파일. 없으면 꽂힌 포트를 찾는다")
    a = ap.parse_args()
    out = free_path(os.path.expanduser(a.out))
    src = a.port or find_port()
    live = stat.S_ISCHR(os.stat(src).st_mode)
    lines = serial_lines(open_serial(src)) if live else open(src, encoding="ascii", errors="replace")  # CSV를 만들기 전에 연다
    print(f"{src} → {out}" + ("  (Ctrl+C로 끝냄)" if live else ""))
    drawn = []

    def show(n, mv):  # 포트에서 읽는 동안: 센서마다 고정된 자리에서 값만 바뀐다
        draw(grid(n, mv), bool(drawn))
        drawn[:] = [True]

    with open(out, "x", newline="") as f:
        n = save(lines, f, show if live else None)  # 기록 파일을 바꿀 때는 화면에 내지 않는다
    print(f"{n}행 저장: {out}")
    if not n:
        print("센서 줄(F)이 하나도 없었습니다. 포트가 패드인지 확인하세요.", file=sys.stderr)


if __name__ == "__main__":
    main()
