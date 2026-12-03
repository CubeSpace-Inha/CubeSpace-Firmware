// 조립 좌표에서 간단한 공칭 간섭 검사. 빈 결과가 통과다.
use <body_proto_print.scad>
use <tray_proto_print.scad>
use <baffle_proto_print.scad>
probe="body_tray";
shift=0;
press=0;  // 버튼 가운데를 누른 깊이
module bt(){ translate([0,0,14.55]) tray(); }
module ba(){ translate([31,4,33.5]) rotate([0,180,0]) baffle(); }
module battery(){ translate([7.5,1.8,15.2]) cube([20,30,6]); }
module charger(){ translate([4.5,8.89,9.2]) cube([26,17,5.35]); }
module board(){ translate([5,5,24.6]) cube([25,25,6.4]); }
// SW2 도면 P420000: 몸체 3.90×2.90×1.50, 액추에이터 Ø2.00 끝 2.00, 단자 포함 4.50.
module sw(){
  translate([30.51,15.56,16.735]) cube([1.48,3.88,2.88]);
  translate([30.51,17.5,18.175]) rotate([0,90,0]) cylinder(h=1.99,d=2,$fn=48);
  translate([30.51,15.26,17.675]) cube([0.5,4.48,1]);
}
// 경첩(y 24.5)을 축으로 도는 버튼 판과 돌기.
module disc(){
  translate([33.5,17.5,18.175]) rotate([0,90,0]) cylinder(h=1.5,d=12.8,$fn=96);
  translate([32.65,17.5,18.175]) rotate([0,90,0]) cylinder(h=0.85,d1=0.8,d2=3,$fn=64);
}
module pressed(){ translate([33.5,24.5,0]) rotate([0,0,-atan(press/7)]) translate([-33.5,-24.5,0]) disc(); }
intersection(){
  if(probe=="body_tray" || probe=="body_baffle" || probe=="body_sw" || probe=="insertion" || probe=="baffle_insertion") body_assembly();
  else if(probe=="press_tray" || probe=="press_sw") pressed();
  else if(probe=="baffle_board") ba();
  else bt();
  if(probe=="body_tray" || probe=="press_tray") bt();
  else if(probe=="body_sw" || probe=="press_sw") sw();
  else if(probe=="insertion") translate([0,0,-shift]) union(){bt();sw();}
  else if(probe=="baffle_insertion") translate([0,0,-shift]) ba();
  else if(probe=="body_baffle") ba();
  else if(probe=="baffle_board") board();
  else if(probe=="tray_battery") battery();
  else if(probe=="tray_charger") charger();
  else if(probe=="tray_board") board();
  else if(probe=="tray_sw") sw();
  else if(probe=="sw_slide") translate([0,0,shift]) sw();
  else assert(false,"unknown probe");
}
