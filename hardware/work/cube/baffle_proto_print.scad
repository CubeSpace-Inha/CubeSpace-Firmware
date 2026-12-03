// CB-35 8x8 격자 시제품. 단위 mm. 상면을 베드에 놓은 방향.
// LED pitch 3.0 mm, A1 25 x 25 mm, 두께 미실측 가정.
// Z=0이 창을 향하는 윗면. 아래 치마가 위로 출력된다.
pitch=3.0; cell=pitch-0.6; grid_h=2.5; skirt_h=3.0;
outer=27; inner=25.4; eps=0.02;
module section(){
  difference(){
    union(){
      cube([outer,outer,grid_h]);
      translate([0,0,grid_h-eps]) difference(){
        cube([outer,outer,skirt_h+eps]);
        translate([(outer-inner)/2,(outer-inner)/2,-eps]) cube([inner,inner,skirt_h+3*eps]);
      }
    }
    for(i=[0:7],j=[0:7]) translate([outer/2+(i-3.5)*pitch-cell/2,outer/2+(j-3.5)*pitch-cell/2,-eps]) cube([cell,cell,grid_h+2*eps]);
    // 조립 좌표 +Y(USB-C 방향): 원본 x12.9~22.8, 위치에 맞춘 창.
    translate([8.2,outer-1.0,grid_h-eps]) cube([9.9,1.1,skirt_h+2*eps]);
  }
}
module baffle(){
  intersection(){
    section();
    // 몸통 네 모서리 나사 보스를 지나갈 수 있도록 모서리 2 mm를 깎는다.
    linear_extrude(grid_h+skirt_h+eps)
      polygon([[2,0],[outer-2,0],[outer,2],[outer,outer-2],
               [outer-2,outer],[2,outer],[0,outer-2],[0,2]]);
  }
}
baffle();
