#!/usr/bin/env python3
"""지금 화면에 떠 있는 창을 패드 LED 전체(24 × 16칸, 테두리 포함) 그림으로 바꾼다. pad_view.py가 'W' 줄로 보드에 보낸다.

macOS만: CoreGraphics의 CGWindowListCopyWindowInfo로 창 자리(kCGWindowBounds)·층·주인 프로세스를 읽는다.
  창 자리만 쓰고 창 제목은 읽지 않는다(제목은 화면 기록 권한이 있어야 나온다).
  Windows는 Win32(EnumWindows·GetWindowRect)로 같은 일을 하면 되지만 여기에는 아직 없다.
그리는 규칙: 맨 앞 창부터 보며, 창마다 그 사각형의 둘레 칸만 켠다. 앞 창이 이미 덮은 칸은 뒤 창이 켜지 않는다(가려진 창은 지워진다).
  색은 프로그램마다 하나(주인 pid로 고름). 화면은 주 모니터 하나만 보고, 패드 LED 전체에 가로·세로 따로 늘려 맞춘다.

혼자 실행: python3 pad_windows.py   → 지금 창 그림을 글자로 1초마다 찍는다(보드 없이 확인).
표준 라이브러리만 쓴다.
"""
import ctypes as C
import math
import sys
import time

COLS, ROWS = 24, 16   # pad_test.ino WIN_COLS × WIN_ROWS
COLORS = 6            # pad_test.ino WIN_COLOR 개수, 글자 '1' ~ '6'
MIN_PX = 40           # 이보다 좁거나 낮은 창은 버린다(툴팁·작은 떠 있는 창)


def grid_from_rects(screen, wins):
    """screen = (x, y, w, h), wins = [(x, y, w, h, color 1~6), ...] 맨 앞 창부터. 반환: ROWS개의 COLS글자 문자열."""
    sx, sy, sw, sh = screen
    cell = [["."] * COLS for _ in range(ROWS)]
    taken = [[False] * COLS for _ in range(ROWS)]
    for x, y, w, h, color in wins:
        # 창 가장자리를 칸 번호로. 오른쪽·아래 끝은 1e-6을 빼고 올림해 반반으로 나눈 두 창이 같은 칸을 쓰지 않게 한다
        c0 = max(0, int((x - sx) / sw * COLS))
        r0 = max(0, int((y - sy) / sh * ROWS))
        c1 = min(COLS - 1, math.ceil((x + w - sx) / sw * COLS - 1e-6) - 1)
        r1 = min(ROWS - 1, math.ceil((y + h - sy) / sh * ROWS - 1e-6) - 1)
        if c1 < c0 or r1 < r0:
            continue   # 화면 밖
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if taken[r][c]:
                    continue
                if r in (r0, r1) or c in (c0, c1):
                    cell[r][c] = str(color)
                taken[r][c] = True
    return ["".join(row) for row in cell]


class _Rect(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double), ("w", C.c_double), ("h", C.c_double)]


_libs = None


def _load():
    """(CoreGraphics, CoreFoundation). 처음 부를 때 한 번만 연다."""
    global _libs
    if _libs:
        return _libs
    _cg = C.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    _cf = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    _cg.CGMainDisplayID.restype = C.c_uint32
    _cg.CGDisplayBounds.argtypes = [C.c_uint32]
    _cg.CGDisplayBounds.restype = _Rect
    _cg.CGWindowListCopyWindowInfo.argtypes = [C.c_uint32, C.c_uint32]
    _cg.CGWindowListCopyWindowInfo.restype = C.c_void_p
    _cg.CGRectMakeWithDictionaryRepresentation.argtypes = [C.c_void_p, C.POINTER(_Rect)]
    _cg.CGRectMakeWithDictionaryRepresentation.restype = C.c_bool
    _cf.CFArrayGetCount.argtypes = [C.c_void_p]
    _cf.CFArrayGetCount.restype = C.c_long
    _cf.CFArrayGetValueAtIndex.argtypes = [C.c_void_p, C.c_long]
    _cf.CFArrayGetValueAtIndex.restype = C.c_void_p
    _cf.CFDictionaryGetValue.argtypes = [C.c_void_p, C.c_void_p]
    _cf.CFDictionaryGetValue.restype = C.c_void_p
    _cf.CFNumberGetValue.argtypes = [C.c_void_p, C.c_long, C.c_void_p]
    _cf.CFNumberGetValue.restype = C.c_bool
    _cf.CFRelease.argtypes = [C.c_void_p]
    _libs = (_cg, _cf)
    return _libs


def _key(name):
    return C.c_void_p.in_dll(_load()[0], name).value


def _num(d, key, kind, ctype):
    _cf = _load()[1]
    v = _cf.CFDictionaryGetValue(d, _key(key))
    out = ctype()
    if not v or not _cf.CFNumberGetValue(v, kind, C.byref(out)):
        return None
    return out.value


def screen_windows():
    """(주 화면 사각형, [(x, y, w, h, pid), ...] 맨 앞 창부터). 읽지 못하면 창 목록이 빈다."""
    _cg, _cf = _load()
    b = _cg.CGDisplayBounds(_cg.CGMainDisplayID())
    screen = (b.x, b.y, b.w, b.h)
    ON_SCREEN_ONLY, EXCLUDE_DESKTOP = 1 << 0, 1 << 4
    arr = _cg.CGWindowListCopyWindowInfo(ON_SCREEN_ONLY | EXCLUDE_DESKTOP, 0)
    wins = []
    if not arr:
        return screen, wins
    try:
        for i in range(_cf.CFArrayGetCount(arr)):
            d = _cf.CFArrayGetValueAtIndex(arr, i)
            layer = _num(d, "kCGWindowLayer", 4, C.c_int64)          # kCFNumberSInt64Type
            alpha = _num(d, "kCGWindowAlpha", 6, C.c_double)         # kCFNumberFloat64Type
            pid = _num(d, "kCGWindowOwnerPID", 4, C.c_int64)
            if layer != 0 or (alpha is not None and alpha <= 0):
                continue   # 0층이 보통 앱 창이다. 메뉴 막대·Dock·알림은 다른 층
            r = _Rect()
            bounds = _cf.CFDictionaryGetValue(d, _key("kCGWindowBounds"))
            if not bounds or not _cg.CGRectMakeWithDictionaryRepresentation(bounds, C.byref(r)):
                continue
            if r.w < MIN_PX or r.h < MIN_PX:
                continue
            wins.append((r.x, r.y, r.w, r.h, pid or 0))
    finally:
        _cf.CFRelease(arr)
    return screen, wins


def window_grid():
    """지금 창 그림(ROWS개의 COLS글자)과 창 개수. macOS가 아니면 빈 그림."""
    if sys.platform != "darwin":
        return ["." * COLS] * ROWS, 0
    screen, wins = screen_windows()
    if screen[2] <= 0 or screen[3] <= 0:
        return ["." * COLS] * ROWS, 0
    colored = [(x, y, w, h, 1 + pid % COLORS) for x, y, w, h, pid in wins]
    return grid_from_rects(screen, colored), len(wins)


def window_line(grid):
    """보드로 보낼 한 줄(bytes)."""
    return b"W" + "".join(grid).encode() + b"\n"


if __name__ == "__main__":
    try:
        while True:
            grid, n = window_grid()
            print(f"\x1b[H\x1b[2J창 {n}개 (Ctrl-C로 끝)\n+" + "-" * COLS + "+")
            for row in grid:
                print("|" + row + "|")
            print("+" + "-" * COLS + "+")
            time.sleep(1)
    except KeyboardInterrupt:
        print()
