"""Rebuild the local design overview; archived prices retain their research date.

Run from hardware/: python3 work/build_design_overview.py
This updates HTML and evidence tables, without exporting CAD, PDFs or archives.
"""
from pathlib import Path
import json,csv,html,re,sys
from design_products import PRODUCTS
from purchase_comparison import OFFERS,RESEARCH_NOTES

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from work.cube.params import P as CubeParams
OUT=ROOT/'output/pdf/assembly-guide'
PHOTO=json.loads((OUT/'product-images/manifest.json').read_text())
files={p['id']:p.get('file') for p in PHOTO}
for p in PRODUCTS:p['file']=files.get(p['id']) if p['image'] else None
selected=next(p for p in PRODUCTS if p['id']=='strip')
selected['model']='사용자 지정 AliExpress LED 상품'
selected['remaining']='사용자 지정 상품 1005006756436660. 브라우저 보안 정책으로 판매 사진·브랜드·선택 옵션·가격·배송을 확인하지 못했습니다. 아래 비교 후보와 동일 제품으로 취급하지 않습니다.'
P={p['id']:p for p in PRODUCTS}
esc=lambda s:html.escape(str(s),quote=True)

def txt(x,y,text,size=13,color='#203e41',weight=400,anchor='start'):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{esc(text)}</text>'
def node(id,x,y,w=190,h=125,title=None,lines=()):
    p=P[id]
    photo=(f'<image href="{esc(p["file"])}" x="{x+14}" y="{y+42}" width="60" height="64" preserveAspectRatio="xMidYMid meet"/>' if p['file'] else f'<rect x="{x+15}" y="{y+46}" width="53" height="52" rx="5" fill="#f8ecd4"/>'+txt(x+41,y+67,'사진',11,'#8d682c',anchor='middle')+txt(x+41,y+84,'미확인',11,'#8d682c',anchor='middle'))
    return '<a href="#products/'+id+'" data-select="'+id+'"><rect x="'+str(x)+'" y="'+str(y)+'" width="'+str(w)+'" height="'+str(h)+'" rx="9" fill="#fff" stroke="#c7d6cd"/>'+txt(x+13,y+25,title or p['number']+' · '+p['role'],13,weight=750)+photo+''.join(txt(x+82,y+59+i*19,t,11,'#536e62') for i,t in enumerate(lines))+'</a>'
def wire(path,signal=True):
    c='#247994' if signal else '#b94b53'
    return f'<path d="{path}" fill="none" stroke="{c}" stroke-width="2.6" marker-end="url(#'+('signal' if signal else 'power')+')"/>'
def start(title,h):
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 '+str(h)+'" role="img" aria-label="'+esc(title)+'" style="font-family:-apple-system,BlinkMacSystemFont,Apple SD Gothic Neo,sans-serif"><defs><marker id="signal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10Z" fill="#247994"/></marker><marker id="power" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10Z" fill="#b94b53"/></marker></defs>'

