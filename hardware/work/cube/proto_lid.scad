// CB-35 가조립용 바닥 뚜껑·플런저. 치수 mm, 기존 출력 좌표(바닥이 z=0).
// 원본 구판 뚜껑을 보존하고 S1 레일/플런저 자리만 목표 치수로 시험한다.
// 접점·A2 기둥·외곽·나사 보스 구판 호환. 실제 S1/PCB/프린트 공차 검증 전.
piece="lid"; // lid | plungers
$fn=64;
eps=0.02;
px=25.05; py=29.69;
sx0=11.10; sx1=23.90; sy0=26.79; sy1=32.59;
// 뚜껑 바깥면 z=0은 완성품 외부 접촉 기준보다 0.4 위(미끄럼 패드 두께).
// S1_FACE=4.0: 뚜껑 상면 1.5 + 4.0 = z 5.5.
s1_base=5.5;
module imported_lid() { import("../../output/cube-design/stl/바닥뚜껑.stl",convexity=10); }
module supports() {
  // S1 레버 양옆의 하중 레일. 중간 4.4 mm는 레버가 움직일 공간.
  for (y=[sy0,sy1-0.7]) translate([sx0,y,1.49]) cube([sx1-sx0,0.7,s1_base-1.49]);
  // 앞 벽: A2 아랫면 R3의 몸체와 0.3 mm 여유를 둔 홈.
  difference() {
    translate([sx0-1,sy0-1.2,1.49]) cube([sx1-sx0+2,1,5.4]);
    translate([14.05,sy0-1.21,4.4]) cube([6.9,1.02,3]);
  }
  // 뒤·왼쪽 위치 가이드; S1은 절연 테이프로 별도 고정한다.
  translate([sx0-1,sy1+0.2,1.49]) cube([sx1-sx0+2,0.5,7]);
  translate([sx0-1.2,sy0-0.2,1.49]) cube([1,sy1-sy0+0.4,7]);
  translate([sx1+0.2,sy0-0.2,1.49]) cube([1,0.8,7]);
  translate([sx1+0.2,sy1-0.6,1.49]) cube([1,1.3,7]);
}
module lid() {
  difference() {
    union() {
      difference() {
        imported_lid();
        // Remove old S1 fixture above outer 1.5mm plate only.
        translate([9.7,25.5,1.5]) cube([16,8.2,20]);
      }
      // 구판의 0.4 mm 얇은 홈을 메워 1.0 mm 남는 바닥으로 변경.
      translate([px-3.5,py-2.1,0.39]) cube([5.4,4.2,0.62]);
      supports();
    }
    // Ø2.4 through bore, 3.2 mm flange conical seat.
    translate([px,py,-eps]) cylinder(d=2.4,h=1.04);
    translate([px,py,1.0]) cylinder(d1=2.4,d2=3.2,h=0.52);
  }
}
module plunger(stem) {
  // Extends 1.2 below the pad contact plane = 1.6 below lid outside.
  // Seat bottom: 1.6 + 1.0 = 2.6 above the printed tip.
  union() {
    cylinder(d=2.0,h=2.62);
    translate([0,0,2.6]) cylinder(d1=2.3,d2=3.2,h=0.5);
    translate([0,0,3.09]) cylinder(d=2.0,h=stem+0.01);
  }
}
if(piece=="lid") lid();
// 1.9/2.0/2.1 mm are trial stem lengths, chosen to test S1 OP variation.
else if(piece=="plungers") for(i=[0:2]) translate([i*7,0,0]) plunger(1.9+i*0.1);
else assert(false,"unknown piece");
