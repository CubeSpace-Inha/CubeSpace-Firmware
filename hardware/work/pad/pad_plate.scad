// CUBE SPACE 패드 Rev B — 센서·LED 판 (파라메트릭)
// 기준: output/pad-design/CUBE_SPACE_패드_설계서.md 3절. 격자 상수는 work/build_pad_layout.py와 같은 값.
// 좌표: 판 좌표(원점 뒤 왼쪽 모서리, X 오른쪽, Y 사용자 쪽)를 그대로 SCAD x, y로 쓴다.
//       모든 형상이 y = H/2에 대해 대칭이라 Y 방향을 뒤집어도 같은 물건이다. Z = 0은 판 밑면(출력 바닥면).
// 실행: openscad --backend=Manifold -D 'piece="full"' -o 센서LED판.stl pad_plate.scad

piece = "full";            // "full" | "pillars"(끼움 기둥 10/12/15/19 각 6개) | "coupon"(공차 쿠폰, T0)

// ---- 판
W = 234; H = 167; T = 3;  // 판 234 × 167 × 3 한 장

// ---- 격자 (build_pad_layout.py와 동일)
led_pitch = 1000 / 120;   // LED 가로·세로 간격 8.333
pitch = 2 * led_pitch;    // 센서 간격 16.667
s_cols = 11; s_rows = 7;  // 센서 열·행
leds = 24; l_rows = 16;   // 줄당 LED 수, 스트립 줄 수

// ---- 구멍·턱·기둥 (쿠폰 T0으로 확정할 변수)
d_sensor = 3.2;           // 센서 구멍 시작값
ridge_w = 3.1;            // 안내 턱 폭
ridge_h = 0.5;            // 안내 턱 높이
ridge_gap = 2.6;          // 센서 있는 틈: 구멍 중심에서 턱 끝까지
d_pillar = 7;             // 끼움 기둥 바깥지름(판과 따로 출력, "pillars" 조각)
d_pillar_hole = 3.4;      // 기둥 관통 구멍(M3). 판(full)에는 이 구멍만 뚫는다
edge = 4.5;               // 기둥 중심 ~ 판 끝
pillar_x = [edge, W / 2, W - edge];
d_wire = 4.0;             // 배선 구멍: AWG20 두 가닥 + 데이터선 외접 3.88. 쿠폰 Ø3.6/4.0/4.4로 T0 확인
wire_gap = 4;             // 스트립 끝 ~ 배선 구멍 중심. 스트립 접합 방식 (다)면 판 출력 전 팀이 다시 정해 03에 적는다(부품 호환성 검증 6.1절)

// ---- 판 밑면 제어 기판 자리 (부품 호환성 검증 5.3절, I-27). 정해진 값만 적었다.
standoff_h = 1.5;         // 받침 돌기 높이(판 밑면 ~ 기판 납땜면 틈). T0 Zero 판정에 따라 1.3
ctrl_win = [15, 0.5, 96.3, 26.5]; // 제어 기판 창 x0, y0, x1, y1 (조각 32 × 10 구멍 = 81.3 × 25.4, 06-기판-납땜 1.1절)
// 받침 돌기 자리·지름은 docs/01-하드웨어/06-기판-납땜.md 8절(12개, Ø3, 높이 standoff_h), USB 멈춤턱은 x 96.5~100, y 0.5~9.5, 판 밑면에서 3.1 아래까지.
// 둘 다 아직 plate()에 넣지 않았다. 판과 한 몸이면 밑면이 평평하지 않아 '평판 면을 바닥으로, 서포트 없음' 출력이 안 되므로,
// 만드는 법(판을 뒤집어 출력 / 따로 출력해 붙임)을 정한 뒤(미정 H8) 넣는다. 그 전에는 판(full)을 출력하지 않는다.
function dc_slot_w(od) = od + 0.5;   // 뒷벽 DC 홈 폭 = 어댑터 DC 선 외경 실측(T0) + 0.5

fn_hole = 32;
eps = 0.01;

// ---- 좌표
sx = [for (c = [0:s_cols - 1]) W / 2 + (c - (s_cols - 1) / 2) * pitch];
sy = [for (r = [0:s_rows - 1]) H / 2 + (r - (s_rows - 1) / 2) * pitch];
ly = [for (k = [0:l_rows - 1]) H / 2 + (k - (l_rows - 1) / 2) * led_pitch];
strip_x0 = W / 2 - leds * led_pitch / 2;
strip_x1 = W / 2 + leds * led_pitch / 2;
sensors = [for (y = sy) for (x = sx) [x, y]];
mounts = [for (y = [edge, H - edge]) for (x = pillar_x) [x, y]];
wires = [for (y = ly) for (x = [strip_x0 - wire_gap, strip_x1 + wire_gap]) [x, y]];
gaps = [for (k = [0:l_rows - 2]) (ly[k] + ly[k + 1]) / 2];             // 줄 사이 틈 중심 y
function has_sensor(y) = min([for (s = sy) abs(y - s)]) < 1e-6;
// 안내 턱 [y, x0, x1]: 센서 없는 틈은 전체 길이, 센서 있는 틈은 구멍 사이
ridges = [for (y = gaps) each has_sensor(y)
    ? [for (c = [0:s_cols - 2]) [y, sx[c] + ridge_gap, sx[c + 1] - ridge_gap]]
    : [[y, strip_x0, strip_x1]]];

