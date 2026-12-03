// 도크 6칸(3 × 2). 값은 docs/01-하드웨어/03-도크.md, 큐브는 CB-36.4(work/cube/cb364.scad).
// 서포트 없이 뽑으려고 몸체를 윗판과 아래 받침으로 나눈다.
// 단위 mm. 원점 = 도크 앞-왼쪽 아래, X 오른쪽, Y 뒤(앞 = 접점 쪽), Z 위. 부품은 출력 방향 그대로 낸다.
// 실행(샌드박스): arch -x86_64 /Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD
//   --backend=Manifold -D 'part="top"' -o dock_top.stl dock.scad

part = "top";   // top | base | cover | coupon

// 큐브 실측이 나오면 이 두 값만 바꾼다(03-도크 6절 D-T0)
L_m = 36.4;          // 큐브 한 변
L_h = 36.4 + 0.4;    // 큐브 높이 + 미끄럼 패드

W = 160;  D = 112;   // 바닥 외형
CX = [31, 79, 127];
CY = [31, 79];
CLR = 0.3;
P = L_m + 2 * CLR;   // 포켓 한 변 37.0
T_F = 3.0;           // 바닥판(포고 핀 높이 기준, 03-도크 3.2절)
WALL_H = 10;         // 포켓 깊이
RIM = 1.0;           // 포켓 윗가장자리 45° 모따기
POCKET_R = 1.0;      // 포켓 모서리(큐브 모서리 R≈1.25보다 작게)
BASE_H = 12;         // 아래 받침 전체 = 바닥 2 + 아래 공간 10(C-D Ø8.5 눕힘, 03-도크 1절)
COVER_T = 3;
eps = 0.01;

// 포고(03-도크 3.2절): 칸 중심 기준 x ± 7.62. y는 큐브 접점(뚜껑 앞면에서 5.7)에 맞춘다.
POGO_DX = 7.62;
POGO_Y = -P / 2 + CLR + 5.7;     // = -12.5
POGO_HOLE = 2.3;                 // 플랜지 Ø1.83 통과(문서: Ø2.25 이상)
// 포고 띠 PCB(output/dock-pcb/pogo/dock_pogo_spec.json): 22.86 × 13.2, 핀 (3.81, 3.81)·(19.05, 3.81),
// 나사 구멍 (3.81, 11.43)·(19.05, 11.43). 나사가 핀보다 앞(포켓 바깥, 벽 아래)에 오게 띠를 놓는다.
STRIP_SCREW_DY = -7.62;
STRIP_PILOT = 1.6;               // M2x5 탭핑, 띠 1.6을 지나 3.4 물림
STRIP_PILOT_H = 4.5;

// 방향 키: 큐브 뒤-왼쪽 모서리 모따기(다리 3.0, 높이 7.2)에 맞춘 삼각 기둥
KEY_LEG = 2.5;
KEY_H = 6;

// 덮개 받침 기둥(03-도크 4절): 칸 사이 교점 2 + 네 모서리
PILLAR_D = 8;
PILLARS_MID = [[55, 55], [103, 55]];
PILLARS_CORNER = [[6.25, 6.25], [W - 6.25, 6.25], [6.25, D - 6.25], [W - 6.25, D - 6.25]];
PILLAR_TOP = T_F + L_h + 1.5;    // 덮개 아랫면 = 포켓 바닥 + L_h + 1.5(스펀지 3T를 1.5 누름)
PIN_D = 3.0;  PIN_H = 2.5;       // 모서리 기둥 위치 핀
M3_PILOT = 2.5;                  // 가운데 기둥 M3×8(덮개 3 + 5 물림)
COVER_HOLE = 3.4;
COVER_WIN = 26;                  // 칸마다 창(큐브 윗면 8×8 창 24, 스펀지 띠는 그 바깥)

// 아래 받침
BASE_FLOOR = 2;
BASE_WALL = 2.4;
JOIN = PILLARS_CORNER;           // 윗판과 M3×16으로 잇는 자리(받침 9 + 윗판 7, 모서리 기둥 아래)
JOIN_BOSS = 7;
CBORE_D = 6.5;  CBORE_H = 3;     // 아래에서 넣는 M3 머리 자리
DC_SLOT_X = 140;  DC_SLOT_W = 6.5;   // DC 선 홈(뒤 벽, 선 외경 6 이하 가정)

module rbox(x, y, h, r) {
    translate([r, r, 0]) linear_extrude(h) offset(r) square([x - 2 * r, y - 2 * r]);
}

module pocket_cut(cx, cy) {
    translate([cx - P / 2, cy - P / 2, T_F]) rbox(P, P, WALL_H + 1, POCKET_R);
    // 윗가장자리 모따기
    translate([cx, cy, T_F + WALL_H - RIM])
        linear_extrude(RIM + eps, scale = (P + 2 * RIM + 2 * eps) / P)
            square(P, center = true);
}

