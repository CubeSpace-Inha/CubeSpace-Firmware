// CB-36.4 큐브 출력 부품. 사용자 원본 STL(ref/cb364_*.stl)을 불러와 필요한 곳만 더하고 뺀다.
// 모든 부품은 출력 방향 그대로 낸다(원점 = 부품 최소 모서리, z = 0이 베드).
//   body  : 큐브 윗면이 베드. 큐브 좌표로는 (x, 36.4 - y, 36.4 - z)
//   lid   : 바깥 바닥면이 베드. 큐브 좌표와 같다(앞 = y 0, 접점이 앞)
//   tray, frame, cap, plunger : 원본 방향 그대로
// 실행(샌드박스): arch -x86_64 /Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD
//   --backend=Manifold -D 'part="body"' -D 'button=true' -o body.stl cb364.scad

part = "body";      // body | lid | tray | frame | cap | plunger
button = true;      // false = 버튼 없는 판(두드림 켜기 구상용)

L = 36.4;
eps = 0.01;

// 도크 방향 키: 큐브 뒤-왼쪽 세로 모서리, 아래쪽(뚜껑 판 + 몸통 보스 구간)만 45° 모따기.
// 벽이 1.5라 전체 높이로 깎으면 벽이 뚫린다. 보스 구간은 속이 차 있어 3.0을 깎아도 된다.
KEY = 3.0;
BOSS_Z0 = 29.2;            // 몸통(출력 방향) 모서리 보스가 시작하는 높이
PILOT_Z0 = 29.7;           // 몸통 나사 구멍 바닥
PILOT_D = 1.4;
BODY_H = 34.9;             // 몸통 높이(뚜껑 판 1.5와 합쳐 36.4)
// 키 모서리의 나사만 대각선 안쪽으로 0.7 옮긴다. 그대로 두면 접시 자리와 모따기 사이 살이 0.1.
OLD_BODY_PILOT = [3.0, 3.0];     // 몸통 출력 좌표
NEW_BODY_PILOT = [3.65, 3.65];
OLD_LID_HOLE = [2.9, 33.5];      // 뚜껑(큐브) 좌표
NEW_LID_HOLE = [3.65, 32.75];

// 버튼(몸통 출력 좌표): +X 벽, 구멍 Ø6.4, 중심 y 18.2, z 15.4.
// 버튼 없는 판은 구멍을 막고, 안쪽 버튼 받침 막대(x 30.9~34.9, y 9.8~26.6, z 8.95~17.05)도 뺀다(11/10).
// 벽 안면(34.9)과 면이 딱 겹치지 않게 0.05 앞에서 멈춘다(벽을 파면 0.05 천장이 생긴다).
WALL = 1.5;
BTN_Y = [9.8, 26.6];
BTN_Z = [12.2, 18.6];
BTN_GUIDE = [[30.5, 9.7, 8.9], [L - WALL - 0.05, 26.7, 17.3]];

// S1 칸(뚜껑 좌표): 원본 안쪽 폭은 y 28.1~33.3(5.2)인데 실측 S1 두께가 6이라 안 들어간다.
// 6 + 0.2 × 2 = 6.4로 넓힌다. 앞쪽 A2(뒤 끝 y 26.8)와 0.3을 두려고 중심을 0.2 뒤(y 30.9, 플런저 구멍 30.7)로,
// 뒷벽은 0.6만 남긴다(뒤로 몸통 안벽 34.9). 앞벽 0.6은 앞으로 옮긴다.
// 오른쪽 끝 멈춤(x 24.8~25.8, y 27.5~28.3, z 5.5~8.5)과 왼쪽 벽(x 10.4~11.4)은 그대로 둔다.
S1_Y = [27.7, 34.1];
S1_WALL = 0.6;
S1_X = [11.45, 24.75];     // 왼쪽 벽 안면(11.4)·멈춤(24.8)과 면이 딱 겹치지 않게 0.05 안쪽
S1_TOP = 5.5;              // 원본 앞·뒤 벽 높이

// 매트릭스 USB-C 홈(틀 출력 좌표): 원본 폭 8.4(x 12.3~20.7)는 USB-C 단자(보통 약 9, 실측 안 함)보다 좁다.
// 중심 그대로 9.6으로 넓힌다. 깊이 y 2.8~3.8은 원본과 같고, 높이는 위 0.2 고리까지 터서(z 1~6.2)
// 고리가 홈 위에 1 떠 있는 오버행을 없앤다.
USB_X = [16.5 - 4.8, 16.5 + 4.8];

// 트레이 SW2 받침: x 24.4~27.5, y 14.1~18.9, z 2.55~3.55. 공중에 뜬 판(3.1 내밂)이다.
// 바로 아래 벽에 창(z 1~2.55, SW2 선 통로로 봄)이 있어 채우지 않고, 출력 뒤 떼는 얇은 상자를 받친다.
// 상자 윗면과 받침 사이 0.2(한 층) = 슬라이서 서포트 틈과 같은 값.
TAB_SUPPORT = [[24.9, 14.4, 0], [27.3, 18.6, 2.35]];
TAB_SUPPORT_WALL = 0.45;