cube=start('큐브 실제 제품을 기준으로 묶은 전원·신호 연결',675)
cube+=txt(20,27,'전원과 충전',12,'#7d8981',700)
cube+=node('battery',25,75,lines=['TW602030','3.7V / 300mAh'])
cube+=node('charger',315,75,lines=['SZH-LIP001','B+/B− · OUT+/−'])
cube+=node('matrix',620,75,205,lines=['ESP32-S3-Matrix','8×8 LED 내장'])
cube+=wire('M215 140 H308',False)+txt(265,122,'B+ / B−',11,'#b94b53',anchor='middle')
cube+=txt(410,26,'별도 도크 5V → D2 → IN+/IN−',12,'#b94b53',anchor='middle')+wire('M410 34 V69',False)
cube+=node('perfboard',315,330,190,140,title='C4 · 직접 만드는 A2',lines=['빈 기판에 납땜','Q1~Q4·다이오드','저항·콘덴서'])
cube+=wire('M410 200 V323',False)+txt(424,253,'OUT+/OUT−',12,'#b94b53')
cube+=wire('M505 363 H558 V138 H613',False)+txt(568,228,'5V·G 연결',11,'#b94b53')+txt(568,249,'3V3는 C1에서 분배',10,'#b94b53')
cube+=wire('M720 200 V287 H475 V323')+txt(593,276,'GPIO1·2·4·5·6·7 ↔ A2',11,'#247994',anchor='middle')
cube+=txt(25,370,'GND = 공통 기준선',12,'#657978',700)+txt(25,395,'B−와 보호 출력 OUT−는',11,'#657978')+txt(25,414,'외부에서 임의로 묶지 않음',11,'#657978')
cube+=node('ir',25,540,lines=['TSAL4400','아래로 빛 발사'])+node('contact',315,540,lines=['D2F-01FL-D','COM · NO 사용'])+node('button',620,540,205,lines=['TL1015AF160QG','3.9×2.9×2.0mm','순간 스위치'])
cube+=wire('M345 470 V502 H120 V534')+txt(150,492,'GPIO1 → Q1 구동',11,'#247994')
cube+=wire('M410 534 V477')+txt(400,525,'GPIO2 감지',11,'#247994',anchor='end')
cube+=wire('M722 534 V502 H475 V477')+txt(590,492,'전원 켜기·GPIO7 읽기',11,'#247994')
cube+='</svg>'

pad=start('패드 센서·MUX·Zero·AHCT125·LED와 별도 전원 연결',675)
pad+=txt(25,26,'신호 경로: 센서 → 선택 기판 → 제어기 → 표시등',12,'#7d8981',700)
pad+=node('sensor',25,65,lines=['PT204-6B ×77','11개 × 7행'])+node('mux',315,65,lines=['CD74HC4067 ×7','한 행에 한 모듈'])+node('zero',620,65,205,lines=['ESP32-S3-Zero','USB → PC'])
pad+=wire('M215 130 H308')+txt(266,110,'E → C0~C10',11,'#247994',anchor='middle')
pad+=wire('M505 122 H613')+txt(559,104,'SIG 7개 → ADC',11,'#247994',anchor='middle')
pad+=wire('M620 165 H513')+txt(559,207,'GPIO11~14 → S0~S3',10,'#247994',anchor='middle')
pad+=txt(32,230,'센서 C → 3V3S 공통 / 각 MUX EN·C15 → GND',12,'#657978')
pad+=node('buffer',620,280,205,lines=['SN74AHCT125N','신호 3.3V → 5V','데이터 기판 · DIP-14'])+wire('M722 190 V274')+txt(736,243,'GPIO1·2·41·40',11,'#247994')
pad+=node('strip',315,480,235,155,lines=['選定 옵션 확인 대기','5V · 120개/m','96개 × 4체인','총 384개'])
pad=pad.replace('選定 옵션','선택 옵션')
pad+=wire('M722 405 V454 H488 V474')+txt(710,442,'출력 4개 → 330Ω → DIN',11,'#247994',anchor='end')
pad+=node('power',25,280,lines=['GST60A05-P1J','5V / 6A / 30W'])
pad+='<rect x="25" y="480" width="240" height="155" rx="9" fill="#fff" stroke="#c7d6cd"/>'+txt(38,505,'입력 기판 · Q-P4·Q-P3',13,weight=750)+''.join(txt(38,534+i*22,t,11,'#536e62') for i,t in enumerate(['DC 선 직결 · 잭·퓨즈 없음','Q-P4 역극성 보호 → +5V_LED','Q-P3 차단 → +5V_STRIP','470 µF × 2: +5V_LED–GND']))
pad+=wire('M120 405 V474',False)+txt(133,447,'어댑터 DC 선 직결',11,'#b94b53')
pad+=wire('M265 553 H307',False)+txt(289,536,'+5V_STRIP',9,'#b94b53',anchor='middle')
pad+=wire('M245 480 V349 H613',False)+txt(412,334,'+5V_LED → AHCT 14번',11,'#b94b53',anchor='middle')
pad+=txt(581,508,'공통 GND',12,'#203e41',700)+txt(581,530,'어댑터 − / LED / 버퍼 / Zero',11,'#657978')
pad+=txt(581,565,'PC USB +5V는 LED +5V와 분리',11,'#b94b53')+txt(581,594,'밝기 제한 목표: 합계 4A 이내',11,'#657978')+txt(581,616,'384개 최대 흰색 점등용이 아님',11,'#657978')
pad+='</svg>'
pad=pad.replace('id="signal"','id="pad-signal"').replace('id="power"','id="pad-power"').replace('url(#signal)','url(#pad-signal)').replace('url(#power)','url(#pad-power)')

