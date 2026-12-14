#!/usr/bin/env python3
"""큐브 펌웨어(.bin)를 패드 USB 시리얼로 보내 큐브 한 칸에 BLE로 올린다. PC 앱은 꺼 둔다.

사용법: cube-ota.command <칸 1~6> <펌웨어.bin> [--port /dev/cu.usbmodemXXXX]
"""

import argparse
import errno
import fcntl
import glob
import hashlib
import os
import re
import select
import sys
import termios
import time
import tty

OTA_CHUNK = 128
OTA_MAX_LEN = 1280 * 1024
OTA_MARKER = b'CUBESPACE_CUBE_OTA_V1'
OTA_MTU_MIN = 136
MAX_PENDING = 4          # 결과가 안 온 O 줄 수
MAX_AHEAD = 8192         # 마지막 진행 보고보다 앞서 보낼 수 있는 바이트
ACK_TIMEOUT = 5.0        # 줄마다 O 결과를 기다리는 시간(s)
STALL_TIMEOUT = 15.0     # 진행이 이 시간 없으면 포기
CONFIRM_TIMEOUT = 90.0   # U 3 이후 U 4 대기(s)
PING_EVERY = 2.0

REASONS = {
    1: '큐브 배터리가 모자랍니다. 도크에 올리거나 충전하세요',
    2: '이미지 크기가 맞지 않습니다',
    3: '조각 순서가 어긋났습니다',
    4: '큐브가 10초 동안 조각을 받지 못했습니다',
    5: '큐브 연결이 끊겼습니다',
    6: '큐브 전압이 낮아 중단했습니다',
    7: '받은 이미지의 SHA-256이 맞지 않습니다',
    8: '큐브 펌웨어 표식이 없습니다',
    9: '큐브 플래시 쓰기에 실패했습니다',
    10: '중단되었습니다',
    11: '이전 업데이트의 확정을 기다리는 중입니다. 잠시 뒤 다시 하세요',
}


def check_image(data):
    if len(data) == 0:
        return '파일 크기가 0입니다'
    if len(data) > OTA_MAX_LEN:
        return f'크기가 너무 큽니다({len(data)} > {OTA_MAX_LEN} 바이트)'
    if data[0] != 0xE9:
        return '첫 바이트가 0xE9가 아닙니다(ESP32 앱 이미지가 아님)'
    if OTA_MARKER not in data:
        return '큐브 펌웨어 표식이 없습니다(패드 이미지일 수 있음)'
    return None


def begin_line(slot, data):
    return b'Q%d%08X%s\n' % (slot, len(data), hashlib.sha256(data).hexdigest().encode())


def data_lines(slot, data):
    for pos in range(0, len(data), OTA_CHUNK):
        yield pos, b'O%d%08X%s\n' % (slot, pos, data[pos:pos + OTA_CHUNK].hex().upper().encode())


def parse_line(line):
    try:
        parts = line.decode('ascii').strip().split(',')
        if parts[0] == 'U' and len(parts) == 4:
            return ('U', *map(int, parts[1:]))
        if parts[0] == 'O' and len(parts) == 4:
            return ('O', int(parts[1]), int(parts[2]), parts[3] == '1')
        if parts[0] == 'C' and len(parts) >= 3:
            return ('C', *parts[1:])
    except (UnicodeDecodeError, ValueError):
        pass
    return None


def open_port(path):
    try:
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except OSError as e:
        if e.errno == errno.EBUSY:
            raise SystemExit(f'{path}: PC 앱을 끄고 다시 실행하세요')
        raise SystemExit(f'{path}: 포트를 열 수 없습니다({e.strerror})')
    try:
        fcntl.ioctl(fd, termios.TIOCEXCL)
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        attrs[4:6] = [termios.B115200] * 2
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except OSError as e:
        os.close(fd)
        if e.errno == errno.EBUSY:
            raise SystemExit(f'{path}: PC 앱을 끄고 다시 실행하세요')
        raise SystemExit(f'{path}: 포트를 설정할 수 없습니다({e.strerror})')
    except termios.error as e:
        os.close(fd)
        raise SystemExit(f'{path}: 포트를 설정할 수 없습니다({e})')
    return fd


def pick_port(arg):
    if arg:
        return arg
    ports = sorted(glob.glob('/dev/cu.usbmodem*'))
    if len(ports) == 1:
        return ports[0]
    raise SystemExit('패드 USB 포트를 찾을 수 없습니다. --port로 지정하세요' if not ports
                     else f'USB 포트가 여럿입니다({", ".join(ports)}). --port로 지정하세요')


