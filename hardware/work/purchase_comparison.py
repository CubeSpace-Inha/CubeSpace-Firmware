"""Curated public product evidence. No checkout, stock reservation or live quote.

checked is our research date, not the crawl date or a price guarantee.
"""
from design_products import PRODUCTS

OFFERS=[]
def offer(product,vendor,channel,model,url,match='동일 모델',price='가격 미확인',unit='주문 단위 재확인',shipping='한국 배송비·납기 재확인',evidence='화면 확인',note='',availability='판매 페이지 확인'):
    OFFERS.append(dict(product=product,vendor=vendor,channel=channel,model=model,url=url,match=match,price=price,unit=unit,shipping=shipping,evidence=evidence,note=note,availability=availability,checked='2026-09-22'))

# Already reviewed product pages and their corresponding, attributed photographs.
for p in (p for p in PRODUCTS if p['id'] != 'perfboard'):
    url=p['url']
    vendor=next((v for domain,v in [('waveshare.com','Waveshare'),('devicemart.co.kr','디바이스마트'),('icfactory.co.kr','아이씨팩토리'),('icbanq.com','IC뱅큐'),('digikey.','DigiKey'),('lcsc.com','LCSC'),('bestlightingbuy.com','BestLightingBuy'),('aliexpress.com','AliExpress')] if domain in url),'미분류')
    channel='국내 전문몰' if vendor in ['디바이스마트','아이씨팩토리','IC뱅큐'] else '제조사 공식몰' if vendor=='Waveshare' else '마켓플레이스' if vendor=='AliExpress' else '해외 전문몰'
    match='미확인' if p['id']=='strip' else '다른 규격' if p['id']=='strip-comparison' else '제작 재료' if p['id']=='perfboard-comparison' else '조건부 후보' if p['candidate'] or p['id']=='schottky' else '동일 모델'
    offer('strip' if p['id']=='strip-comparison' else 'perfboard' if p['id']=='perfboard-comparison' else p['id'],vendor,channel,p['model'],url,match=match,note=p['remaining'],evidence='접속 차단' if p['id']=='strip' else '화면 확인')

def update(product,vendor,**fields):
    next(o for o in OFFERS if o['product']==product and o['vendor']==vendor).update(fields)

update('matrix','Waveshare',price='USD 8.99 / 1개 · 4개 이상 USD 8.31/개',unit='1개부터',shipping='해외 직구 · 배송비·세금 별도 확인',note='SKU 27119. ESP32-S3-RGB-Matrix(HUB75 보드)와 다릅니다. 큐브 6개분은 상품가 USD 49.86 계산값.')
update('zero','Waveshare',unit='1개 · SKU 25081',note='핀헤더 없는 ESP32-S3-Zero. Zero-M 및 N8R8 버전은 구분해야 합니다.')
update('battery','디바이스마트',price='₩3,300 / 부가세 포함 ₩3,630',unit='1개',shipping='준비 3~4일 표시 · 배송 별도',note='TW602030 300mAh. 6개 상품가 ₩21,780(부가세 포함). 팩 두께·커넥터 극성·허용 충전 전류 미확정.')
update('charger','디바이스마트',price='₩980 / 부가세 포함 ₩1,078',unit='1개',note='SZH-LIP001 USB-C 보호형. 6개 상품가 ₩6,468(부가세 포함). 판매자 고지상 IC·리비전 변경 가능. 기본 1A를 300mAh 배터리에 그대로 적용하지 않습니다.')
update('perfboard','아이씨팩토리',price='₩550 표시 / 세금 구분 재확인',unit='50×70mm 한 장',note='ICF1963, 1.6mm 양면 FR4, 2.54mm 피치. A2 완성품이 아니라 절단·배선할 재료 후보. 최종 엑셀 A2는 디바이스마트 VLT-PCB008 60×80mm 원판입니다. 패드 제어 기판 81.0×25.4mm 조각(PCB-0812S 80×120에서 절단)용으로는 폭이 부족합니다.')
update('contact','DigiKey',price='₩4,254.90/개(10개 구간) · 10개 ₩42,549',unit='10개 · SW1145-ND 한 로트 한 줄')
update('button','DigiKey',price='₩600.60/개(10개 구간) · 10개 ₩6,006',unit='10개',note='E-Switch TL1015AF160QG. 가격은 최종 엑셀 기준이며 원화 단가는 결제 화면에서 다시 확인합니다.')
update('mux','IC뱅큐',price='₩4,600 / 부가세 포함 ₩5,060',unit='1개 · 패드 필요 7개',note='P007324744. 7개 상품가 ₩35,420(부가세 포함). 모듈의 외형·높이·헤더는 미확정.')
update('strip','BestLightingBuy',price='120/m 선택 시 USD 24.45/1m 계산값',unit='1m 릴 · 90/120/200개/m 옵션',note='BLB10327. 5V·120/m는 같지만 폭 4mm·IP20으로 기존 5mm·IP30과 다릅니다. 기본 USD 19.50 + 120/m 옵션 USD 4.95. 구매 선정 제외.',shipping='한국 배송 여부·배송비 미확인')
update('strip','AliExpress',model='사용자 지정 상품 1005006756436660',availability='사진·옵션 확인 대기',note='필요 옵션 5V·폭 5mm·120개/m·IP30. 링크만으로 선택 SKU·브랜드·길이를 확정할 수 없습니다. 384개는 120/m 기준 3.2m로 5m 롤 1개면 됩니다(남는 약 1.8m는 여분).',shipping='한국 배송·재고·총액 미확인')
update('schottky','디바이스마트',price='₩40 / 부가세 포함 ₩44',unit='최소 10개 표시',note='1N5819 40V 1A DO-41. Any Vendor 상품이므로 제조사가 지정된 동일품으로 취급하지 않습니다.')