def cards(device):
    result=[]
    for p in sorted((p for p in PRODUCTS if p['device']==device),key=lambda p:p['number']):
        image=f'<img loading="lazy" src="{esc(p["file"])}" alt="{esc(p["model"])} 상품 사진">' if p['file'] else '<span class="pending-icon">선정 사진<br>확인 대기</span>'
        kind='계열/패키지 대표 사진' if '대표 사진' in p['credit'] else '빈 기판 재료 사진' if p['id']=='perfboard' else '상품 사진' if p['file'] else 'AliExpress 사용자 링크' if 'aliexpress' in p['url'] else '판매 페이지 링크'
        result.append(f'<button type="button" class="photo-card" data-select="{p["id"]}">{image}<span><b>{esc(p["number"])} · {esc(p["role"])}</b>{esc(p["model"])}<small>{kind} · 구매처 비교 ↓</small></span></button>')
    return ''.join(result)

def cube_review():
    """Nominal dimensions are diagnostics, not a measured fit certificate."""
    small, large = CubeParams(L=35.0), CubeParams(L=40.0)
    rows = [
        ('내부 폭', small.inner, large.inner),
        ('A2 앞쪽 통로', small.a2_y0-small.WALL, large.a2_y0-large.WALL),
        ('배터리 위→A1 아래 실제 빈 높이(모델)', small.z_a1_0-small.z_bat1, large.z_a1_0-large.z_bat1),
        ('배선 높이 1mm 예약 뒤 남는 높이(모델)', small.slack, large.slack),
    ]
    table = ''.join(f'<tr><td>{esc(name)}</td><td>{a:.2f} mm</td><td>{b:.2f} mm</td></tr>' for name,a,b in rows)
    return '''<section id="cube-review" style="margin:20px 18px;padding:20px;border:1px solid #d6dfd9;border-radius:9px;background:#fff">
<h3>2026-10-11 설계 대조 · 제작 전에 확인할 것</h3>
<p><b>회로 연결:</b> A1의 9개 외부 핀과 A2 부품별 연결 넷은 회로 원본과 일치합니다. 도면의 5V 패드는 승압 5V가 아니라 Q2를 지난 배터리 전압입니다. A2 자체 배선은 아래의 현재 실장표·배선표를 따릅니다.</p>
<p><b>창과 배선:</b> 투명 아크릴 창과 검정 8×8 칸막이를 사용합니다. A1↔A2는 AWG26 전원 2가닥 + AWG30 신호 7가닥이며 왼쪽 통로로, SW2 2가닥은 오른쪽 통로로 나눕니다. 아래 연결도는 21가닥(J-BAT 2가닥 포함)이며 A2 내부 점퍼와 선 굽힘까지 보여 주는 수납 도면은 아닙니다.</p>
<p>AWG는 도체 굵기입니다. 구매 전 피복 포함 외경을 확인합니다. A2 모듈 밑 교차 4곳은 외경 ≤0.6mm 또는 한쪽 아랫면 경로가 필요합니다. GND (10,1)→(11,3)은 문서대로 (10,2)를 경유해야 하며, 기존 CSV의 직선은 아직 갱신 전입니다.</p>
<p><b>A2 내부 점퍼 1차 검증:</b> 실제 제작 가이드 47~84단계의 38개 점퍼는 A2 21개 넷 연결성을 만족합니다. 다만 52·56단계는 다른 넷 패드 중심을 지나고, 54·79·84단계는 기존 모델의 윗면 부품 몸체 영역을 지납니다. 교차는 5곳(기존 U1 영역 안 4곳)입니다. 전선 외경만 줄이는 것으로 합격을 확정할 수 없으며 우회 경로·납땜 높이·실제 모듈 아래 공간을 검증해야 합니다. <a href="A2_배선검증.html">위치별 검증표와 외경별 높이 계산</a></p>
<div style="overflow-x:auto"><table class="offers"><thead><tr><th>현재 CAD의 가정값 기준</th><th>35mm</th><th>40mm</th></tr></thead><tbody>''' + table + '''</tbody></table></div>
<p><b>이 숫자로 수납을 확정할 수 없습니다.</b> 현재 CAD는 CHG_H=3.6mm, BAT_W=25mm, A1_H=9.5mm 가정입니다. 제작 문서의 충전부 적층 목표는 5.35mm, 셀 폭은 20mm이며 A1 높이는 실측 전입니다. S1 위치·플런저·트레이 벽·버튼 틈 등 ME-1a 변경도 미반영(H4)입니다. 아크릴 실두께(H16), 전선 묶음·굽힘·커넥터는 위 계산에 실측 반영되지 않았습니다.</p>
<p><b>35/40 결정:</b> CT-1M에서 실제 A1·충전 모듈·셀·결합 커넥터를 측정하고 CAD를 갱신합니다. 35mm에서 실패하고 40mm에서 통과하면 40mm로 제작합니다. CT-13b에서는 배터리 위 무부하 여유 ≥0.6mm, 전선 눌림 없음, 손으로 자연스럽게 닫히는 덮개를 확인합니다. 배터리 위에 남는 전선을 눌러 넣지 않습니다.</p>
<p><b>부품명 대조(H15):</b> 구매 기준 Q3·Q4는 onsemi MMBT3904LT1G이며 이전 회로 원본에는 Diodes MMBT3904-7-F가 남아 있습니다. 비교 사진·상품 기록을 수령품의 제조사와 혼동하지 말고 제조사 핀 배치를 대조합니다. 충전 전류와 Matrix 배터리 직결 동작은 별도 시험 대상입니다.</p>
<p><a href="../../../../docs/01-하드웨어/01-큐브.md">현재 큐브 제작 기준</a> · <a href="../../../../docs/01-하드웨어/05-제작-시험-실측값.md">실측·시험표</a> · <a href="https://github.com/CubeSpace-Inha/CubeSpace-MVP/blob/main/docs/00-공통/03-미정-결정.md">미정 결정</a> · <a href="../../cube-design/CUBE_SPACE_큐브_배선도_RevE.html">사진 배선도</a> · <a href="../../cube-design/A2_실장표.csv">A2 실장표</a> · <a href="../../cube-design/A2_배선표.csv">A2 배선표(경로 주의)</a></p>
</section>'''