class Pad:
    """패드 시리얼 줄 입출력. 기다리는 동안 2초마다 ping을 보낸다."""

    def __init__(self, fd):
        self.fd = fd
        self.buf = b''
        self.last_ping = 0.0
        self.mtu = {}

    def send(self, line):
        while line:
            select.select([], [self.fd], [], 1.0)
            try:
                n = os.write(self.fd, line)
            except BlockingIOError:
                continue
            line = line[n:]

    def event(self, timeout):
        """다음 해석된 줄 하나. timeout 안에 없으면 None."""
        end = time.monotonic() + timeout
        while True:
            now = time.monotonic()
            if now - self.last_ping >= PING_EVERY:
                self.last_ping = now
                self.send(b'ping\n')
            while b'\n' in self.buf:
                raw, self.buf = self.buf.split(b'\n', 1)
                m = re.match(rb'# cube (\d+) mtu (\d+)', raw)
                if m:
                    self.mtu[int(m.group(1))] = int(m.group(2))
                    print(f'\n[패드] 칸 {m.group(1).decode()} MTU {m.group(2).decode()}', flush=True)
                    continue
                # 패드가 알리는 실제 연결 간격(ms). 7.5 ms는 정수로 잘려 7로 온다
                m = re.match(rb'# cube (\d+) itvl (\d+)', raw)
                if m:
                    print(f'\n[패드] 칸 {m.group(1).decode()} 연결 간격 {m.group(2).decode()} ms', flush=True)
                    continue
                ev = parse_line(raw)
                if ev:
                    return ev
            left = end - now
            if left <= 0:
                return None
            if select.select([self.fd], [], [], min(left, 0.1))[0]:
                chunk = os.read(self.fd, 8192)
                if not chunk:
                    raise SystemExit('패드 USB 연결이 끊겼습니다')
                self.buf = (self.buf + chunk)[-65536:]


def fail(msg, code=1):
    print(f'\n실패: {msg}', file=sys.stderr)
    return code


def reason_text(code):
    return REASONS.get(code, f'알 수 없는 이유({code})')


def wait_link(pad, slot):
    pad.send(b'hello\n')
    end = time.monotonic() + 3.0
    up = False
    while (left := end - time.monotonic()) > 0:
        ev = pad.event(left)
        if ev and ev[0] == 'C' and ev[1] == str(slot):
            up = ev[2] == 'up'
    return up


def window_ok(next_off, chunk_len, progress):
    """다음 조각의 끝이 마지막 진행 보고보다 MAX_AHEAD 넘게 앞서지 않는가(큐브 큐는 8192바이트)."""
    return next_off + chunk_len - progress <= MAX_AHEAD


def cube_fail(ctx, reason):
    ctx['cube_aborted'] = True  # 큐브가 이미 중단했으니 otax는 필요 없다
    return fail(reason_text(reason))


def upload(pad, slot, data):
    """BEGIN 뒤의 실패(큐브가 먼저 알린 것 제외)에는 otax를 보내 큐브가 바로 중단하게 한다."""
    ctx = {'began': False, 'cube_aborted': False}
    code = _upload(pad, slot, data, ctx)
    if code and ctx['began'] and not ctx['cube_aborted']:
        try:
            pad.send(b'otax,%d\n' % slot)
        except OSError:
            pass
    return code


