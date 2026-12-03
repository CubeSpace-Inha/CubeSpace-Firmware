// ME-1a 가정값용 배터리 트레이 별도 끼움 시편. 완제품 조립용 아님.
// 좌표 x/y는 35 mm 큐브 조립 좌표. z=0은 트레이 바닥 아랫면.
// 0.4 mm 노즐·ASA; 바닥을 베드에 두고 가조립한다.
L=35; wall=1.5; gap=0.2; rail=3.4; chamfer=6;
floor_t=0.5; tray_bottom=14.55; a1_bottom=24.6;
battery_top=21.2; support_z=22.2;
button_z=18.175; // 문서 목표. body_proto_print.scad와 일치.
lo=wall+gap; hi=L-wall-gap; eps=0.02;
c=L/2; zb=button_z-tray_bottom;
// SW2 TL1015AF160QG 도면 P420000: 몸체 3.90×2.90, 단자 포함 4.50, 높이 2.00, 액추에이터 Ø2.00.
sw_x=30.5; sw_y=3.9; sw_z=2.9; sw_clear=0.1;
seat_z=zb-sw_z/2-0.02;  // 받침 바닥. SW2가 얹히면 가운데가 버튼 돌기와 같은 높이다.
end_y=1.6;       // 몸체 끝에서 단자·납땜·선이 들어가는 길이
term_z=2;        // 단자·선 자리 높이
relief_d=13.8;   // 버튼 판(Ø12.8)이 눌려도 트레이 면에 닿지 않게 파는 자리
relief=1;
slot_x=30.9;     // 선 홈 바닥. 눌린 버튼 판이 선을 누르지 않게 relief 면보다 깊다.
block_x=27.7;    // 뒤 받침 시작(셀 옆 리브와 같은 면)
module outline() {
  polygon([[lo+chamfer,lo],[hi-chamfer,lo],[hi,lo+chamfer],
           [hi,hi-chamfer],[hi-chamfer,hi],[lo+chamfer,hi],
           [lo,hi-chamfer],[lo,lo+chamfer]]);
}
// 버튼 바로 뒤의 작은 받침: 양옆 기둥과 앞 턱이 SW2를 잡고, 단자 선은 기둥 뒤로 지난다.
module seat() {
  h=zb+1.75-seat_z;
  for (s=[-1,1]) {
    translate([31.4,s>0?c+2.05:c-2.75,seat_z]) cube([1.1,0.7,h]);
    translate([32.05,s>0?c+1.3:c-2.05,seat_z]) cube([0.45,0.75,h]);
  }
}
module tray() {
  difference() {
    union() {
    intersection() {
      linear_extrude(a1_bottom-tray_bottom) outline();
      union() {
        cube([L,L,floor_t]);
        translate([lo,lo,0]) cube([rail,hi-lo,a1_bottom-tray_bottom]);
        translate([hi-rail,lo,0]) cube([rail,hi-lo,a1_bottom-tray_bottom]);
        // 20 mm 셀의 양옆. 셀 좌우 0.2 mm 틈, 끝 방향은 별도 완충·고정 필요.
        for (y=[6,24]) {
          translate([lo+rail,y,floor_t]) cube([7.3-(lo+rail),1.2,5]);
          translate([27.7,y,floor_t]) cube([(hi-rail)-27.7,1.2,5]);
        }
        // A1 바닥이 배터리 상단과 1 mm 이상 떨어지는 위치에 두 얇은 받침.
        translate([lo+rail,lo,support_z-tray_bottom]) cube([1.0,hi-lo,a1_bottom-support_z]);
        translate([hi-rail-1,lo,support_z-tray_bottom]) cube([1.0,hi-lo,a1_bottom-support_z]);
        // SW2 뒤 받침. 누르는 힘을 바닥판까지 전한다.
        translate([block_x,c-sw_y/2-end_y-1,floor_t]) cube([hi-rail-block_x,sw_y+2*end_y+2,a1_bottom-tray_bottom-floor_t]);
      }
    }
    // 좌우 틈 0.2를 없애는 세로 리브. 트레이가 X로 흔들리면 돌기와 SW2 사이가 변한다.
    for (y=[c-9,c+9.4]) for (s=[[hi,1],[lo,-1]])
      translate([s[0],y,0]) linear_extrude(a1_bottom-tray_bottom)
        polygon([[0,-0.4],[0.18*s[1],0],[0,0.4]]);
    }
    // 버튼 판이 눌릴 자리. 돌기가 트레이를 밀어 넣을 때 지나는 길도 된다.
    translate([hi-relief,c,zb]) rotate([0,90,0]) cylinder(h=relief+eps,d=relief_d,$fn=96);
    // SW2를 위에서 밀어 넣는 길. 윗면까지 열려 있고 A1이 위를 막는다.
    translate([sw_x,c-sw_y/2-sw_clear,seat_z]) cube([hi-sw_x+eps,sw_y+2*sw_clear,a1_bottom-tray_bottom-seat_z+eps]);
    translate([sw_x,c-sw_y/2-sw_clear-end_y,zb-term_z/2]) cube([hi-sw_x+eps,sw_y+2*sw_clear+2*end_y,a1_bottom-tray_bottom-zb+term_z/2+eps]);
    // 단자 1 선: 앞쪽(-Y)으로 곧게.
    translate([slot_x,lo-eps,zb-0.6]) cube([hi-slot_x+eps,c-sw_y/2-end_y-lo,1.2]);
    // 단자 2 선: 끝에서 내려와 주머니 아래로 앞쪽까지.
    translate([sw_x,c+sw_y/2+sw_clear+end_y-0.8,zb-2.95]) cube([hi-sw_x+eps,0.8,2.95-term_z/2+eps]);
    translate([slot_x,lo-eps,zb-2.95]) cube([hi-slot_x+eps,c+sw_y/2+sw_clear+end_y-lo,0.8]);
  }
  seat();
}
assert(battery_top + 1 <= support_z);
assert(tray_bottom > 9.2 && floor_t > 0);
tray();
