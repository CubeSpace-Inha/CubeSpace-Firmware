"""Create two complete module-level schematics and explicit repeated arrays."""
from pathlib import Path
import sys,json,csv,html,re,zipfile
from collections import Counter
from reportlab.pdfgen import canvas
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from work.circuit_data import C,P,ADC,DATA,LED_EN_GPIO,SOURCES,led_row
from work.circuit_drawing import Sheet,W,H,INK,MUTED,WIRE,POWER,SIGNAL,BORDER,GOLD
OUT=ROOT/'output/pdf/assembly-guide/circuits';OUT.mkdir(parents=True,exist_ok=True)

def cube_sheet():
    s=Sheet(C,'C-01','큐브 전체 회로도','큐브 1개분 / Matrix + 보호형 TP4056 모듈 + A2 제작 회로 / Rev E와 R1 보완 회로 통합')
    s.panel(40,175,690,720,'충전·배터리·도크 접점','보호형 충전 모듈을 구매해 연결하는 경계')
    s.module('U1',280,320,270,370,[('IN+',410),('IN-',490)],[('B+',410),('B-',490),('OUT+',585),('OUT-',650)],'충전 + 배터리 보호')
    s.pin('P1','1',95,410);s.circ(95,410,8,'#fff',INK);s.t(76,378,'P1 +5V',16,True)
    s.two('D2',187,410);s.link(('P1','1'),('D2','A'));s.link(('D2','K'),('U1','IN+'));s.label(242,398,'DOCK5V','middle',12)
    s.pin('P2','1',95,490);s.circ(95,490,8,'#fff',INK);s.t(76,524,'P2 GND',16,True);s.link(('P2','1'),('U1','IN-'));s.wire('GND',(190,490),(190,550));s.dot(190,490,'GND');s.ground(190,550)
    # Connector and battery preserve the protected B-/OUT- distinction.
    for pin,y in [('1',410),('2',490)]:
        s.pin('J-BAT',pin,617,y);s.rect(610,y-8,14,16,'#fff',INK);s.link(('U1','B+' if pin=='1' else 'B-'),('J-BAT',pin))
    s.t(610,295,'J-BAT',16,True);s.t(610,315,'1=+ / 2=-',13)
    s.pin('B1','+',668,410);s.pin('B1','-',668,490)
    s.link(('J-BAT','1'),('B1','+'));s.link(('J-BAT','2'),('B1','-'))
    s.l([(668,410),(668,440)],INK);s.l([(650,440),(686,440)],INK,3);s.l([(658,453),(678,453)],INK,3);s.l([(668,453),(668,490)],INK)
    s.t(650,386,'B1',17,True);s.t(610,528,'3.7V / 300mAh',14)
    s.stub('U1','OUT+',105,0,'end');s.stub('U1','OUT-',95,38)
    s.note(304,553,['SZH-LIP001','모듈 내부 Rprog 교체','10k 시작값 / 약 130mA','IC·셀 허용 전류 확인'],14)
    s.note(66,748,['BAT_MINUS는 배터리 B- 전용. GND와 외부 단락 금지.','IN- / OUT- 공통 여부와 보호 경로를 구매 모듈에서 확인.','도크 충전 중에는 Matrix 전원을 끄는 운용을 전제.'],16)

    s.panel(760,175,910,720,'전원 스위치·버튼·자기 유지','동일 넷 이름은 같은 선 / D6는 GPIO6으로의 역유입을 줄이는 보완')
    s.pmos('Q2',1000,345);s.stub('Q2','2S',0,-10);s.stub('Q2','3D',0,47);s.stub('Q2','1G',-82,0,'end')
    s.r('R9',1230,338,True);s.stub('R9','1',0,-34);s.stub('R9','2',0,54)
    s.two('D3',1410,305);s.stub('D3','A',-35,0,'end');s.two('D5',1410,405);s.stub('D5','A',-35,0,'end')
    s.switch('SW2',1510,485);s.link(('D3','K'),('SW2','1'),[(1510,305)]);s.link(('D5','K'),('SW2','1'),[(1510,405)]);s.dot(1510,405,'BTN');s.label(1510,285,'BTN','middle');s.stub('SW2','2',0,20)
    s.npn('Q3',1440,680);s.stub('Q3','3C',0,-29);s.stub('Q3','2E',0,33)
    s.two('D6',950,680);s.stub('D6','A',-48,0,'end');s.r('R10',1140,680);s.link(('D6','K'),('R10','1'));s.link(('R10','2'),('Q3','1B'));s.label(1050,713,'HOLD_ISO','middle',13)
    s.two('C3',950,560);s.stub('C3','1',-48,0,'end');s.r('R12',1140,560);s.link(('C3','2'),('R12','1'));s.link(('R12','2'),('Q3','1B'),[(1300,560),(1300,680)]);s.label(1050,596,'DOCK_PULSE','middle',13);s.dot(1300,680,'Q3_B')
    s.r('R11',1310,790,True);s.link(('R11','1'),('Q3','1B'),[(1310,680)]);s.dot(1310,680,'Q3_B');s.stub('R11','2',0,23)
    s.two('D4',1570,795,True,True);s.stub('D4','K',0,-28);s.stub('D4','A',0,17)
    s.note(791,788,['GPIO6 HIGH로 Q3가 Q2의 게이트를 LOW로 유지.','전원 끄기: GPIO6 LOW. 펌웨어가 있어야 동작.','C3 기동 펄스 지속시간은 실측 후 확정.'],15)

    s.panel(1700,175,660,720,'A1 개발보드의 모든 외부 연결','이 기판 안의 LED·IMU·LDO·USB 회로는 제조사 회로 참고')
    items=[('5V',390),('G',433),('3V3',476),('GPIO1',519),('GPIO2',562),('GPIO4',605),('GPIO5',648),('GPIO6',691),('GPIO7',734)]
    s.module('A1',1920,285,370,510,items,title='ESP32-S3-Matrix')
    for pin,y in items:s.stub('A1',pin,-55,0,'end')
    s.note(2026,411,['8x8 RGB LED','QMI8658 IMU','3.3V LDO','BLE / ESP32-S3'],18)
    s.note(1725,827,['GPIO7: 내부 풀업. GPIO3 및 나머지 외부 패드: NC.','GPIO14 LED, GPIO11/12 IMU는 기판 내부 사용.'],16)

    s.panel(40,925,690,480,'IR 발광 회로','GPIO1 HIGH → Q1 ON → 바닥의 적외선 LED가 켜짐')
    s.r('R1',235,1060);s.stub('R1','1',-65,0,'end');s.two('D1',400,1060);s.link(('R1','2'),('D1','A'))
    s.npn('Q1',515,1180);s.link(('D1','K'),('Q1','C'),[(535,1060)]);s.stub('Q1','E',0,58)
    s.r('R2',235,1180);s.stub('R2','1',-65,0,'end');s.link(('R2','2'),('Q1','B'))
    s.r('R3',364,1280,True);s.link(('R3','1'),('Q1','B'),[(364,1180)]);s.dot(364,1180,'IR_B');s.stub('R3','2',0,3)
    s.note(66,1370,['Q1은 B/C/E를 실제 제조사 자료로 확인. GPIO 직접 LED 구동 금지.'],15)

    s.panel(760,925,485,480,'놓임 감지','바닥 스위치 닫힘 = GPIO2 LOW')
    s.r('R8',923,1070);s.stub('R8','1',-47,0,'end')
    s.switch('S1',940,1218);s.link(('R8','2'),('S1','NO'),[(1040,1070),(1040,1150),(940,1150)])
    s.two('C1',1150,1218,True);s.link(('C1','1'),('S1','NO'),[(1150,1150),(940,1150)]);s.dot(1040,1150,'CONTACT_N');s.label(1040,1126,'CONTACT_N','middle')
    s.stub('C1','2',0,52);s.stub('S1','COM',0,52)
    s.note(786,1370,['NC는 비움. NO와 COM만 사용.'],15)

    s.panel(1275,925,470,480,'배터리 전압 확인','Q2 뒤 전압의 1/3을 GPIO4에서 읽음 / C4는 A1 5V 앞 버퍼')
    s.r('R4',1370,1090,True);s.stub('R4','1',0,-33)
    s.two('C4',1620,1090,True);s.link(('R4','1'),('C4','1'),[(1370,1015),(1620,1015)]);s.stub('C4','2',0,30)
    s.r('R5',1370,1250,True);s.link(('R4','2'),('R5','1'))
    s.two('C2',1555,1250,True);s.link(('R4','2'),('C2','1'),[(1370,1170),(1555,1170)])
    s.dot(1370,1170,'VBAT_ADC');s.label(1585,1160,'VBAT_ADC','end');s.stub('R5','2',0,30);s.stub('C2','2',0,30)
    s.note(1300,1370,['V_A1 = 4.2V일 때 ADC 약 1.4V (R4 200k/R5 100k, ATTEN2).','C4 100uF: BLE+LED 순간 전류 완충. 2026-09-22 추가.'],15)

    s.panel(1775,925,585,480,'도크 감지 보완 회로','기존 R6/R7 제거 / Q4와 R13·R14·R15 사용')
    s.npn('Q4',2150,1200);s.r('R15',2170,1080,True);s.stub('R15','1',0,-26);s.link(('R15','2'),('Q4','3C'));s.label(2280,1140,'DOCK_N','middle');s.wire('DOCK_N',(2170,1140),(2280,1140));s.dot(2170,1140,'DOCK_N')
    s.r('R13',1945,1200);s.stub('R13','1',-47,0,'end');s.link(('R13','2'),('Q4','1B'));s.r('R14',2030,1290,True);s.link(('R14','1'),('Q4','1B'),[(2030,1200)]);s.dot(2030,1200,'Q4_B');s.stub('R14','2',0,1);s.stub('Q4','2E',0,82)
    s.note(1800,1380,['DOCK_N LOW = 도크 연결 / HIGH = 분리.'],15)
    s.panel(40,1437,2320,216,'적용 조건과 도면 읽는 법')
    s.note(65,1510,['이 도면은 직접 연결하는 전체 외부 회로입니다. A1/U1 내부의 기성 회로를 새로 제작하는 도면은 아닙니다.','빨강=전원 넷 / 파랑=신호 넷 / GND=보호된 공통 기준선. 같은 이름의 라벨은 긴 전선 한 줄과 같습니다.','R*.1/2는 이 회로도의 논리 단자입니다. 기존 A2 실장표의 저항 다리 번호·홀 좌표와 혼용하지 마세요.'],18)
    s.note(1290,1510,['확인 전제: Matrix 3.4~4.2V 직결 동작, 충전 전류·치수, Q4/D6 수납.','A1 USB 정비: 도크와 배터리를 먼저 분리. 충전 중 A1은 OFF 운용.','실물/펌웨어 검증 전 검토안. PCB 배치·Gerber·SPICE 검증 결과는 아님.'],18,GOLD)
    return s

