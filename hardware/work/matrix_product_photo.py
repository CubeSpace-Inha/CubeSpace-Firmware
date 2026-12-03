"""Manufacturer photo plates shared by the assembly and cube drawing PDFs."""
from pathlib import Path
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parent.parent
PHOTO = ROOT / 'output/pdf/assembly-guide/product-images/matrix.webp'
PRODUCT_URL = 'https://www.waveshare.com/esp32-s3-matrix.htm'
DOCS_URL = 'https://docs.waveshare.com/ESP32-S3-Matrix'


def fonts():
    for name, suffix in [('MatrixKR', 'Medium'), ('MatrixKB', 'Bold')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            path = next((Path.home() / 'Library/Fonts').glob('*' + suffix + '.ttf'))
            pdfmetrics.registerFont(TTFont(name, str(path)))


def label(c, x, y, text, size=12, bold=False, color='#203e41'):
    c.setFillColor(color)
    c.setFont('MatrixKB' if bold else 'MatrixKR', size)
    c.drawString(x, y, text)


def guide_photo(c):
    """Fit the existing empty area below the text on the cube-parts step."""
    fonts()
    c.saveState()
    c.setStrokeColor('#d6dfd9')
    c.line(900, 412, 1275, 412)
    label(c, 900, 395, 'A1 실제 제품 · 같은 기판의 앞·뒷면', 13, True)
    im = Image.open(PHOTO)
    c.drawImage(ImageReader(im), 900, 198, 365, 365 * im.height / im.width)
    label(c, 900, 179, '왼쪽 LED 면 → 위쪽 창 / 오른쪽 부품 면 → 배터리 쪽', 11)
    label(c, 900, 162, '사진의 1~8은 제조사 설명 번호이며 GPIO 번호가 아닙니다.', 10)
    label(c, 900, 145, '사진 출처: Waveshare ESP32-S3-Matrix 공식 문서 ↗', 10, color='#1b6959')
    c.linkURL(DOCS_URL, (900, 141, 1275, 156), relative=0)
    c.restoreState()


def design_photo_page(c, width, height):
    """A separate product-reference sheet preserves all five engineering drawings."""
    fonts()
    c.saveState()
    c.setFillColor('#ffffff')
    c.rect(0, 0, width, height, fill=1, stroke=0)
    left = 36
    label(c, left, height-35, 'P01 | A1 실제 제품 사진', 20, True)
    label(c, left, height-58, 'CB-35 Rev E · Waveshare ESP32-S3-Matrix · SKU 27119 · 2026-09-22', 10)
    im = Image.open(PHOTO)
    image_width = 630
    image_height = image_width * im.height / im.width
    image_x = (width-image_width)/2
    image_y = height-82-image_height
    c.drawImage(ImageReader(im), image_x, image_y, image_width, image_height)
    label(c, 116, image_y-21, 'LED 면 → 완성 큐브의 위쪽 창', 13, True)
    label(c, 455, image_y-21, '부품 면 → 배터리 쪽', 13, True)
    lines = [
        '두 장의 기판이 아니라, 같은 A1 기판을 앞과 뒤에서 본 사진입니다.',
        '사진 속 1은 USB-C, 2는 LED 배열입니다. 동그라미 1~8은 GPIO 번호가 아닙니다.',
        '기판 가장자리의 5V · G · 3V3 · 7~1 실크를 배선도와 대조해 연결합니다.',
        '몸통을 뒤집어 조립할 때도 LED 면은 창 쪽을 향합니다. 실제 높이는 실측해 확인합니다.',
    ]
    for i, line in enumerate(lines):
        label(c, left, image_y-49-i*19, line, 11)
    label(c, left, 31, '사진: Waveshare 공식 문서 · 사진은 축척 도면이 아닙니다.', 9, color='#657978')
    label(c, 485, 31, '공식 제품 페이지 ↗', 9, color='#1b6959')
    label(c, 620, 31, '원본 사진·설명 ↗', 9, color='#1b6959')
    c.linkURL(PRODUCT_URL, (482, 27, 604, 43), relative=0)
    c.linkURL(DOCS_URL, (617, 27, 746, 43), relative=0)
    c.restoreState()