module ref(n) { import(str("ref/cb364_", n, ".stl"), convexity = 10); }

module box(a, b) { translate(a) cube(b - a); }

// 출력 방향에서 보스 밑이 공중에 뜨므로 45° 받침을 덧댄다(보스 4.5 × 4.5, 벽 1.5).
// 보스·벽과 면이 딱 맞닿지 않게 0.2씩 파고든다(맞닿으면 메시가 꼬인다). 바깥 모서리는 R≈1.25로
// 둥글어서 받침은 x, y ≥ 1.0에서만 시작한다(밖으로 삐져나오지 않게).
module boss_gusset() {
    hull() {
        translate([1.0, 1.0, BOSS_Z0 - eps]) cube([4.4 - 1.0, 4.4 - 1.0, 0.2]);   // 보스 옆면(4.5)보다 0.1 안쪽
        translate([1.0, 1.0, BOSS_Z0 - 3.0]) cube([WALL - 1.0 - 0.1, WALL - 1.0 - 0.1, eps]);
    }
}

module body() {
    difference() {
        union() {
            ref("body");
            for (m = [[0, 0], [1, 0], [0, 1], [1, 1]])
                translate([m[0] * L, m[1] * L, 0]) mirror([m[0], 0, 0]) mirror([0, m[1], 0]) boss_gusset();
            // 옛 나사 구멍 메움
            translate([OLD_BODY_PILOT[0], OLD_BODY_PILOT[1], PILOT_Z0 - eps])
                cylinder(d = PILOT_D + 0.2, h = BODY_H - PILOT_Z0 + eps, $fn = 32);
            if (!button) box([L - WALL, BTN_Y[0], BTN_Z[0]], [L, BTN_Y[1], BTN_Z[1]]);
        }
        // 키 모따기: 출력 좌표의 (0,0) 모서리 = 큐브 뒤-왼쪽
        translate([0, 0, BOSS_Z0]) linear_extrude(L)
            polygon([[-1, -1], [KEY, -1], [KEY, 0], [0, KEY], [-1, KEY]]);
        translate([NEW_BODY_PILOT[0], NEW_BODY_PILOT[1], PILOT_Z0]) cylinder(d = PILOT_D, h = L, $fn = 32);
        if (!button) box(BTN_GUIDE[0], BTN_GUIDE[1]);
    }
}

// 접시머리 M2 구멍: 바닥면 Ø4.2에서 90°로 좁아져 Ø2.2 관통(원본과 같음)
module csk_hole(c) {
    translate([c[0], c[1], -eps]) {
        cylinder(d = 2.2, h = 3, $fn = 32);
        cylinder(d1 = 4.2, d2 = 2.2, h = 1.0, $fn = 32);
    }
}

module lid() {
    difference() {
        union() {
            ref("lid");
            translate([OLD_LID_HOLE[0], OLD_LID_HOLE[1], 0]) cylinder(d = 4.4, h = 1.5, $fn = 32);
        }
        // 키 모따기: 큐브 뒤-왼쪽 = 뚜껑 (0, L)
        translate([0, L, -1]) linear_extrude(L)
            polygon([[-1, 1], [-1, -KEY], [0, -KEY], [KEY, 0], [KEY, 1]]);
        csk_hole(NEW_LID_HOLE);
        // 칸 바닥을 통째로 0.05 더 판다(1.45). 원본 바닥 1.5와 면이 딱 겹치면 메시가 꼬이고,
        // 넓힌 띠만 남기면 S1 밑에 턱이 생긴다.
        box([S1_X[0], S1_Y[0], 1.45], [S1_X[1], 28.3, 9]);     // 멈춤(y ~28.3) 옆은 x 24.8 앞까지만
        box([S1_X[0], 28.3, 1.45], [25.9, S1_Y[1], 9]);
    }
    // 옮긴 앞벽(옛 앞벽 자리 y 27.5~28.1은 위에서 비웠다)
    box([10.45, S1_Y[0] - S1_WALL, 1.5 - eps], [25.8, S1_Y[0], S1_TOP]);   // x 10.45: 왼쪽 벽 바깥면(10.4)과 겹치지 않게
}

module tray() {
    if (button) union() {
        ref("tray");
        difference() {
            box(TAB_SUPPORT[0], TAB_SUPPORT[1]);
            box(TAB_SUPPORT[0] + [TAB_SUPPORT_WALL, TAB_SUPPORT_WALL, -1],
                TAB_SUPPORT[1] - [TAB_SUPPORT_WALL, TAB_SUPPORT_WALL, -1]);
        }
    }
    else difference() { ref("tray"); box([24.4 + eps, -1, -1], [30, 40, 20]); }
}

module frame() {
    difference() {
        ref("frame");
        box([USB_X[0], 2.8, 1.0], [USB_X[1], 3.8 + 0.1, 6.3]);
    }
}

if (part == "body") body();
else if (part == "lid") lid();
else if (part == "tray") tray();
else if (part == "frame") frame();
else ref(part);
