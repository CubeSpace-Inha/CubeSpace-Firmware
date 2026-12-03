// 빈 결과가 통과. 가상 단순 상자만 검사하며 배선·커넥터·공차는 검사하지 않는다.
use <body_fit_prototype.scad>
use <tray_fit_prototype.scad>
probe="body_tray";
shift=0;
module tray_at_assembly() { translate([0,0,14.55]) tray(); }
module battery() { translate([7.5,1.8,15.2]) cube([20,30,6]); }
module charger() { translate([4.5,8.89,9.2]) cube([26,17,5.35]); }
module switch_box() { translate([30.51,15.51,15.41]) cube([1.98,3.98,2.98]); }
module board() { translate([5,5,24.6]) cube([25,25,6.4]); }
intersection() {
  if (probe=="body_tray" || probe=="body_switch" || probe=="insertion") body_assembly();
  else tray_at_assembly();
  if (probe=="body_tray") tray_at_assembly();
  else if (probe=="insertion") translate([0,0,-shift]) union() { tray_at_assembly(); switch_box(); }
  else if (probe=="battery") battery();
  else if (probe=="charger") charger();
  else if (probe=="board") board();
  else if (probe=="switch" || probe=="body_switch") switch_box();
  else assert(false,"unknown probe");
}
