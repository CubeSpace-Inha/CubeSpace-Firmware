#include <assert.h>
#include "pad_motion.h"

static void staleDeparture() {
  PadMotion pad;
  IrPoint p{16,16};
  pad.placed(1, 1, 0);
  for (int t=0; t<=500; t+=50) pad.frame(&p, 1, t);
  for (int t=550; t<=850; t+=50) {
    p.x += t == 800 ? 2 : 1;
    if (t == 850) pad.accel(1, 1, 98, 825);
    pad.frame(&p, 1, t);
  }
  CpMotion m;
  assert(!pad.take(1, 1, m));
}

// 식별을 요청한 A가 남아 있는 동안 B만 사라졌다 돌아온다.
static void wrongBlink() {
  PadMotion pad;
  IrPoint p[] = {{16,16},{96,16}};
  pad.placed(1, 1, 5);
  for (int t=50; t<=300; t+=50) pad.frame(p, t < 150 ? 1 : 2, t);
  pad.identify(1,1,310,100);
  pad.frame(p,1,350);
  for (int t=400;t<=600;t+=50) pad.frame(p,2,t);
  pad.accel(1,1,66,620);
  p[1].x += 10;
  pad.frame(p,2,650);
  CpMotion m;
  assert(!pad.take(1,1,m));
}

static void repeatedPlaced() {
  PadMotion pad;
  IrPoint p{16,16};
  pad.placed(1, 9, 0);
  for (int t = 0; t <= 300; t += 50) pad.frame(&p, 1, t);
  // 이미 놓인 큐브도 CMD_ASSIGN을 다시 받으면 EV_PLACED를 다시 보낸다.
  pad.placed(1, 9, 310);
  pad.accel(1,9,20,330);
  p.x += 10;
  pad.frame(&p,1,350);
  CpMotion m;
  assert(pad.take(1,9,m));
}

static void identifyExistingPoint() {
  PadMotion pad;
  IrPoint p{32,32};
  for (int t=0; t<=400; t+=50) pad.frame(&p,1,t);
  pad.placed(2,1,410);  // 패드가 큐브보다 먼저 켜져 이미 보이던 점
  for (int t=450; t<=800; t+=50) pad.frame(&p,1,t);
  assert(pad.probe(800, true) == 0);
  pad.ack(2,1);
  assert(pad.probe(800, true) == 2);
  assert(pad.probe(810) == 0);
  pad.identify(2,1,810,150);
  for (int t=850; t<=950; t+=50) pad.frame(&p,0,t);
  for (int t=1000; t<=1200; t+=50) pad.frame(&p,1,t);
  pad.accel(2,1,250,1220);
  p.y += 10;
  pad.frame(&p,1,1250);
  CpMotion m;
  assert(!pad.take(2,2,m));
  assert(pad.take(2,1,m) && m.dy == 10);
}

// 식별해도 점이 짝지어지지 않는 큐브(예: 빛점이 하나 더 보임)는 두드릴 때마다 적외선을 끄지 않고, 간격을 두고 다시 시도한다.
static void probeBackoff() {
  PadMotion pad;
  IrPoint p[] = {{32,32},{150,100}};
  for (int t=0; t<=400; t+=50) pad.frame(p,2,t);
  pad.placed(2,1,410);
  pad.ack(2,1);
  for (int t=450; t<=800; t+=50) pad.frame(p,2,t);
  assert(pad.probe(800, true) == 2);  // 첫 식별
  pad.identify(2,1,810,150);
  for (int t=850; t<=1100; t+=50) pad.frame(p,2,t);  // 두 점 모두 그대로: 짝짓지 못했다
  pad.accel(2,1,1,1200);
  assert(pad.probe(2400, true) == 0);  // 두드렸어도 1.5 s가 지나도 바로 다시 끄지 않는다
  pad.accel(2,1,2,5000);
  assert(pad.probe(5000, true) == 0);
  pad.accel(2,1,3,9000);
  assert(pad.probe(9000, true) == 0);
  pad.accel(2,1,4,21000);
  assert(pad.probe(21000, true) == 2);  // 한참 뒤에는 다시 시도한다
  // 새로 놓으면 바로 식별할 수 있다
  pad.placed(2,2,23000);
  pad.ack(2,2);
  pad.frame(p,2,23100);
  assert(pad.probe(23300, true) == 2);
}

static void overlappingPlacements() {
  // 첫 칸의 알림이 먼저 도착하지만 먼저 보인 점은 다른 큐브다.
  PadMotion pad;
  IrPoint p[] = {{16,16},{96,16}};
  pad.frame(p,0,0);
  pad.placed(1,1,20);
  pad.frame(p,1,50);
  pad.placed(2,1,65);
  for (int t=100; t<=400; t+=50) pad.frame(p,2,t);
  pad.accel(1,1,17,420);
  p[0].x += 12;
  pad.frame(p,2,450);
  CpMotion m;
  assert(!pad.take(1,1,m));
}

static void crossing() {
  PadMotion pad;
  IrPoint p[] = {{32,32},{96,32}};
  pad.placed(1,1,0);
  for (int t=0; t<=300; t+=50) pad.frame(p,1,t);
  pad.placed(2,1,310);
  for (int t=350; t<=600; t+=50) pad.frame(p,2,t);
  p[0].x = 48; p[1].x = 80;
  pad.frame(p,2,650);
  p[0].x = 64;
  pad.frame(p,1,700);  // 두 봉우리가 합쳐졌다 갈라진다
  p[0].x = 48;
  for (int t=750; t<=1000; t+=50) pad.frame(p,2,t);
  pad.accel(1,1,4,1020);
  pad.accel(2,1,6,1020);
  p[0].y += 12; p[1].y -= 12;
  pad.frame(p,2,1050);
  CpMotion m;
  assert(!pad.take(1,1,m) && !pad.take(2,1,m));
}

int main() {
  crossing();
  overlappingPlacements();
  identifyExistingPoint();
  probeBackoff();
  repeatedPlaced();
  staleDeparture();
  wrongBlink();
  PadMotion p;
  IrPoint points[] = {{16,16},{96,16}};
  p.frame(points, 0, 0);
  p.placed(3, 1, 20);
  for (int t = 50; t <= 250; t += 50) p.frame(points, 1, t);
  p.accel(3, 1, 55, 268);
  points[0].x += 12;
  p.frame(points, 1, 300);
  CpMotion m;
  assert(p.take(3, 1, m) && m.seq == 55 && m.dx == 12 && m.dy == 0 && m.afterMs == 32);
  assert(!p.take(3, 1, m));
  p.placed(4, 1, 320);
  for (int t = 350; t <= 550; t += 50) p.frame(points, 2, t);
  p.accel(4, 1, 63, 566);
  points[1].y += 14;
  p.frame(points, 2, 600);
  assert(p.take(4, 1, m) && m.dy == 14);
  assert(!p.take(3, 1, m));
  p.frame(points, 0, 650);
  p.frame(points, 2, 700);
  for (int t = 750; t <= 900; t += 50) p.frame(points, 2, t);
  p.accel(4, 1, 77, 911);
  points[1].y += 13;
  p.frame(points, 2, 950);
  assert(!p.take(4, 1, m));
}
