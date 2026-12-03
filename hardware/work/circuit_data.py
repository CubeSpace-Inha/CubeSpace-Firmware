"""Module-boundary schematics, consolidated from Rev E + electrical review R1."""
from collections import defaultdict

class Circuit:
    def __init__(self, name):
        self.name=name; self.parts={}; self.descriptions={}
    def add(self, ref, value, pins, note='', kind=''):
        assert ref not in self.parts, ref
        self.parts[ref]={'value':value,'pins':pins,'note':note,'kind':kind}
    def two(self, ref, value, a, b, kind='R', note=''):
        pins={'A':a,'K':b} if kind in ('D','LED') else {'1':a,'2':b}
        self.add(ref,value,pins,note,kind)
    def nets(self):
        out=defaultdict(list)
        for ref,p in self.parts.items():
            for pin,net in p['pins'].items():
                if net is not None:out[net].append(f'{ref}.{pin}')
        return dict(sorted(out.items()))

C=Circuit('CUBE')
C.add('A1','Waveshare ESP32-S3-Matrix',{'5V':'V_A1','G':'GND','3V3':'3V3','GPIO1':'IR_GATE','GPIO2':'CONTACT_N','GPIO4':'VBAT_ADC','GPIO5':'DOCK_N','GPIO6':'PWR_HOLD','GPIO7':'BTN_N'},'상용 개발보드. 나머지 외부 패드 미연결. GPIO7 내부 풀업 사용.','module')
C.add('U1','TP4056 + 보호회로 / SZH-LIP001',{'IN+':'DOCK5V','IN-':'GND','OUT+':'VBAT','OUT-':'GND','B+':'BAT_PLUS','B-':'BAT_MINUS'},'IN-/OUT- 내부 공통 여부와 보호 경로 실물 확인. 내부 Rprog를 10k로 교체하는 시험안.','module')
C.add('B1','TW602030 / 1S 3.7V 300mAh',{'+':'BAT_PLUS','-':'BAT_MINUS'},'셀 허용 충전전류·커넥터 극성 확인.','battery')
C.add('J-BAT','분리형 2핀 커넥터',{'1':'BAT_PLUS','2':'BAT_MINUS'},'핀 1/2는 본 도면의 극성 정의. 실제 하우징 번호·극성 확인.','connector')
C.add('P1','도크 + 접점',{'1':'DOCK_RAW'},kind='contact')
C.add('P2','도크 - 접점',{'1':'GND'},kind='contact')
C.add('SW2','TL1015AF160QG',{'1':'BTN','2':'GND'},'E-Switch 순간 버튼. 상부 작동, 전기 단자 2개.','switch')
C.add('S1','Omron D2F-01FL-D',{'NO':'CONTACT_N','COM':'GND','NC':None},kind='switch')
C.add('Q1','2N3904 / TO-92',{'B':'IR_B','C':'IR_K','E':'GND'},'B/C/E로 식별. onsemi 예: 1=E, 2=B, 3=C. 다른 제조사 대조 필수.','NPN')
C.add('Q2','AO3401A',{'1G':'PWR_GATE','2S':'VBAT','3D':'V_A1'},'P채널. 내부 다이오드 때문에 OFF가 USB 역급전 차단을 보장하지 않음.','PMOS')
C.add('Q3','MMBT3904-7-F',{'1B':'Q3_B','2E':'GND','3C':'PWR_GATE'},kind='NPN')
C.add('Q4','MMBT3904-7-F',{'1B':'Q4_B','2E':'GND','3C':'DOCK_N'},'R1 보완. R6/R7 분압 대신 LOW 활성 입력.','NPN')
for ref,value,a,b,k in [('D1','TSAL4400 / 940nm','IR_A','IR_K','LED'),('D2','1N5819','DOCK_RAW','DOCK5V','D'),('D3','1N4148W','PWR_GATE','BTN','D'),('D4','1N4148W','GND','Q3_B','D'),('D5','1N4148W','BTN_N','BTN','D'),('D6','1N4148W','PWR_HOLD','HOLD_ISO','D')]:C.two(ref,value,a,b,k)
for ref,value,a,b in [('R1','47 ohm','3V3','IR_A'),('R2','1k','IR_GATE','IR_B'),('R3','100k','IR_B','GND'),('R4','200k','V_A1','VBAT_ADC'),('R5','100k','VBAT_ADC','GND'),('R8','10k','3V3','CONTACT_N'),('R9','100k','VBAT','PWR_GATE'),('R10','10k','HOLD_ISO','Q3_B'),('R11','100k','Q3_B','GND'),('R12','100k','DOCK_PULSE','Q3_B'),('R13','47k','DOCK5V','Q4_B'),('R14','100k','Q4_B','GND'),('R15','10k','3V3','DOCK_N')]:C.two(ref,value,a,b)
for ref,value,a,b in [('C1','10nF','CONTACT_N','GND'),('C2','100nF','VBAT_ADC','GND'),('C3','10uF ceramic','DOCK5V','DOCK_PULSE'),('C4','100uF ceramic','V_A1','GND')]:C.two(ref,value,a,b,'C')
C.descriptions={'GND':'보호된 OUT- 기준 공통선. 배터리 B-와 외부 단락 금지.','V_A1':'Q2를 지난 배터리 전압. A1의 5V 이름 패드로 들어가지만 승압된 5V가 아님.','PWR_GATE':'Q2 게이트. LOW이면 전원 ON.','BTN':'순간 버튼 공통 노드. 누르면 GND.','BTN_N':'GPIO7 입력. 내부 풀업 사용, 버튼 누름 LOW.','Q3_B':'전원 유지용 Q3 베이스. GPIO6과 도크 연결 펄스가 구동.','DOCK_N':'GPIO5 입력. 도크 전압이 있으면 LOW.','CONTACT_N':'GPIO2 입력. 바닥 스위치가 닫히면 LOW.','VBAT_ADC':'GPIO4 ADC. Q2 뒤 전압의 1/3(200k/100k, ADC ATTEN2 범위).','IR_GATE':'GPIO1 출력. HIGH일 때 Q1을 통해 IR LED 구동.'}

