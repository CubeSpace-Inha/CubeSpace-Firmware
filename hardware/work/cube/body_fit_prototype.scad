// 35 mm 가조립 시편. 구판 몸통 STL을 기초로 SW2 중심을 16.9 mm로 맞춘다.
// 이 값은 문서 18.175 mm와 다르며 실물 검증 전 확정품이 아니다.
// 맨 위를 프린터 베드에 놓도록 출력한다.
L=35; wall=1.5; c=L/2; old_button_z=15.35; button_z=16.9;
slit=0.6; button_d=14; hinge=5; nub_h=0.85; eps=0.02;
module original_assembly() {
  // 기존 몸통 STL은 상면을 베드에 두도록 180도 뒤집혀 있다.
  translate([0,L,L]) rotate([180,0,0])
    import("../../output/cube-design/stl/몸통.stl",convexity=8);
}
module button_ring() {
  difference() {
    translate([L-wall-eps,c,button_z]) rotate([0,90,0]) cylinder(h=wall+2*eps,d=button_d,$fn=96);
    translate([L-wall-2*eps,c,button_z]) rotate([0,90,0]) cylinder(h=wall+4*eps,d=button_d-2*slit,$fn=96);
    // 아래쪽 힌지 폭 5 mm를 남긴다.
    translate([L-wall-3*eps,c-hinge/2,button_z-button_d/2-1]) cube([wall+6*eps,hinge,button_d/2+1]);
  }
}
module body_assembly() {
  union() {
    difference() {
      union() {
        difference() {
          original_assembly();
          // 구판 누름 돌기를 제거한다.
          translate([L-wall-0.2,c-1.2,old_button_z-1.2]) cube([0.21,2.4,2.4]);
        }
        // 구판 버튼 틈을 같은 두께의 외벽으로 메운다.
        translate([L-wall,c-8,old_button_z-8]) cube([wall,16,16]);
      }
      button_ring();
    }
    translate([L-wall-nub_h,c,button_z]) rotate([0,90,0]) cylinder(h=nub_h+eps,d=2,$fn=64);
  }
}
translate([0,L,L]) rotate([180,0,0]) body_assembly();