def _upload(pad, slot, data, ctx):
    sha4 = int.from_bytes(hashlib.sha256(data).digest()[:4], 'little')
    total = len(data)

    if not wait_link(pad, slot):
        return fail(f'칸 {slot}에 큐브가 연결되어 있지 않습니다', 2)
    if pad.mtu.get(slot, OTA_MTU_MIN) < OTA_MTU_MIN:
        print(f'알림: 칸 {slot} 큐브 연결 MTU({pad.mtu[slot]})가 {OTA_MTU_MIN}보다 작습니다. 올리기가 실패할 수 있습니다')

    # 시작: O 결과(위치 0)와 U 1을 모두 기다린다
    ctx['began'] = True
    pad.send(begin_line(slot, data))
    acked = ready = False
    end = time.monotonic() + ACK_TIMEOUT + 10.0
    while not (acked and ready):
        ev = pad.event(max(0.0, end - time.monotonic()))
        if ev is None:
            return fail('패드나 큐브가 시작에 답하지 않습니다')
        if ev[0] == 'O' and ev[1] == slot and ev[2] == 0:
            if not ev[3]:
                return fail('패드가 시작 명령을 거절했습니다(칸 연결이나 MTU를 확인하세요)')
            acked = True
        elif ev[0] == 'U' and ev[1] == slot:
            if ev[2] == 1:
                ready = True
            elif ev[2] == 5:
                return cube_fail(ctx, ev[3])
        elif ev[0] == 'C' and ev[1] == str(slot) and ev[2] == 'down':
            return fail('큐브 연결이 끊겼습니다')

    # 조각 보내기
    t0 = time.monotonic()
    it = data_lines(slot, data)
    nxt = next(it, None)
    pending = {}  # 위치 -> 보낸 시각
    progress = 0
    last_move = time.monotonic()
    while nxt or pending:
        now = time.monotonic()
        if nxt and len(pending) < MAX_PENDING and window_ok(nxt[0], (len(nxt[1]) - 11) // 2, progress):
            pad.send(nxt[1])
            pending[nxt[0]] = now
            nxt = next(it, None)
            ev = pad.event(0)
        else:
            ev = pad.event(0.05)
        now = time.monotonic()
        if ev:
            if ev[0] == 'O' and ev[1] == slot and ev[2] < total:
                if not ev[3]:
                    return fail(f'패드가 조각(위치 {ev[2]})을 거절했습니다')
                if pending.pop(ev[2], None) is not None:
                    last_move = now
            elif ev[0] == 'U' and ev[1] == slot:
                if ev[2] == 2:
                    progress = max(progress, ev[3])
                    last_move = now
                    print(f'\r{progress * 100 // total:3d}% ({progress}/{total}) {now - t0:5.1f}s', end='', flush=True)
                elif ev[2] == 5:
                    return cube_fail(ctx, ev[3])
            elif ev[0] == 'C' and ev[1] == str(slot) and ev[2] == 'down':
                return fail('큐브 연결이 끊겼습니다')
        if any(now - t > ACK_TIMEOUT for t in pending.values()):
            return fail('패드가 조각 결과를 보내지 않았습니다')
        if now - last_move > STALL_TIMEOUT:
            return fail('진행이 멈췄습니다')
    print(f'\r100% ({total}/{total}) {time.monotonic() - t0:5.1f}s')

    # 끝: otae의 O 결과, U 3, U 4
    pad.send(b'otae,%d\n' % slot)
    end_acked = done = relinked = False
    deadline = time.monotonic() + CONFIRM_TIMEOUT
    while True:
        ev = pad.event(max(0.0, deadline - time.monotonic()))
        if ev is None:
            if relinked:
                return fail('큐브가 다시 붙었지만 확정이 오지 않았습니다 → 이전 펌웨어로 돌아간 것으로 보입니다')
            if done or end_acked:
                return fail('확정이 오지 않았습니다. 새 펌웨어가 60 s 안에 패드와 다시 붙지 못해 '
                            '큐브가 이전 펌웨어로 돌아간 것으로 보입니다')
            return fail('확정 보고를 기다리다 시간이 지났습니다(90초)')
        if ev[0] == 'O' and ev[1] == slot and ev[2] == total:
            if not ev[3]:
                return fail('패드가 끝 명령을 거절했습니다')
            end_acked = True
        elif ev[0] == 'U' and ev[1] != slot and ev[2] == 4 and ev[3] == sha4 and (done or end_acked):
            # 다시 시작한 큐브는 패드의 빈 칸 중 가장 낮은 칸을 받는다: 다른 칸에서 온 확정도 이 이미지면 받는다
            print(f'큐브가 칸 {ev[1]}(으)로 다시 붙었습니다')
            return 0
        elif ev[0] == 'C' and ev[2] == 'up' and (done or end_acked):
            relinked = True
        elif ev[0] == 'U' and ev[1] == slot:
            if ev[2] == 3 and not done:
                done = True
                print('다 받았습니다. 큐브가 다시 시작해 확정하는 중...')
            elif ev[2] == 4:
                if ev[3] == sha4:
                    return 0
                return fail(f'확정된 이미지가 다릅니다(받은 {ev[3]:08X}, 기대 {sha4:08X})')
            elif ev[2] == 5:
                return cube_fail(ctx, ev[3])
        elif ev[0] == 'C' and ev[1] == str(slot) and ev[2] == 'down' and not (done or end_acked):
            return fail('큐브 연결이 끊겼습니다')


def main():
    ap = argparse.ArgumentParser(description='큐브 펌웨어를 패드 BLE로 올린다. PC 앱은 끄고 실행한다.')
    ap.add_argument('slot', type=int, choices=range(1, 7), metavar='칸', help='큐브 칸(1~6)')
    ap.add_argument('image', metavar='펌웨어.bin', help='큐브 펌웨어 이미지')
    ap.add_argument('--port', help='패드 포트(기본: /dev/cu.usbmodem* 하나뿐일 때)')
    args = ap.parse_args()

    try:
        with open(args.image, 'rb') as f:
            data = f.read()
    except OSError as e:
        raise SystemExit(f'{args.image}: 읽을 수 없습니다({e.strerror})')
    why = check_image(data)
    if why:
        raise SystemExit(f'{args.image}: {why}')

    fd = open_port(pick_port(args.port))
    pad = Pad(fd)
    t0 = time.monotonic()
    try:
        code = upload(pad, args.slot, data)
    except KeyboardInterrupt:
        try:
            pad.send(b'otax,%d\n' % args.slot)
        except OSError:
            pass
        print('\n중단했습니다', file=sys.stderr)
        return 130
    finally:
        os.close(fd)
    if code == 0:
        print(f'완료: 큐브 칸 {args.slot}이 새 펌웨어로 확정되었습니다({time.monotonic() - t0:.1f}초)')
    return code


if __name__ == '__main__':
    sys.exit(main())