# 제어 기판 배치(work/pad/boards.py)에 맞춘 핀: 먹스 M0~M6 = ADC1 GPIO 3·4·5·7·8·9·10(GPIO6은 안테나 곁이라 안 씀),
# LED 체인 0~3 = GPIO 1·2·41·40, LED_EN = GPIO17(리셋 풀 없음, 켤 때 LOW 글리치만), 먹스 주소 = GPIO11~14.
P=Circuit('PAD'); ADC=[3,4,5,7,8,9,10]; DATA=[1,2,41,40]; LED_EN_GPIO=17
up={'USB.VBUS':'USB_5V','USB.D+':'USB_DP','USB.D-':'USB_DM','USB.GND':'GND','3V3':'3V3S','GND':'GND','5V':None}
up.update({f'GPIO{g}':f'ADC_{r}' for r,g in enumerate(ADC)})
up.update({f'GPIO{11+i}':f'ADDR{i}' for i in range(4)})
up.update({f'GPIO{g}':f'DATA{i}' for i,g in enumerate(DATA)})
up.update({'GPIO38':'ADAPTER_N','GPIO39':'CAL_N',f'GPIO{LED_EN_GPIO}':'LED_EN'})
P.add('U-P1','Waveshare ESP32-S3-Zero / SKU25081',up,'USB.*는 기판 USB-C 커넥터 내부 접점. 별도 USB 배선 제작 불필요. 5V 패드는 NC.','module')
P.add('J-USB','PC USB cable',{'VBUS':'USB_5V','D+':'USB_DP','D-':'USB_DM','GND':'GND'},'완성 데이터 케이블로 기판 USB-C에 연결.','connector')
P.add('PS-P','GST60A05-P1J / 5V 6A',{'+':'P5V_IN','-':'GND'},kind='supply')
P.add('Q-P4','NTMS10P02R2G / SOIC-8',{'5~8D':'P5V_IN','4G':'Q_P4_G','1·2·3S':'+5V_LED'},'입력 직렬 역극성 보호 P채널. D=어댑터 +, S=+5V_LED. Adafruit 1212 변환 기판 위.','PMOS')
P.two('R_G4','100k','Q_P4_G','GND',note='Q-P4 게이트 → GND.')
P.two('C-P1a','470uF / >=10V','+5V_LED','GND','CP')
P.two('C-P1b','470uF / >=10V','+5V_LED','GND','CP')
P.two('RB','4.7k','+5V_LED','GND',note='방전 저항. 입력 기판.')
P.add('Q-P3','NTMS10P02R2G / SOIC-8',{'1·2·3S':'+5V_LED','4G':'Q_P3_G','5~8D':'+5V_STRIP'},'LED 전원 차단 P채널. 핀 배치는 NTMS10P02R2/D 1쪽 핀 배치도와 대조. Adafruit 1212 변환 기판 위.','PMOS')
P.two('R_G','100k','OE_N','Q_P3_G',note='입력 기판, 게이트 옆.')
P.two('RF','10 ohm','3V3S','3V3M')
P.two('C-MB','100uF / >=6.3V','3V3M','GND','CP')
P.two('C-MF','100nF','3V3M','GND','C','R1 전원 필터 설명의 공통 100nF. 기존 구매표 수량 누락을 반영.')
for r,g in enumerate(ADC):
    pins={'VCC':'3V3M','GND':'GND','EN':'GND','SIG':f'ADC_{r}','C15':'GND'}
    pins.update({f'S{i}':f'ADDR{i}' for i in range(4)})
    pins.update({f'C{c}':f'SEN_{r}_{c}' for c in range(11)})
    P.add(f'M{r}','CD74HC4067 module',pins,'모듈 실크 단자명 사용. IC 다리 번호가 아님.','mux')
    P.two(f'CM{r}','100nF','3V3M','GND','C')
    P.two(f'RL{r}','4.7k',f'ADC_{r}','GND')
    P.two(f'CF{r}','10nF',f'ADC_{r}','GND','C')
    for c in range(11):P.add(f'S{r}_{c}','PT204-6B',{'1E':f'SEN_{r}_{c}','2C':'3V3S'},'절단 전 긴 다리=1 E, 짧은 다리=2 C.','photo')
