// 35 mm 가조립 시편. 구판 몸통 STL을 기초로 SW2 중심을 16.9 mm로 맞춘다.
// 문서 기준 18.175 mm. 실물 검증 전 시제품이다.
// 맨 위를 프린터 베드에 놓도록 출력한다.
L=35; wall=1.5; c=L/2; old_button_z=15.35; button_z=18.175;
slit=0.6; button_d=14; hinge=5; nub_h=0.85; eps=0.02;
hinge_t=0.8; hinge_l=4;   // 경첩을 안쪽에서 깎아 남기는 두께·길이. 살짝 눌러도 휘게 한다.
nub_tip=0.8; nub_base=3;  // 원뿔 돌기. 끝 Ø0.8이 SW2 Ø2 액추에이터 가운데를 민다.
module original_assembly() {
  // 기존 몸통 STL은 상면을 베드에 두도록 180도 뒤집혀 있다.
  translate([0,L,L]) rotate([180,0,0])
    import("../../output/cube-design/stl/몸통.stl",convexity=8);
}
module button_ring() {
  difference() {
    translate([L-wall-eps,c,button_z]) rotate([0,90,0]) cylinder(h=wall+2*eps,d=button_d,$fn=96);
    translate([L-wall-2*eps,c,button_z]) rotate([0,90,0]) cylinder(h=wall+4*eps,d=button_d-2*slit,$fn=96);
    // 뒤쪽(+Y) 힌지, Z 방향 폭 5 mm.
    translate([L-wall-3*eps,c,button_z-hinge/2]) cube([wall+6*eps,button_d/2+1,hinge]);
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
      translate([L-wall-eps,c+button_d/2-2.1,button_z-hinge/2]) cube([wall-hinge_t+eps,hinge_l,hinge]);
    }
    translate([L-wall-nub_h,c,button_z]) rotate([0,90,0]) cylinder(h=nub_h+eps,d1=nub_tip,d2=nub_base,$fn=64);
  }
}
translate([0,L,L]) rotate([180,0,0]) body_assembly();