vendors=sorted({o['vendor'] for o in OFFERS})
data=dict(products=PRODUCTS,offers=OFFERS,notes=RESEARCH_NOTES,checked='2026-09-22',design_reviewed='2026-10-11')
template=(ROOT/'work/product_design_template.html').read_text()
# 2026-09-29: pad fuse/jack removed, DC lead soldered to the input board (Q-P4 → +5V_LED → Q-P3 → +5V_STRIP).
for a,b in [('전력은 어댑터 → 퓨즈 → LED로 갑니다.','전력은 어댑터 DC 선 → 입력 기판(Q-P4 → +5V_LED → Q-P3 → +5V_STRIP) → LED로 갑니다.'),('<small>P7 홀더와 P8 퓨즈는 DC +선 중간.</small>','<small>DC 선은 잭·퓨즈 없이 입력 기판에 직결.</small>'),('예: 센서, TP4056, 퓨즈','예: 센서, TP4056, 어댑터'),('<b>77개 필요 / 100개 구매 기준 비교(예비 23개)</b>','<b>77개 필요 / 100개 기준 비교(예비 23개, 재계산 전 · 최종 엑셀 구매 125개)</b>'),('<span style="flex:none;width:42px;text-align:center">P5</span>',"<span style=\"flex:none;width:42px;text-align:center\">'+esc(p.number)+'</span>")]:template=template.replace(a,b)
for k,v in dict(CUBE_MAP=cube,PAD_MAP=pad,CUBE_REVIEW=cube_review(),CUBE_PHOTOS=cards('cube'),PAD_PHOTOS=cards('pad'),PRODUCT_COUNT=sum(p['device']!='comparison' for p in PRODUCTS),PHOTO_COUNT=sum(bool(p['file']) and p['device']!='comparison' for p in PRODUCTS),VENDOR_COUNT=len(vendors),OFFER_COUNT=len(OFFERS),RESEARCH_NOTES=''.join(f'<li>{esc(n)}</li>' for n in RESEARCH_NOTES),DATA=json.dumps(data,ensure_ascii=False).replace('</',r'<\/')).items():template=template.replace('__'+k+'__',str(v))
assert not re.search(r'__[A-Z_]+__',template)
page=OUT/'DESIGN_전체설계.html'
page.write_text(template)
(OUT/'제품_확인_근거.json').write_text(json.dumps(PRODUCTS,ensure_ascii=False,indent=2))
(OUT/'구매처_확장비교.json').write_text(json.dumps(dict(checked='2026-09-22',vendors=vendors,offers=OFFERS,notes=RESEARCH_NOTES),ensure_ascii=False,indent=2))
fields={'id':'항목','product':'부품ID','vendor':'구매처','channel':'구매처 유형','model':'주문 모델','match':'설계 기준과 비교','price':'관찰 가격','unit':'주문 단위','shipping':'한국 배송·납기','evidence':'확인 수준','availability':'구매 상태','note':'비교·미확인 사항','checked':'조사일','url':'상품 링크'}
with (OUT/'구매처_확장비교.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(fields.values()));w.writeheader()
    for o in OFFERS:w.writerow({v:o[k] for k,v in fields.items()})
md=['# CUBE SPACE 구매처 확장 비교','',f'조사일 2026-09-22 · {len(vendors)}개 구매 채널 · {len(OFFERS)}개 상품 링크/후보 · 주요 부품 18개군','', '설계·사진과 같이 보려면 [전체 설계 페이지](DESIGN_전체설계.html#products)를 여세요.','', '구매 채널: '+', '.join(vendors),'']
md+=['- '+n for n in RESEARCH_NOTES]
for p in (p for p in PRODUCTS if p['device']!='comparison'):
    md+=['',f'## {p["number"]} · {p["role"]} — {p["model"]}','',f'기준: {p["spec"]} / {p["quantity"]}','', '| 구매처 | 주문 모델·판정 | 관찰 가격·주문 단위 | 배송·확인 수준 | 비교 |','|---|---|---|---|---|']
    for o in OFFERS:
        if o['product']==p['id']:
            vals=[f'[{o["vendor"]}]({o["url"]})',o['model']+' / '+o['match'],o['price']+' / '+o['unit'],o['shipping']+' / '+o['evidence'],o['note']]
            md+=['| '+' | '.join(v.replace('|','/') for v in vals)+' |']
(OUT/'구매처_확장비교.md').write_text('\n'.join(md)+'\n')

# Add a product-grounded photo panel without regenerating any circuit drawing/PDF.
for prefix,device in [('CUBE','cube'),('PAD','pad')]:
    path=OUT/'circuits'/f'{prefix}_전체회로.html'
    s=path.read_text()
    s=s.replace('href="../부품_구매와_규격.csv" download', 'href="../../../../../docs/01-하드웨어/04-부품-주문.md"')
    s=s.replace('href="../../../../../docs/01-하드웨어/01-큐브.md">현재 제작 문서 ↗', 'href="../START_조립가이드.html">단계별 제작 과정 ↗')
    s=s.replace('실제 사진과 구멍 위치로 보는 조립 가이드 ↗', '단계별 제작 과정 ↗')
    s=s.replace('최종 부품 수납·퓨즈 적합성 확인', '최종 부품 수납·배선 확인')
    s=re.sub(r'<!-- DESIGN-REVIEW START -->.*?<!-- DESIGN-REVIEW END -->', '', s, flags=re.S)
    if prefix=='CUBE':
        note='<div class="notice"><b>2026-10-11 설계 대조:</b> 창은 투명 아크릴로 변경했습니다. 35mm 수납은 기존 CAD 가정값 기준이며 아크릴 실두께·배선·커넥터·ME-1a 치수 반영과 실측이 남아 있습니다. 구매 기준 MMBT3904LT1G와 이 회로의 MMBT3904-7-F 부품명 차이는 H15에서 대조합니다. <a href="../DESIGN_전체설계.html#cube-review">변경 내용·35/40 판정 조건</a></div>'
    else:
        note='<div class="notice"><b>2026-10-11 설계 대조:</b> 상판은 투명 아크릴 5T로 변경했습니다. 실제 상판을 넣고 T1·T6·T11 광학·LED 표시 시험을 확인합니다. <a href="../DESIGN_전체설계.html#pad">현재 패드 구조</a></div>'
    s=s.replace('<main>', '<main><!-- DESIGN-REVIEW START -->'+note+'<!-- DESIGN-REVIEW END -->', 1)
    s=re.sub(r'<!-- PRODUCT-PHOTOS START -->.*?<!-- PRODUCT-PHOTOS END -->','',s,flags=re.S)
    panel='<section style="margin:22px 0;padding:20px;border:1px solid #d2dfdc;border-radius:9px;background:white"><h2 style="margin:0 0 6px;font-size:20px">이 회로에 들어가는 실제 제품</h2><p style="font-size:12px;color:#657a80">사진을 누르면 같은 부품의 국내·해외 구매처 비교로 이동합니다. 그림 속 기능 단자와 사진 속 물리적 위치는 다를 수 있습니다. 패키지 대표 사진은 모델 각인을 보증하지 않습니다.</p><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px">'
    for p in PRODUCTS:
        if p['device']!=device:continue
        im=f'<img src="../{esc(p["file"])}" loading="lazy" alt="{esc(p["model"])}" style="width:70px;height:70px;object-fit:contain">' if p['file'] else '<span style="width:70px;font-size:11px;color:#8d682c">사진<br>확인 대기</span>'
        panel+=f'<a href="../DESIGN_전체설계.html#products/{p["id"]}" style="display:flex;align-items:center;gap:10px;border:1px solid #d2dfdc;padding:10px;border-radius:5px;text-decoration:none">{im}<span style="font-size:12px"><b>{esc(p["number"])} {esc(p["role"])}</b><br>{esc(p["model"])}</span></a>'
    panel+='</div></section>'
    s=s.replace('<div class="notes">','<!-- PRODUCT-PHOTOS START -->'+panel+'<!-- PRODUCT-PHOTOS END --><div class="notes">',1)
    path.write_text(s)
print(json.dumps(dict(page=str(page),vendors=len(vendors),offers=len(OFFERS),products=sum(p['device']!='comparison' for p in PRODUCTS),photos=sum(bool(p['file']) and p['device']!='comparison' for p in PRODUCTS),design_reviewed='2026-10-11'),ensure_ascii=False))