# Additional domestic ordering routes first. Korean storefront ≠ Korean stock.
offer('sensor','디바이스마트','국내 전문몰','EVERLIGHT PT204-6B · 상품 15986151','https://www.devicemart.co.kr/goods/view?no=15986151',price='₩120 / 부가세 포함 ₩132 (300개 미만)',unit='기본 입력 10개 · 배수는 주문 전 확인',shipping='해외 구매대행 · 준비 약 2주 표시',note='EVERLIGHT와 PT204-6B 표기 확인. 취소·반품 제한 고지. 100개를 주문할 수 있다면 상품가 ₩13,200(부가세 포함) 계산값(재계산 전 · 최종 엑셀 구매 125개). 수광 등급은 미표기.')
offer('sensor','IC뱅큐','국내 전문몰','PT204-6B · P011775841','https://www.icbanq.com/P011775841',evidence='검색색인만 확인',note='해당 모델 판매 목록은 검색되나 현재 상세 화면이 비어 가격·제조사·주문 조건을 확인하지 못했습니다.',match='미확인',availability='본문 재확인 필요')
offer('mux','디바이스마트','국내 전문몰','Voltly VLT-VC075 · CD74HC4067 모듈','https://www.devicemart.co.kr/goods/view?no=15960457',match='조건부 후보',price='₩2,200 / 부가세 포함 ₩2,420',unit='1개 · 필요 7개',shipping='준비 3~4일 표시',evidence='웹문서 확인',note='7개 상품가 ₩16,940 계산값. IC뱅큐 모듈과 같은 기판이라고 확정할 수 없습니다. 실제 치수·핀 순서·헤더 비교 후 적용.')
offer('mux','디바이스마트','국내 전문몰','SparkFun BOB-09056','https://www.devicemart.co.kr/goods/view?no=1247665',match='조건부 후보',price='₩11,400 / 부가세 포함 ₩12,540',unit='1개 · 필요 7개',shipping='해외 발주 · 준비 약 1주 표시',evidence='웹문서 확인',note='7개 상품가 ₩87,780 계산값. SparkFun 공식 회로 자료가 있는 별도 보드. 기존 모듈과 기판 크기·배치가 동일하다는 뜻은 아닙니다.')
offer('charger','에듀이노','국내 전문몰','D-110 · TP4056 마이크로 5핀','https://eduino.kr/skin-skin243/product/detail.html?cate_no=51&display_group=1&product_no=1541',match='다른 규격',price='₩550 표시 / 세금 구분 재확인',unit='모듈 1개',shipping='국내배송 표시',evidence='웹문서 확인',note='현재 USB-C 모듈과 커넥터가 다릅니다. 보호회로·OUT 단자·외형·실제 IC를 확인해야 하므로 자동 대체하지 않습니다.')
offer('charger','엘레파츠','국내 전문몰','TECH PUBLIC TP4056 · ESOP-8 IC','https://eleparts.co.kr/goods/view?no=12367339',match='대체 불가',unit='최소 5개 표시',evidence='검색색인만 확인',note='충전 기판이 아닌 IC 단품입니다. 싸게 보이더라도 SZH-LIP001 완성 모듈 대신 주문하면 안 됩니다.')
offer('buffer','IC뱅큐','국내 전문몰','TI SN74AHCT125N · P001660152','https://www.icbanq.com/P001660152',price='₩1,660 / 부가세 포함 ₩1,826',unit='최소 1개',shipping='element14 대리 주문 · 해외 4~6일 표시',evidence='웹문서 확인',note='DIP-14, AHCT. IC 단품입니다. SN74HC125 또는 SOIC 패키지와 구분합니다.')
offer('zero','쿠팡','마켓플레이스','티앤디시스템 · ESP32S3 ZERO 납땜완료','https://www.coupang.com/vp/products/9296776202?sourceType=SDP_ALSO_VIEWED&vendorItemId=94532702310',match='다른 규격',price='₩12,600 검색 표시',unit='구성·수량 재확인',shipping='판매자별 한국 배송 조건 재확인',evidence='검색색인만 확인',note='4MB/2MB이지만 납땜완료 헤더 버전. Waveshare SKU 25081 동일품은 확인되지 않았습니다.')
offer('zero','11번가','마켓플레이스','알티피아 ESP32-S3-Zero 목록','https://www.11st.co.kr/products/9007539601',match='미확인',evidence='검색색인만 확인',note='상품 목록 확인에 그쳤습니다. 제조사·헤더·메모리·판매자별 배송과 가격 재확인 후 비교 가능합니다.',availability='본문 재확인 필요')

