// 가상 상자 기반 간섭 확인: 결과가 비어 있으면 통과. 전선·허용오차는 별도 확인.
use <proto_lid.scad>
use <body_proto_print.scad>
probe="body";
module test_lid() { translate([0,0,0.4]) lid(); }
module pcb() {
  translate([2.26,3.53,7.6]) linear_extrude(1.6)
    polygon([[5,0],[30.48-5,0],[30.48,5],[30.48,22.86],[0,22.86],[0,5]]);
}
module s1() { translate([11.1,26.79,5.9]) cube([12.8,5.8,6.5]); }
module r3() { translate([14.35,23.87,5.1]) cube([6.3,2.5,2.5]); }
intersection() {
 test_lid();
 if(probe=="body") body_assembly();
 else if(probe=="pcb") pcb();
 else if(probe=="s1") s1();
 else if(probe=="r3") r3();
 else assert(false);
}
