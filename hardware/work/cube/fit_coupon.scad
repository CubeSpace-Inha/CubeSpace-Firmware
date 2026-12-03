// CB-35 CT-0 치수 시험편. 단위 mm; 완성 뚜껑/플런저가 아님.
// 바닥(평평한 면)을 베드에. STL 좌→우: Ø2.3 / 2.4 / 2.5 구멍,
// 작은 구멍과 돌기 각각 Ø0.7 / 0.8 / 0.9. 결과는 실측해 기록한다.
// 플런저 구멍은 뚜껑 1.5 두께와 홈 아래 1.0을 재현한다.
$fn = 64;
floor_t = 1.5;
pocket_floor = 1.0;
plunger_holes = [2.3, 2.4, 2.5];
pin_sizes = [0.7, 0.8, 0.9];

difference() {
    union() {
        cube([45, 22, floor_t]);
        for (i = [0:2])
            translate([8 + 14*i, 18, floor_t])
                cylinder(h=1.5, d=pin_sizes[i]);
    }
    for (i = [0:2]) {
        x = 8 + 14*i;
        translate([x, 6, -0.01]) cylinder(h=floor_t+0.02, d=plunger_holes[i]);
        // 3.2 mm 플랜지용 원뿔 시험 자리. 실물 플런저로 작동 확인.
        translate([x, 6, pocket_floor])
            cylinder(h=floor_t-pocket_floor+0.01, d1=plunger_holes[i], d2=3.2);
        translate([x, 13, -0.01]) cylinder(h=floor_t+0.02, d=pin_sizes[i]);
    }
}