# Same manufacturer part number, independent global distributors.
offer('sensor','LCSC','해외 전문몰','EVERLIGHT PT204-6B · C5133 · J grade','https://www.lcsc.com/product-detail/Phototransistors_Everlight-Elec-PT204-6B_C5133.html',price='USD 0.0536/개(10+) · USD 0.0424/개(100+)',unit='최소 10개 · 10개 배수',evidence='웹문서 확인',note='77개 필요 → 예비를 더해 100개 기준 상품가 USD 4.24 계산(재계산 전 · 최종 엑셀 구매 125개). 배송·세금 제외. J 수광 등급 명시; 다른 판매처도 등급을 맞추면 비교가 정확해집니다.')
offer('sensor','Mouser','해외 전문몰','EVERLIGHT PT204-6B · 638-T204-6B','https://www.mouser.com/en/ProductDetail/Everlight/PT204-6B?qs=8cKuZ6Ok2lYPtw9IrupSnQ%3D%3D',price='USD 0.116/개(3,000개)',unit='최소 3,000개 · 1,000개 배수',evidence='웹문서 확인',availability='비재고 주문 표시',note='모델은 맞지만 77개 제작용 소량 구매에는 부적합. 최소 주문 상품가 USD 348. 낮은 개당 가격만 보고 비교하지 않습니다.')
offer('sensor','TME','해외 전문몰','EVERLIGHT PT204-6B','https://www.tme.com/us/en-us/details/pt204-6b/phototransistors/everlight/',price='USD 0.32/개(1+) · USD 0.15/개(100+)',unit='최소 1개 · 1개 배수',shipping='미국 지역 페이지 가격 · 한국 조건 재확인',evidence='웹문서 확인',note='100개(77개 + 예비 23개) 상품가 USD 15.00 계산값(재계산 전 · 최종 엑셀 구매 125개). 미국 지역의 세금 표시를 한국 도착 총액으로 해석하면 안 됩니다.')
offer('buffer','Mouser','해외 전문몰','TI SN74AHCT125N · 595-SN74AHCT125N','https://www.mouser.kr/ko/ProductDetail/Texas-Instruments/SN74AHCT125N?qs=1wQRf3HkBjyxwrHMwAiMfw%3D%3D',price='₩1,482/개(1+) 표시 · 세금 별도 확인',unit='최소 1개 · 1개 배수',evidence='검색색인만 확인',note='정확한 AHCT125N DIP 패키지. 페이지의 즉시 출하 수량과 생산 리드타임은 별개입니다.')
offer('buffer','element14','해외 전문몰','TI SN74AHCT125N · 3119387','https://my.element14.com/texas-instruments/sn74ahct125n/logic-bus-buffer-tri-st-qd-14dip/dp/3119387',evidence='검색색인만 확인',shipping='말레이시아 지역 페이지 · 한국 주문 경로 재확인',note='DIP-14 모델 일치. IC뱅큐의 element14 대리 주문과 공급원이 겹칠 수 있어 독립 재고로 합산하지 않습니다.')
offer('ir','Mouser','해외 전문몰','Vishay TSAL4400 · 782-TSAL4400','https://www.mouser.co.uk/ProductDetail/Vishay-Semiconductors/TSAL4400?qs=%2Fjqivxn91cf0ArhCI3s%2FUg%3D%3D',price='GBP 0.361/개(1+) · GBP 0.244/개(10+)',unit='최소 1개',shipping='영국 지역 가격 · 한국 주문 통화/세금 재확인',evidence='검색색인만 확인',note='940nm·3mm 발광 LED. PT204 수광 센서와 역할이 다릅니다.')
offer('power','element14','해외 전문몰','MEAN WELL GST60A05-P1J · 2815910','https://kr.element14.com/mean-well/gst60a05-p1j/adaptor-ac-dc-5v-6a/dp/2815910',price='₩28,745/개(1+) 표시 · 부가세 재확인',unit='최소 1개',shipping='한국 주문 페이지 · 영국 재고 3~4영업일 표시',evidence='웹문서 확인',note='5V 6A 30W · DC 5.5/2.1mm 센터 플러스. AC 전원 코드는 별매. 20주 생산 리드타임을 재고 배송일로 해석하지 않습니다.')
offer('power','TME','해외 전문몰','MEAN WELL GST60A05-P1J','https://www.tme.com/kr/ko/details/gst60a05-p1j/deseukeutab-jeonweon-gonggeub-jangci/mean-well/',price='USD 18.61/개(1+) 표시',unit='1개',shipping='한국 페이지 · 배송비/수입 세금 별도 확인',evidence='검색색인만 확인',note='5V 6A, 5.5/2.1mm, AC 코드 미포함. 모델명의 05와 P1J가 모두 같아야 합니다.')
offer('pmos','LCSC','해외 전문몰','AOS AO3401A · C15127','https://www.lcsc.com/product-detail/MOSFET_Alpha-Omega-Semicon-AO3401A_C15127.html',evidence='웹문서 확인',note='AOS 제조사·AO3401A·SOT-23 일치. 같은 이름의 다른 제조사 상품과 구분합니다.')
offer('pmos','LCSC','해외 전문몰','YONGYUTAI AO3401A · C49396278','https://www.lcsc.com/product-detail/mosfets_yongyutai-ao3401a_C49396278.html',match='조건부 후보',evidence='검색색인만 확인',note='명칭이 같아도 제조사가 다릅니다. 기존 AOS 데이터시트의 저전압 구동 특성·핀 정보를 그대로 적용하지 않습니다.')
offer('npn','Mouser','해외 전문몰','Diodes MMBT3904-7-F','https://www.mouser.kr/ko/ProductDetail/Diodes-Incorporated/MMBT3904-7-F?qs=7F%2FY8wl6X3H3eL7tHVWSBQ%3D%3D',price='₩228/개(1+) · ₩124.6/개(10+) 검색 표시',unit='컷테이프 최소 1개',evidence='검색색인만 확인',note='정확한 제조사·SOT-23-3 일치. 6큐브+패드 필요 수량은 14개. MouseReel 추가 작업비와 구분합니다.')
offer('signaldiode','LCSC','해외 전문몰','Diodes 1N4148W-7-F · C83528','https://www.lcsc.com/product-detail/C83528.html',price='USD 0.0281/개(20+) 검색 표시',unit='최소 20개 · 20개 배수 표시',evidence='검색색인만 확인',note='6큐브에 24개 필요 → 표시 단위 기준 40개 주문. SOD-123. 판매 단위는 과거 50개 자료와 달라 주문 직전 재확인합니다.')
offer('mux','SparkFun','제조사 공식몰','BOB-09056 · CD74HC4067 Breakout','https://www.sparkfun.com/sparkfun-analog-digital-mux-breakout-cd74hc4067.html',match='조건부 후보',price='USD 6.50/개 표시',unit='1개 · 7개 상품가 USD 45.50 계산',evidence='웹문서 확인',note='공식 회로·PCB 자료가 있는 별도 보드 후보. 기존 IC뱅큐 모듈의 그림을 그대로 이 제품 배선도에 쓰지 않습니다.')
offer('matrix','SAMM Market','해외 전문몰','Waveshare 27119 · MP04251','https://market.samm.com/esp32-s3-matrix-8x8-gelistirme-karti',price='TRY 709.63/개 · 현지 VAT 포함 표시',unit='1개',shipping='튀르키예 판매처 · 한국 직배송 미확인',evidence='웹문서 확인',note='Waveshare 제조사 코드 27119 일치. 현지 무료배송 조건을 한국 배송에 적용하지 않습니다.')
offer('matrix','Makerklang','해외 전문몰','Waveshare ESP32-S3-Matrix','https://makerklang.shop/products/waveshare-esp32-s3-matrix-entwicklungsboard-mit-8x8-rgb-led-matrix-und-qmi8658c-/',match='미확인',shipping='독일 판매처 · 한국 직배송 미확인',evidence='검색색인만 확인',note='동일 제품명 검색되지만 본문 접근 실패. 가격·재고·옵션 확인 전에는 주문 후보로 확정하지 않습니다.',availability='본문 재확인 필요')
offer('zero','Amazon','마켓플레이스','Waveshare ESP32-S3-Zero · B0CHYHGYRH','https://www.amazon.com/dp/B0CHYHGYRH',price='₩15,793/개 표시',unit='핀헤더 없는 보드 1개',shipping='한국 배송 ₩10,867 표시 · 조건부 무료배송 별도',note='4MB Flash/2MB PSRAM, 헤더 없음 확인. 판매 Bo lin / 배송 Amazon. 단품+표시 배송비는 ₩26,660 계산값; 최종 결제액 보장 아님.',availability='재고 있음 화면 확인')
offer('zero','Amazon','마켓플레이스','XYGStudy ESP32-S3-Zero · B0CN8KMKHJ','https://www.amazon.com/Development-Bluetooth-ESP32-S3FH4R2-XYGStudy-ESP32-S3-Zero/dp/B0CN8KMKHJ',match='조건부 후보',unit='보드 1개',note='4MB/2MB 표기지만 브랜드가 XYGStudy. 현재 구매 불가, 재입고 날짜 미정 화면 확인.',availability='현재 구매 불가')