module key(cx, cy) {
    // 포켓 뒤-왼쪽 모서리 (cx - P/2, cy + P/2). 모서리 반지름 안쪽까지 파고들게 바깥으로 0.5 늘린다.
    translate([cx - P / 2, cy + P / 2, T_F - eps])
        linear_extrude(KEY_H + eps)
            polygon([[-0.5, 0.5], [KEY_LEG, 0.5], [KEY_LEG, 0], [0, -KEY_LEG], [-0.5, -KEY_LEG]]);
}

module arrow(cx, cy) {
    // 앞 벽 윗면 "▼" 음각(접점 쪽 표시). 한글 글꼴이 없어 글자 대신 삼각형만 판다.
    translate([cx, cy - P / 2 - 3.5, T_F + WALL_H - 0.6])
        linear_extrude(1) polygon([[-2.5, -1.5], [2.5, -1.5], [0, 1.5]]);
}

module cell_holes(cx, cy) {
    for (s = [-1, 1]) {
        translate([cx + s * POGO_DX, cy + POGO_Y, -1]) cylinder(d = POGO_HOLE, h = T_F + 2, $fn = 24);
        translate([cx + s * POGO_DX, cy + POGO_Y + STRIP_SCREW_DY, -eps])
            cylinder(d = STRIP_PILOT, h = STRIP_PILOT_H, $fn = 24);
    }
}

module top() {
    difference() {
        union() {
            rbox(W, D, T_F + WALL_H, 3);
            for (p = concat(PILLARS_MID, PILLARS_CORNER))
                translate([p[0], p[1], T_F + WALL_H - eps])
                    cylinder(d = PILLAR_D, h = PILLAR_TOP - T_F - WALL_H + eps, $fn = 48);
            for (p = PILLARS_CORNER)
                translate([p[0], p[1], PILLAR_TOP - eps]) cylinder(d = PIN_D, h = PIN_H, $fn = 32);
        }
        for (cx = CX, cy = CY) { pocket_cut(cx, cy); cell_holes(cx, cy); arrow(cx, cy); }
        for (p = PILLARS_MID) translate([p[0], p[1], PILLAR_TOP - 8]) cylinder(d = M3_PILOT, h = 9, $fn = 24);
        for (p = JOIN) translate([p[0], p[1], -eps]) cylinder(d = M3_PILOT, h = 9, $fn = 24);
    }
    for (cx = CX, cy = CY) key(cx, cy);
}

module base() {
    difference() {
        union() {
            difference() {
                rbox(W, D, BASE_H, 3);
                translate([BASE_WALL, BASE_WALL, BASE_FLOOR]) rbox(W - 2 * BASE_WALL, D - 2 * BASE_WALL, BASE_H, 1);
            }
            for (p = JOIN) translate([p[0], p[1], 0]) cylinder(d = JOIN_BOSS, h = BASE_H, $fn = 48);
            // 케이블타이 기둥 2개(홈 안쪽 12)
            for (s = [-1, 1]) translate([DC_SLOT_X + s * 6 - 1.5, D - BASE_WALL - 14, 0]) cube([3, 3, BASE_H - 2]);
        }
        for (p = JOIN) {
            translate([p[0], p[1], -1]) cylinder(d = 3.4, h = BASE_H + 2, $fn = 24);
            translate([p[0], p[1], -eps]) cylinder(d = CBORE_D, h = CBORE_H, $fn = 32);
        }
        translate([DC_SLOT_X - DC_SLOT_W / 2, D - BASE_WALL - 1, 3]) cube([DC_SLOT_W, BASE_WALL + 2, BASE_H]);
    }
}

module cover() {
    difference() {
        rbox(W, D, COVER_T, 3);
        for (p = concat(PILLARS_MID, PILLARS_CORNER))
            translate([p[0], p[1], -1]) cylinder(d = COVER_HOLE, h = COVER_T + 2, $fn = 32);
        for (cx = CX, cy = CY)
            translate([cx - COVER_WIN / 2, cy - COVER_WIN / 2, -1]) rbox(COVER_WIN, COVER_WIN, COVER_T + 2, 2);
    }
}

// 포켓 하나 시험 조각(판 1): 큐브 끼움·방향 키·포고 구멍·띠 나사 자리를 먼저 확인한다
module coupon() {
    c = P / 2 + 3;
    intersection() {
        translate([-31 + c, -31 + c, 0]) difference() {
            union() { translate([31 - c, 31 - c, 0]) cube([2 * c, 2 * c, T_F + WALL_H]); }
            pocket_cut(31, 31); cell_holes(31, 31);
        }
        cube([2 * c, 2 * c, 50]);
    }
    translate([-31 + c, -31 + c, 0]) key(31, 31);
}

if (part == "top") top();
else if (part == "base") base();
else if (part == "cover") cover();
else if (part == "coupon") coupon();