pins={'14VCC':'+5V_BUF','7GND':'GND'}
for i,(a,y,oe) in enumerate([(2,3,1),(5,6,4),(9,8,10),(12,11,13)]):
    pins[f'{a}A']=f'DATA{i}';pins[f'{y}Y']=f'Y{i}';pins[f'{oe}OE']='OE_N'
    P.two(f'RD{i}','330 ohm',f'Y{i}',f'LED{i}_IN')
    P.two(f'RP{i}','100k',f'DATA{i}','GND')
    P.two(f'RPD{i}','10k',f'LED{i}_IN','GND')
P.add('U-P2','SN74AHCT125N / DIP-14',pins,'AHCT 제품. 채널 A/Y/OE 숫자는 실제 DIP 핀 번호.','buffer')
P.two('C-U2','100nF','+5V_BUF','GND','C')
P.two('F-P1','RXEF050 PTC','+5V_LED','+5V_BUF','F','버퍼 전원 직렬 PTC(Littelfuse RXEF050 예비품). 기판 밖: 입력 기판 J_FP(+5V_LED 모선) → AWG20 약 30 → F-P1(판 밑면, 열수축) → AWG22 → 데이터 기판 J_5VL.')
P.add('Q-P1','MMBT3904-7-F',{'1B':'QA_B','2E':'GND','3C':'ADAPTER_N'},kind='NPN')
P.add('Q-P2','MMBT3904-7-F',{'1B':'QE_B','2E':'GND','3C':'OE_N'},kind='NPN')
for ref,value,a,b in [('RA1','47k','+5V_LED','QA_B'),('RA2','100k','QA_B','GND'),('RA3','10k','3V3S','ADAPTER_N'),('RE1','10k','LED_EN','QE_B'),('RE2','100k','QE_B','GND'),('RE3','10k','+5V_LED','OE_N')]:P.two(ref,value,a,b)
P.add('SW-CAL','재보정 순간 버튼 (선택)',{'1':'CAL_N','2':'GND'},'미실장 가능. GPIO39 내부 풀업 사용.','switch')
UP_CHAINS=(0,3)  # 데이터선 0·3은 묶음 끝 줄로 들어가 위로 간다(build_pad_layout.UP_LINES와 같음)
def led_row(ch,j):
    """체인 ch에서 j번째로 지나가는 줄의 위치(0~15)."""
    return ch*4+(3-j if ch in UP_CHAINS else j)