def sensor_sheet():
    s=Sheet(P,'P-02','패드 센서 77개 · 전체 개별 회로','S[r,c]의 r=뒤에서 0~6행 / c=왼쪽에서 0~10열 / C=짧은 다리 2번, E=긴 다리 1번 (절단 전)')
    for r in range(7):
        x=40+(r%4)*575;y=180+(r//4)*480
        s.panel(x,y,560,453,f'센서 행 {r} → M{r} → Zero GPIO{ADC[r]}','PT204-6B 11개 / C15=영점용 GND / EN=GND')
        top=y+108;sy=y+163;my=y+255
        s.wire('3V3S',(x+27,top),(x+532,top));s.label(x+30,top-12,'3V3S')
        # Eleven explicit two-terminal phototransistors; optical arrows point inwards.
        for c in range(11):
            xx=x+45+c*44;ref=f'S{r}_{c}'
            s.pin(ref,'2C',xx,sy-23);s.pin(ref,'1E',xx,sy+23)
            s.circ(xx,sy,14,'#fff',INK);s.l([(xx-5,sy-8),(xx-5,sy+8)],INK,1.5)
            s.l([(xx,sy-23),(xx,sy-12),(xx-5,sy-5)],INK,1.5);s.l([(xx-5,sy+5),(xx,sy+12),(xx,sy+23)],INK,1.5)
            s.poly([(xx,sy+12),(xx-6,sy+9),(xx-2,sy+5)],INK,INK)
            for dd in (0,7):
                s.l([(xx-23,sy-16+dd),(xx-12,sy-7+dd)],INK,1)
                s.poly([(xx-12,sy-7+dd),(xx-18,sy-9+dd),(xx-15,sy-13+dd)],INK,INK)
            s.wire('3V3S',(xx,top),(xx,sy-23));s.dot(xx,top,'3V3S');s.attached.add((ref,'2C'))
            s.t(xx+8,sy+48,f'S{r},{c}',11,True);s.t(xx+5,sy-23,'C',8);s.t(xx+5,sy+25,'E',8)
            s.pin(f'M{r}',f'C{c}',xx,my)
            s.link((ref,'1E'),(f'M{r}',f'C{c}'));s.t(xx,my+17,f'C{c}',10,False,anchor='middle')
        s.rect(x+25,my,496,58,'#f1f6f2',WIRE,3)
        # Channel pin labels must sit above the module fill.
        for c in range(11):s.t(x+45+c*44,my+17,f'C{c}',10,False,anchor='middle')
        s.t(x+273,my+42,f'M{r} · CD74HC4067 모듈 (실크 단자 기준)',15,True,anchor='middle')
        # All remaining module terminals are individually explicit beneath it.
        controls=['VCC','GND','EN','C15','S0','S1','S2','S3','SIG']
        for i,pin in enumerate(controls):
            xx=x+55+i*58; yy=my+58;s.pin(f'M{r}',pin,xx,yy);s.t(xx+7,yy+18,pin,11)
            n=s.net(f'M{r}',pin);s.wire(n,(xx,yy),(xx,yy+42));s.attached.add((f'M{r}',pin))
            if n=='GND':s.ground(xx,yy+42)
            else:s.label(xx,yy+65,n,'middle',11)
        s.two(f'CM{r}',x+462,y+415,False,small=True);s.stub(f'CM{r}','1',-35,0,'end',size=12);s.stub(f'CM{r}','2',35,0,'start',size=12)
        s.t(x+29,y+426,'ADC 행별 RL/CF는 P-01에 표시 · CM은 MUX 옆 배치',12,False,MUTED)
    s.note(43,1650,['77개 센서의 C는 3V3S에 공통 연결, E는 각각 다른 C0~C10로 연결합니다. 센서 E끼리 묶지 않습니다.'],18)
    return s

def pfet(s,ref,x,y,flip=False):
    # SOIC-8 P-MOS in series: D left, S right (flip swaps), G below. Pin keys come from circuit_data.
    p=s.circuit.parts[ref];d,g,src=(next(k for k in p['pins'] if k.endswith(e)) for e in 'DGS');m=-1 if flip else 1
    s.circ(x,y+12,34,'#fff',INK)
    s.l([(x-50*m,y),(x-18*m,y),(x-18*m,y+14)],INK);s.l([(x+50*m,y),(x+18*m,y),(x+18*m,y+14)],INK)
    for a,b in [(-24,-10),(-6,6),(10,24)]:s.l([(x+a,y+14),(x+b,y+14)],INK,3)
    s.l([(x,y+14),(x,y+4),(x+18*m,y+4)],INK);s.poly([(x,y+6),(x-4,y+12),(x+4,y+12)],INK,INK)
    s.l([(x-24,y+22),(x+24,y+22)],INK,2.5);s.l([(x,y+22),(x,y+55)],INK)
    s.pin(ref,d,x-50*m,y);s.pin(ref,src,x+50*m,y);s.pin(ref,g,x,y+55)
    s.t(x,y-44,ref,16,True,anchor='middle');s.t(x,y-28,p['value'].split(' / ')[0],12,anchor='middle')
    for k,xx in [(d,x-48*m),(src,x+48*m)]:s.t(xx,y-6,k,11,anchor='start' if xx<x else 'end')
    s.t(x+5,y+50,g,11)

def pad_master():
    s=Sheet(P,'P-01','패드 전체 회로도','Zero + 센서 77개 + MUX 7개 + AHCT125 + 4개 LED 체인(384개) / 센서 전개 P-02 · LED 전개 P-03')
    s.panel(40,178,810,923,'수광부 · MUX · ADC 필터 7채널','각 M[r]의 11개 센서와 모든 제어 단자는 P-02에서 전개')
    s.note(65,268,['모든 MUX: VCC=3V3M, GND/EN/C15=GND','S0=ADDR0 · S1=ADDR1 · S2=ADDR2 · S3=ADDR3','각 MUX 옆 CM0~CM6=100nF (P-02)'],16)
    for r in range(7):
        y=346+r*81;s.rect(72,y-24,290,52,'#f1f6f2',WIRE,3)
        s.t(87,y-2,f'M{r}  C0~C10 ← S[{r},0..10]',15,True);s.t(87,y+18,'CD74HC4067 모듈 / SIG →',13)
        # MUX pins are fully rendered once on P-02; this overview port is a named sheet connection.
        s.wire(f'ADC_{r}',(362,y),(737,y));s.label(744,y+4,f'ADC_{r}',size=14)
        s.r(f'RL{r}',477,y+31,True,small=.5);s.two(f'CF{r}',630,y+31,True,small=.5)
        for ref in (f'RL{r}',f'CF{r}'):
            xx,yy=s.point(ref,'1');s.wire(f'ADC_{r}',(xx,y),(xx,yy));s.dot(xx,y,f'ADC_{r}');s.attached.add((ref,'1'));s.stub(ref,'2',0,1)
        s.t(71,y+46,f'M{r}.SIG → GPIO{ADC[r]}',12,False,MUTED)
    s.note(65,1090,['RL=4.7k / CF=10nF. Zero 가까이에 두고 각 ADC 신호에 병렬 연결.'],15)

    s.panel(880,178,584,923,'패드 제어 · U-P1')
    left=[('3V3',345),('GND',388)]+[(f'GPIO{g}',480+r*40) for r,g in enumerate(ADC)]
    right=[(f'GPIO{11+i}',480+i*40) for i in range(4)]+[(f'GPIO{g}',680+i*40) for i,g in enumerate(DATA)]+[('GPIO38',880),('GPIO39',920),(f'GPIO{LED_EN_GPIO}',960)]
    s.module('U-P1',1070,260,210,757,left,right,'ESP32-S3-Zero')
    for p,y in left:s.stub('U-P1',p,-28,0,'end',size=13)
    for p,y in right:s.stub('U-P1',p,25,0,'start',size=13)
    s.pin('U-P1','5V',1304,345);s.l([(1280,345),(1304,345)],MUTED);s.t(1268,350,'5V',15,anchor='end');s.stub('U-P1','5V');s.t(1320,350,'NC',13)
    # USB-C is already part of the purchased development board.
    for i,(pk,uk,n) in enumerate([('VBUS','USB.VBUS','USB_5V'),('D+','USB.D+','USB_DP'),('D-','USB.D-','USB_DM'),('GND','USB.GND','GND')]):
        xx=1111+i*42;s.pin('J-USB',pk,xx,224);s.pin('U-P1',uk,xx,260);s.link(('J-USB',pk),('U-P1',uk));s.t(xx,217,pk,10,anchor='middle')
    s.t(1173,196,'PC USB 케이블',15,True,anchor='middle')
    s.note(906,1054,['USB.*는 USB-C 내부 접점 표기.','기판의 5V 패드에 LED +5V를 넣지 않음.'],15)

    s.panel(1495,178,865,923,'LED 데이터 4채널 · 384개','U-P2 = SN74AHCT125N / DIP-14 · AHCT 사용, HC로 대체하지 않음')
    for ch,(ai,yo,oe) in enumerate([(2,3,1),(5,6,4),(9,8,10),(12,11,13)]):
        y=356+ch*169;gx=1700
        # Logic buffer: active-low enable bubble, all actual IC pins explicit.
        s.poly([(gx-45,y-34),(gx-45,y+34),(gx+18,y)],'#fff',INK)
        s.pin('U-P2',f'{ai}A',gx-75,y);s.l([(gx-75,y),(gx-45,y)],SIGNAL,2,f'DATA{ch}')
        s.pin('U-P2',f'{yo}Y',gx+42,y);s.l([(gx+18,y),(gx+42,y)],SIGNAL,2,f'Y{ch}')
        s.circ(gx-23,y+26,5,'#fff',INK);s.pin('U-P2',f'{oe}OE',gx-23,y+73);s.l([(gx-23,y+31),(gx-23,y+73)],SIGNAL,2,'OE_N')
        s.t(gx-60,y-42,str(ai),12);s.t(gx+27,y-10,str(yo),12);s.t(gx-15,y+56,f'{oe} /OE',11)
        s.t(gx-12,y-63,f'U-P2.{ch+1}',16,True,anchor='middle');s.stub('U-P2',f'{ai}A',-52,0,'end',size=13);s.stub('U-P2',f'{oe}OE',0,16,size=12)
        s.r(f'RP{ch}',1560,y+74,True,small=True);s.wire(f'DATA{ch}',(1560,y),(1625,y));s.wire(f'DATA{ch}',(1560,y),s.point(f'RP{ch}','1'));s.dot(1560,y,f'DATA{ch}');s.attached.add((f'RP{ch}','1'));s.stub(f'RP{ch}','2',0,5)
        s.r(f'RD{ch}',1800,y,False);s.link(('U-P2',f'{yo}Y'),(f'RD{ch}','1'));s.stub(f'RD{ch}','2',45,0,'start',size=13)
        s.r(f'RPD{ch}',1930,y+74,True,small=True);s.wire(f'LED{ch}_IN',(1930,y),s.point(f'RPD{ch}','1'));s.dot(1930,y,f'LED{ch}_IN');s.attached.add((f'RPD{ch}','1'));s.stub(f'RPD{ch}','2',0,5)
        # Four physical rows per chain, drawn as two-terminal data subassemblies.
        sx=2023;ex=2308
        for j in range(4):
            yy=y-65+j*29;forward=j%2==0;row=led_row(ch,j)
            s.rect(sx,yy,ex-sx,21,'#f6f8f3',WIRE,2)
            s.t((sx+ex)/2,yy+15,f'줄 {row+1:02d}: L{ch}_{j*24:03d}~{(j+1)*24-1:03d} '+('→' if forward else '←'),12,False,anchor='middle')
            if j==0:
                s.wire(f'LED{ch}_IN',(1890,y),(1970,y),(1970,yy+10),(sx,yy+10));s.t(sx-6,yy+6,'DIN',10,anchor='end')
            if j<3:
                side=ex if forward else sx; n=f'L{ch}_{j*24+23:03d}_OUT'
                s.wire(n,(side,yy+10),(side+(13 if forward else -13),yy+10),(side+(13 if forward else -13),yy+39),(side,yy+39))
            else:
                s.l([(ex,yy+10),(ex+15,yy+10)],MUTED);s.l([(ex+11,yy+6),(ex+19,yy+14)],MUTED);s.l([(ex+11,yy+14),(ex+19,yy+6)],MUTED)
        s.t(2165,y+95,f'체인 {ch} / 96개 / 최종 DOUT NC',12,True,anchor='middle')
    # IC power pins and local bypass are separate units of the same U-P2.
    s.pin('U-P2','14VCC',1860,1025);s.t(1788,1030,'U-P2.14',14,True);s.stub('U-P2','14VCC',0,-31)
    s.pin('U-P2','7GND',1980,1025);s.t(1970,1050,'U-P2.7',14,True);s.stub('U-P2','7GND',0,35)
    s.two('C-U2',2180,1025);s.stub('C-U2','1',-35,0,'end',size=13);s.stub('C-U2','2',32,0,'start',size=13)
    s.two('F-P1',1640,1025,small=True);s.stub('F-P1','1',-45,0,'end',size=13);s.stub('F-P1','2',45,0,'start',size=13)
    s.note(1520,1082,['모든 LED 줄의 양끝 +5V/GND 전원 연결은 P-03에 전개.'],15)

    s.panel(40,1131,840,446,'전원 분리·분배·필터','PC USB=제어부 / 별도 5V 6A=LED·AHCT / 공통 GND 한 점')
    s.pin('PS-P','+',94,1264);s.pin('PS-P','-',94,1335);s.t(67,1238,'PS-P +5V',15,True);s.t(68,1365,'PS-P -',14)
    pfet(s,'Q-P4',200,1264);s.link(('PS-P','+'),('Q-P4','5~8D'));s.stub('PS-P','-',0,34)
    s.r('R_G4',285,1340);s.link(('Q-P4','4G'),('R_G4','1'),[(200,1340)]);s.stub('R_G4','2',0,15)
    prev=('Q-P4','1·2·3S')
    for ref,xx in [('C-P1a',390),('C-P1b',530),('RB',660)]:
        s.two(ref,xx,1309,True);s.link(prev,(ref,'1'));s.stub(ref,'2',0,16);prev=(ref,'1')
    pfet(s,'Q-P3',780,1264,True);s.link(prev,('Q-P3','1·2·3S'));s.stub('Q-P3','5~8D',0,-60)
    s.r('R_G',780,1374,True,reverse=True);s.link(('Q-P3','4G'),('R_G','2'));s.stub('R_G','1',0,20)
    s.r('RF',223,1462);s.stub('RF','1',-60,0,'end');s.two('C-MB',429,1507,True);s.two('C-MF',665,1507,True)
    s.link(('RF','2'),('C-MB','1'));s.link(('C-MB','1'),('C-MF','1'));s.dot(429,1462,'3V3M');s.label(551,1448,'3V3M','middle')
    for ref in ['C-MB','C-MF']:s.stub(ref,'2',0,0)
    s.note(745,1480,['LED 운용 상한 4A','전류는 굵은 모선으로','USB +5V와 병합 금지'],14,GOLD)

    def sense_panel(x,ref,r1,r2,r3,title,sub,out,src):
        s.panel(x,1131,715,446,title,sub)
        qx=x+427;qy=1390;s.npn(ref,qx,qy);s.r(r3,qx+20,1268,True);s.stub(r3,'1',0,-6);s.link((r3,'2'),(ref,'3C'));s.label(qx+96,qy-57,out,'start',14);s.wire(out,(qx+20,qy-60),(qx+89,qy-60));s.dot(qx+20,qy-60,out)
        s.r(r1,x+180,qy);s.stub(r1,'1',-39,0,'end',size=14);s.link((r1,'2'),(ref,'1B'))
        s.r(r2,x+300,1480,True);s.link((r2,'1'),(ref,'1B'),[(x+300,qy)]);s.dot(x+300,qy,s.net(ref,'1B'));s.stub(r2,'2',0,20);s.stub(ref,'2E',0,95)
    sense_panel(910,'Q-P1','RA1','RA2','RA3','LED 어댑터 감지','ADAPTER_N LOW=어댑터 있음 / 꺼진 Zero로 직접 5V 인가 방지','ADAPTER_N','+5V_LED')
    sense_panel(1645,'Q-P2','RE1','RE2','RE3','LED 출력 허용',f'GPIO{LED_EN_GPIO} HIGH → Q-P2 ON → OE_N LOW → 버퍼 출력 허용','OE_N','LED_EN')
    # Optional calibration switch is a small independent input circuit.
    s.t(64,1620,'보정 입력(선택)',18,True);s.t(348,1607,'SW-CAL',15,True,anchor='middle')
    s.pin('SW-CAL','1',295,1634);s.pin('SW-CAL','2',402,1634)
    s.l([(295,1634),(335,1634)],INK);s.circ(335,1634,3,'#fff',INK);s.l([(364,1634),(402,1634)],INK);s.circ(364,1634,3,'#fff',INK);s.l([(335,1634),(359,1620)],INK)
    s.stub('SW-CAL','1',-30,0,'end',size=13);s.stub('SW-CAL','2',30,0,'start',size=13)
    s.note(760,1620,[f'GPIO39 내부 풀업 / GPIO38 LOW 확인 후 GPIO{LED_EN_GPIO} HIGH. 전원 부팅·어댑터 분리 시 데이터 GPIO {"·".join(map(str, DATA))}와 GPIO{LED_EN_GPIO} LOW.','주황 안내는 설계 검증 조건입니다. 광학 성능, 전체 전류, 미전원 버퍼 역유입은 실물에서 확인.'],16,GOLD)
    return s

def led_sheet():
    s=Sheet(P,'P-03','패드 LED 384개 · 16줄 전체 연결','전원은 모든 픽셀에 병렬, DATA만 직렬 / 4개 독립 체인 / 소자명 L체인_인덱스 / 스트립 자체 내부 배선은 제조품에 포함')
    for ch in range(4):
        x=40+(ch%2)*1180;y=190+(ch//2)*715
        s.panel(x,y,1140,680,f'체인 {ch} · GPIO{DATA[ch]} → AHCT125 → RD{ch} → LED{ch}_IN','위치: 뒤에서 '+str(ch*4+1)+'~'+str(ch*4+4)+'행 / DIN은 '+str(led_row(ch,0)+1)+'행 왼쪽 / 마지막 DOUT 미연결')
        xfirst=x+80; pitch=31
        for j in range(4):
            yy=y+149+j*98; row=led_row(ch,j);forward=j%2==0
            s.t(x+22,yy+8,f'{row+1:02d}',12,True);s.t(x+22,yy+29,'행',11)
            # Physically parallel power rails, connected at both ends of each strip.
            railL=x+54;railR=x+1097;top=yy-28;bot=yy+38
            s.wire('+5V_STRIP',(railL,top),(railR,top));s.wire('GND',(railL,bot),(railR,bot));s.label(railL,top-7,'+5V_STRIP','start',10);s.label(railR,top-7,'+5V_STRIP','end',10)
            s.t(railL,bot+12,'GND',10);s.t(railR,bot+12,'GND',10,anchor='end')
            for col in range(24):
                n=24*j+(col if forward else 23-col);ref=f'L{ch}_{n:03d}';xx=xfirst+col*pitch
                s.rect(xx,yy-10,23,25,'#f2f6eb',WIRE,1);s.t(xx+11.5,yy+7,f'{n:03d}',8,True,anchor='middle')
                for pin,px,py in [('VDD',xx+8,yy-10),('GND',xx+16,yy+15),('DIN',xx if forward else xx+23,yy+2),('DOUT',xx+23 if forward else xx,yy+2)]:s.pin(ref,pin,px,py)
                s.wire('+5V_STRIP',(xx+8,top),(xx+8,yy-10));s.wire('GND',(xx+16,yy+15),(xx+16,bot));s.circ(xx+8,top,1.6,POWER,net='+5V_STRIP');s.circ(xx+16,bot,1.6,INK,net='GND');s.attached.update(((ref,'VDD'),(ref,'GND')))
                if n<95:
                    # Internal strip links or row-end jumper, routed below that row's GND rail.
                    nxt=f'L{ch}_{n+1:03d}'
                    if (n+1)//24==j:
                        nx=xx+pitch if forward else xx-pitch;end=(nx,yy+2) if forward else (nx+23,yy+2)
                        s.wire(s.net(ref,'DOUT'),s.point(ref,'DOUT'),end);s.attached.add((ref,'DOUT'));s.attached.add((nxt,'DIN'))
                    elif j<3:
                        side=x+1112 if forward else x+45; nexty=yy+98+2
                        s.wire(s.net(ref,'DOUT'),s.point(ref,'DOUT'),(side,yy+2),(side,nexty),(s.point(ref,'DOUT')[0],nexty));s.attached.add((ref,'DOUT'));s.attached.add((nxt,'DIN'))
                else:
                    px,py=s.point(ref,'DOUT');s.l([(px,py),(px+14,py)],MUTED);s.l([(px+10,py-4),(px+18,py+4)],MUTED);s.l([(px+10,py+4),(px+18,py-4)],MUTED);s.attached.add((ref,'DOUT'))
            if j==0:
                first=f'L{ch}_000';s.stub(first,'DIN',-24,0,'end',size=11)
            # Both strip ends are injection terminals, not series power connections.
            for px in (railL,railR):s.circ(px,top,4,'#fff',POWER,net='+5V_STRIP');s.circ(px,bot,4,'#fff',INK,net='GND')
        s.note(x+24,y+650,['붉은 +5V / 검은 GND: 매 줄 양끝 주입. 파란 선: DIN → DOUT 데이터.'],13)
    s.note(43,1650,['픽셀 블록은 스트립의 VDD/GND/DIN/DOUT 기능 단자입니다. 실제 LED 칩의 패키지 다리 번호는 구매 제품 자료로 확정합니다.'],17)
    return s

def validate(circuit,sheets):
    drawn=set().union(*(s.drawn for s in sheets));missing=set(circuit.parts)-drawn
    # Device terminals at the master/expanded sheet boundaries are intentional hierarchical ports.
    assert not missing,(circuit.name,'undrawn',missing)
    rendered=set().union(*(set(s.anchors) for s in sheets))
    wanted={(r,p) for r,c in circuit.parts.items() for p in c['pins']}
    assert rendered==wanted,(circuit.name,'pins',wanted-rendered,rendered-wanted)
    attached=set().union(*(s.attached for s in sheets))
    assert not (wanted-attached),(circuit.name,'unattached',wanted-attached)
    for n,pins in circuit.nets().items():assert len(pins)>=2,(circuit.name,'single pin net',n,pins)
    return {'components':len(circuit.parts),'pins':len(wanted),'nets':len(circuit.nets()),'pages':len(sheets),'rendered_pins':len(rendered)}

def export(circuit,sheets):
    prefix=circuit.name
    # Large vector sheets preserve readability at any display or printing scale.
    pdf=OUT/(prefix+'_전체회로도.pdf');cv=canvas.Canvas(str(pdf),pagesize=(W,H),pageCompression=1)
    cv.setTitle(('큐브' if prefix=='CUBE' else '패드')+' 전체 회로도 · 검토안 R2');cv.setAuthor('CUBE SPACE')
    for s in sheets:
        cv.bookmarkPage(s.code);cv.addOutlineEntry(s.title,s.code)
        s.pdf(cv);cv.showPage();(OUT/(s.code+'.svg')).write_text(s.svg())
    cv.save()
    with (OUT/(prefix+'_전체단자연결표.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['부품','값·제품','단자','연결선 이름','확인 사항'])
        for ref,p in circuit.parts.items():
            for pin,n in p['pins'].items():w.writerow([ref,p['value'],pin,n if n is not None else 'NC',p['note']])
    with (OUT/(prefix+'_부품표.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['부품명','규격','종류','비고'])
        for ref,p in circuit.parts.items():w.writerow([ref,p['value'],p['kind'],p['note']])
    data={'parts':circuit.parts,'nets':circuit.nets(),'descriptions':circuit.descriptions}
    (OUT/(prefix+'_회로연결.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    templ=(ROOT/'work/circuit_viewer_template.html').read_text()
    ops=''.join(f'<option value="{i}">{s.code} · {html.escape(s.title)}</option>' for i,s in enumerate(sheets))
    sheets_html=''.join(f'<div class="sheet" data-sheet="{i}"'+(' hidden' if i else '')+'>'+s.svg()+'</div>' for i,s in enumerate(sheets))
    links=''.join(f'<a href="{html.escape(u,quote=True)}" target="_blank" rel="noreferrer">{html.escape(t)} ↗</a>' for t,u in SOURCES)
    replace={'__NAME__':'큐브' if prefix=='CUBE' else '패드','__PREFIX__':prefix,'__OPTIONS__':ops,'__SHEETS__':sheets_html,'__DATA__':json.dumps(data,ensure_ascii=False).replace('</','<\\/'),'__SOURCES__':links,'__OTHER__':'PAD' if prefix=='CUBE' else 'CUBE','__OTHER_NAME__':'패드' if prefix=='CUBE' else '큐브','__COUNT__':str(len(sheets))}
    for a,b in replace.items():templ=templ.replace(a,b)
    assert not re.search(r'__[A-Z_]+__',templ)
    (OUT/(prefix+'_전체회로.html')).write_text(templ)

def main():
    cs=[cube_sheet()];ps=[pad_master(),sensor_sheet(),led_sheet()]
    checks={'CUBE':validate(C,cs),'PAD':validate(P,ps)}
    assert sum(p['kind']=='photo' for p in P.parts.values())==77
    assert sum(p['kind']=='pixel' for p in P.parts.values())==384
    assert sum(p['kind']=='mux' for p in P.parts.values())==7
    assert 'R6' not in C.parts and 'R7' not in C.parts
    for ch in range(4):
        assert P.parts[f'L{ch}_000']['pins']['DIN']==f'LED{ch}_IN'
        assert P.parts[f'L{ch}_095']['pins']['DOUT'] is None
        for n in range(95):assert P.parts[f'L{ch}_{n:03d}']['pins']['DOUT']==P.parts[f'L{ch}_{n+1:03d}']['pins']['DIN']
    export(C,cs);export(P,ps)
    (OUT/'검증_기록.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    print(json.dumps(checks,ensure_ascii=False))

if __name__=='__main__':main()
