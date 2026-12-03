// ME-1a 가정값용 배터리 트레이 별도 끼움 시편. 완제품 조립용 아님.
// 좌표 x/y는 35 mm 큐브 조립 좌표. z=0은 트레이 바닥 아랫면.
// 0.4 mm 노즐·ASA; 바닥을 베드에 두고 가조립한다.
L=35; wall=1.5; gap=0.2; rail=3.4; chamfer=6;
floor_t=0.5; tray_bottom=14.55; a1_bottom=24.6;
battery_top=21.2; support_z=22.2;
button_z=16.9; // p.btn_z 기반 가정. 문서의 18.175와 다름: 본체와 결합 금지.
lo=wall+gap; hi=L-wall-gap; eps=0.02;
module outline() {
  polygon([[lo+chamfer,lo],[hi-chamfer,lo],[hi,lo+chamfer],
           [hi,hi-chamfer],[hi-chamfer,hi],[lo+chamfer,hi],
           [lo,hi-chamfer],[lo,lo+chamfer]]);
}
module tray() {
  difference() {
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
      }
    }
    // SW2(4×3×2)는 외벽 방향으로 열리는 주머니. 전선 홈 포함.
    translate([hi-rail+0.6,L/2-2.2,button_z-tray_bottom-1.7])
      cube([rail,4.4,3.4]);
    translate([hi-1,lo-eps,button_z-tray_bottom-0.8])
      cube([1+eps,L/2-lo+eps,1.6]);
    // 몸통 안쪽 버튼 돌기가 트레이를 아래에서 밀어 넣을 때 지나는 세로 홈.
    translate([hi-0.9,L/2-1.2,button_z-tray_bottom-0.8])
      cube([0.9+eps,2.4,a1_bottom-button_z+1]);
  }
}
assert(battery_top + 1 <= support_z);
assert(tray_bottom > 9.2 && floor_t > 0);
tray();