for ch in range(4):
    for n in range(96):
        din=f'LED{ch}_IN' if n==0 else f'L{ch}_{n-1:03d}_OUT'
        dout=f'L{ch}_{n:03d}_OUT' if n<95 else None
        j=n//24; col=n%24 if j%2==0 else 23-n%24; row=led_row(ch,j)
        P.add(f'L{ch}_{n:03d}','5V addressable RGB pixel',{'VDD':'+5V_STRIP','GND':'GND','DIN':din,'DOUT':dout},f'스트립 내 픽셀. 뒤에서 {row+1}행, 왼쪽에서 {col+1}열. 칩 패키지 핀 번호는 제품 미확정.','pixel')
P.descriptions={'USB_5V':'PC USB에서 Zero 내부로만 들어오는 5V. 외부 LED +5V와 연결 금지.','+5V_LED':'Q-P4 뒤 입력 노드. F-P1(버퍼)·RA1·RE3·C-P1a·b·RB 전원, Q-P3 S.','+5V_BUF':'F-P1(PTC)을 지난 버퍼 전원. U-P2 14번·C-U2. 데이터 기판이 단락되면 F-P1이 전류를 끊어 AWG22를 지킨다.','+5V_STRIP':'Q-P3 D 뒤 LED 스트립 전원. 좌우 굵은 모선으로 각 줄 양끝 주입.','GND':'Zero와 외부 LED 전원의 공통 기준. LED 전류는 굵은 별도 귀환 모선 사용.','3V3S':'Zero 3V3 출력. 센서 C와 감지 풀업 공급.','3V3M':'10ohm 필터를 지난 MUX 전용 3.3V.','OE_N':'AHCT125의 1/4/10/13번 묶음. R_G를 거쳐 Q-P3 게이트도 구동. LOW일 때 출력 허용 + LED 전원 켜짐.','LED_EN':'Zero GPIO17. HIGH일 때 Q-P2가 OE_N을 LOW로 내림.','ADAPTER_N':'GPIO38. LED 어댑터 있음=LOW.','CAL_N':'GPIO39 내부 풀업. 보정 버튼 누름=LOW.'}

SOURCES=[
('Matrix 보드 내부 회로','https://files.waveshare.com/wiki/ESP32-S3-Matrix/ESP32-S3-Matrix-Sch.pdf'),
('Zero 보드 내부 회로','https://files.waveshare.com/wiki/ESP32-S3-Zero/ESP32-S3-Zero-Sch.pdf'),
('AHCT125 실제 핀 번호','https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf'),
('CD74HC4067','https://www.ti.com/lit/ds/symlink/cd74hc4067.pdf'),
('PT204-6B 센서','https://images.100y.com.tw/pdf_file/23-EVERLIGHT-PT204-6B.pdf'),
('AO3401A','https://www.aosmd.com/sites/default/files/res/datasheets/AO3401A.pdf'),
('MMBT3904','https://www.diodes.com/datasheet/download/MMBT3904.pdf'),
('2N3904 onsemi 핀 배치 예시','https://www.onsemi.com/pdf/datasheet/2n3903-d.pdf')]