// 검증용 출력 (work/pad 밖 스크립트가 CSV·배치 스크립트와 대조)
if (piece == "full") { echo(SENSORS = sensors); echo(MOUNTS = mounts); echo(WIRES = wires); echo(RIDGES = ridges); }
assert(len(sensors) == 77 && len(mounts) == 6 && len(wires) == 32 && len(ridges) == 8 + 7 * 10);

module holes(pts, d) {
    for (p = pts) translate([p[0], p[1], -eps]) cylinder(d = d, h = T + ridge_h + 2 * eps, $fn = fn_hole);
}

module plate() {
    difference() {
        union() {
            cube([W, H, T]);
            for (r = ridges) translate([r[1], r[0] - ridge_w / 2, T - eps]) cube([r[2] - r[1], ridge_w, ridge_h + eps]);
        }
        holes(sensors, d_sensor);
        holes(mounts, d_pillar_hole);
        holes(wires, d_wire);
    }
}

// ---- 끼움 기둥: Ø7 / 관통 Ø3.4, 높이 10 · 12 · 15 · 19를 6개씩 (설계서 2.1·3.2·9절, 본판에서 광학 공간 비교용)
module pillars() {
    hs = [10, 12, 15, 19];
    for (i = [0:3]) for (j = [0:5]) translate([j * 12, i * 12, 0]) difference() {
        cylinder(d = d_pillar, h = hs[i], $fn = 48);
        translate([0, 0, -eps]) cylinder(d = d_pillar_hole, h = hs[i] + 2 * eps, $fn = fn_hole);
    }
}

// ---- 공차 쿠폰 (설계서 3.3절, T0): 센서 구멍 Ø3.0 ~ 3.4, 안내 턱 폭 2.9 / 3.1 / 3.3, 길이 60,
//      센서 줄 턱 3.1 / 2.9, 배선 구멍 Ø3.6 / 4.0 / 4.4 (부품 호환성 검증 5.3절 d_wire 행, I-20·I-21)
// 턱은 폭마다 8.333 간격으로 한 쌍 → 그 사이에 스트립(폭 5)을 눕혀 본다. 센서 줄은 실제 판과 같은 "구멍 사이 턱".
// 배선 구멍은 판처럼 턱 끝에서 wire_gap 떨어진 줄 중심에 둔다. 쿠폰 외곽 96 × 68(03 2.4: 가정값 84 × 68을 오른쪽으로 12 늘림).
// 배치와 새김 글자는 [가정].
module coupon() {
    cw = 96; ch = 68; x0 = 12; y0 = 4; len = 60;
    widths = [2.9, 3.1, 3.3]; ds = [3.0, 3.1, 3.2, 3.3, 3.4]; dw = [3.6, 4.0, 4.4];
    hx = [for (i = [0:4]) cw / 2 + (i - 2) * pitch]; hy = 52;
    srows = [[hy, ridge_w], [hy + led_pitch, 2.9]];   // 센서 줄 [y, 턱 폭]
    difference() {
        union() {
            cube([cw, ch, T]);
            for (i = [0:2]) for (j = [0:1]) translate([x0, y0 + (2 * i + j) * led_pitch - widths[i] / 2, T - eps]) cube([len, widths[i], ridge_h + eps]);
            for (s = srows) for (i = [0:3]) translate([hx[i] + ridge_gap, s[0] - s[1] / 2, T - eps]) cube([pitch - 2 * ridge_gap, s[1], ridge_h + eps]);
        }
        for (s = srows) for (i = [0:4]) translate([hx[i], s[0], -eps]) cylinder(d = ds[i], h = T + 2 * eps, $fn = fn_hole);
        for (i = [0:2]) translate([x0 + len + wire_gap, y0 + (2 * i + .5) * led_pitch, -eps]) cylinder(d = dw[i], h = T + 2 * eps, $fn = fn_hole);
        for (i = [0:2]) translate([1, y0 + (2 * i + .5) * led_pitch - 1.75, T - .4]) linear_extrude(1) text(str(widths[i]), size = 3.5);
        for (s = srows) translate([1, s[0] - 1.5, T - .4]) linear_extrude(1) text(str(s[1]), size = 3);
        for (i = [0:4]) translate([hx[i], hy + led_pitch + 3, T - .4]) linear_extrude(1) text(str(ds[i]), size = 3, halign = "center");
        for (i = [0:2]) translate([x0 + len + wire_gap, y0 + (2 * i + .5) * led_pitch + 3, T - .4]) linear_extrude(1) text(str(dw[i]), size = 3, halign = "center");
    }
}

if (piece == "coupon") coupon();
else if (piece == "pillars") pillars();
else plate();
