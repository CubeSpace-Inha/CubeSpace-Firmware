#!/usr/bin/env python3
"""pad_test 실시간 보기: 센서 11 × 7(가로 11열 × 세로 7행)의 지금 값과 최댓값(mV)을 표로 보여 준다.

실행: python3 pad_view.py [포트]   (포트를 빼면 /dev/cu.usbmodem*를 찾는다)
키: r = 최댓값 지우기, q = 끝. 보드로 보냄: z = 자가진단 다시, t = LED 위치 표시 켜기/끄기, b = 위치 표시 기준 다시, o = LED 끄기
w = 화면 창 표시 켜기/끄기(처음은 켬, macOS만): 지금 떠 있는 창을 패드 LED 전체(테두리 포함)에 그린다(pad_windows.py).
표준 라이브러리만 쓴다(pyserial 필요 없음).
"""
import glob, os, select, sys, termios, time, tty

from pad_windows import COLS as WIN_COLS, ROWS as WIN_ROWS, window_grid, window_line

ROWS, COLS = 7, 11
LIT_MV = 20  # 이 값을 넘는 칸은 노란색(빛을 받음)
WIN_POLL_S = 0.3   # 창 자리를 읽는 간격
WIN_RESEND_S = 2.0  # 바뀌지 않아도 다시 보내는 간격(보드가 리셋되면 창 그림을 잃는다)


def find_port():
    if len(sys.argv) > 1:
        return sys.argv[1]
    ports = sorted(glob.glob("/dev/cu.usbmodem*"))
    return ports[0] if ports else None


def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    # 반드시 raw로 둔다. 에코가 켜져 있으면 받은 글자가 보드로 되돌아가 pad_test가 키로 읽는다
    # ("# selfcheck"의 l = LED 전체 켜기, h = 멈춤). HUPCL을 꺼서 닫을 때 DTR·RTS를 건드리지 않는다.
    a[0] = a[1] = a[3] = 0
    a[2] = (a[2] | termios.CLOCAL | termios.CREAD) & ~termios.HUPCL
    termios.tcsetattr(fd, termios.TCSANOW, a)
    return fd


def draw(cur, mx, msgs, port, n, state):
    out = ["\x1b[H\x1b[2J", f"pad_test 보기   포트 {port}   받은 줄 {n}   (r 최댓값 지우기 · z 자가진단 · t 위치 표시 · b 기준 다시 · o LED 끄기 · w 창 표시 · q 끝)\n{state}\n\n"]
    for title, grid in (("지금 (mV)", cur), ("최대 (mV)", mx)):
        out.append(f"{title}\n       " + "".join(f"{'c' + str(c):>6}" for c in range(COLS)) + "\n")
        for r in range(ROWS):
            cells = "".join(
                f"\x1b[1;33m{v:6d}\x1b[0m" if v > LIT_MV else f"\x1b[2m{v:6d}\x1b[0m" for v in grid[r]
            )
            out.append(f"  mux{r}{cells}\n")
        out.append("\n")
    out.append("보드 메시지:\n" + "".join(f"  {m}\n" for m in msgs[-10:]))
    sys.stdout.write("".join(out))
    sys.stdout.flush()


def main():
    cur = [[0] * COLS for _ in range(ROWS)]
    mx = [[0] * COLS for _ in range(ROWS)]
    msgs, n, buf, fd, port, last = [], 0, b"", None, None, 0.0
    win_on, win_sent, win_at, win_poll, win_n = True, None, 0.0, 0.0, 0
    state = ""  # CSV 줄의 led·gpio38. 부팅 때 찍힌 "# ADAPTER OFF"는 메시지 10줄 밖으로 밀려나므로 따로 늘 보인다
    old = termios.tcgetattr(sys.stdin) if sys.stdin.isatty() else None
    if old:
        tty.setcbreak(sys.stdin)
    try:
        while True:
            if fd is None:
                port = find_port()
                try:
                    fd = open_port(port) if port else None
                    if fd is not None:
                        msgs.append(f"[연결] {port}")
                        win_sent = None   # 새로 붙으면 창 그림을 곧바로 보낸다
                except OSError as e:
                    msgs.append(f"[열기 실패] {e}")
                if fd is None:
                    time.sleep(0.3)
            ready, _, _ = select.select(([sys.stdin] if old else []) + ([fd] if fd is not None else []), [], [], 0.1)
            if sys.stdin in ready:
                k = sys.stdin.read(1)
                if k == "q":
                    break
                if k == "r":
                    mx = [[0] * COLS for _ in range(ROWS)]
                if k == "w":
                    win_on, win_sent = not win_on, None
                if k in ("z", "t", "b", "o") and fd is not None:
                    os.write(fd, k.encode())
            if fd is not None and fd in ready:
                try:
                    chunk = os.read(fd, 8192)
                except OSError:
                    chunk = b""
                if not chunk:  # 보드가 리셋되거나 뽑히면 포트가 사라진다. 다시 찾는다
                    os.close(fd)
                    fd = None
                    msgs.append("[끊김] 다시 찾는 중")
                    continue
                *lines, buf = (buf + chunk).split(b"\n")
                for raw in lines:
                    line = raw.decode("utf-8", "replace").strip()
                    f = line.split(",")
                    if len(f) == 3 + ROWS * COLS + 1 and f[0].isdigit():
                        try:
                            vals = [int(x) for x in f[3:3 + ROWS * COLS]]
                        except ValueError:
                            continue
                        n += 1
                        state = (f"어댑터 {'있음' if f[-1] == '0' else '없음'}(GPIO38 = {f[-1]})   "
                                 f"LED 출력 {'켬' if f[1] == '1' else '끔'}")
                        for i, v in enumerate(vals):
                            cur[i // COLS][i % COLS] = v
                            mx[i // COLS][i % COLS] = max(mx[i // COLS][i % COLS], v)
                    elif line.startswith("#") or "invalid header" in line or "rst:" in line:
                        if not msgs or msgs[-1] != line:
                            msgs.append(line)
            now = time.time()
            if fd is not None and now - win_poll >= WIN_POLL_S:
                win_poll = now
                try:
                    grid, win_n = window_grid() if win_on else (["." * WIN_COLS] * WIN_ROWS, 0)
                except OSError as e:   # CoreGraphics를 못 부르면 창 표시만 멈춘다
                    grid, win_n, win_on = ["." * WIN_COLS] * WIN_ROWS, 0, False
                    msgs.append(f"[창 읽기 실패] {e}")
                line = window_line(grid)
                if line != win_sent or now - win_at >= WIN_RESEND_S:
                    try:
                        os.write(fd, line)
                        win_sent, win_at = line, now
                    except OSError:
                        pass   # 끊김은 읽기 쪽이 처리한다
            if time.time() - last > 0.2:
                draw(cur, mx, msgs, port, n, state + (f"   창 표시 {'켬' if win_on else '끔'} ({win_n}개)"))
                last = time.time()
    finally:
        if old:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        if fd is not None:
            os.close(fd)
        print()


if __name__ == "__main__":
    main()