# Additional current-page checks completed after the initial comparison.
next(o for o in OFFERS if '15960457' in o['url']).update(evidence='화면 확인')
next(o for o in OFFERS if 'product_no=1541' in o['url']).update(evidence='화면 확인')
next(o for o in OFFERS if o['vendor']=='LCSC' and o['product']=='signaldiode').update(evidence='웹문서 확인')
for o in OFFERS:
    if 'no=1247665' in o['url']:
        o['evidence']='검색색인만 확인'

# Ordering prioritises domestic storefronts; unknown or unsuitable items stay visible.
CHANNEL_ORDER={'국내 전문몰':0,'제조사 공식몰':1,'해외 전문몰':2,'마켓플레이스':3}
OFFERS.sort(key=lambda o:(CHANNEL_ORDER[o['channel']],o['vendor'],o['product']))
for i,o in enumerate(OFFERS,1): o['id']=f'O{i:02d}'

RESEARCH_NOTES=[
 '동일 모델은 판매 페이지의 제조사·부품 번호·패키지 일치를 뜻합니다. 진품 판정이나 최종 조립 검증을 뜻하지 않습니다.',
 '화면 확인은 브라우저에서 읽은 상품 화면, 웹문서 확인은 가져온 판매 본문, 검색색인만 확인은 검색에 남은 목록입니다. 웹문서·색인은 과거 수집본일 수 있습니다.',
 '가격은 관찰값입니다. 통화가 다른 가격을 임의 환산하거나 배송·세금이 빠진 값을 최저가로 확정하지 않았습니다. 계산값은 명시된 단가에 수량을 곱한 상품 소계입니다.',
 'AliExpress는 이 환경의 브라우저 보안 정책으로 열람이 차단됐습니다. 사용자 링크는 유지하며 사진·선택 옵션·수량·가격은 미확인입니다.',
 'Amazon에서 Zero는 직접 확인했습니다. Matrix는 검색한 결과에서 정확한 동일 모델을 찾지 못했습니다. 쿠팡·11번가·Makerklang은 목록과 현재 구매 가능 여부를 구분했습니다.',
 '배터리 TW602030과 초소형 버튼은 검증된 복수 판매처를 확보하지 못했습니다. 602030이라는 이름만 같은 배터리를 자동 대체하지 않습니다.',
 '이 비교는 2026-09-22 조사 기록이며 발주서가 아닙니다. 구매 비교는 최종 엑셀 업체별 주문 시트로 대신합니다. 품번·수량·주문은 그 시트를 따릅니다.'
]
