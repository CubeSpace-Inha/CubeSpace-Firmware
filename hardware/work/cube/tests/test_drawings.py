from pypdf import PdfReader
from work.cube.params import P
from work.cube import drawings
from work.cube import perfboard as pb

def test_netcol_covers_all_nets():
    assert len(drawings.NETCOL) >= len(pb.NETS)

def test_pdf_pages_and_labels(tmp_path):
    out = tmp_path / 'd.pdf'
    drawings.build_pdf(P(L=35.0), out)
    r = PdfReader(str(out))
    assert len(r.pages) == 6                          # 마지막 쪽 P01 = A1 제품 사진
    text = [pg.extract_text() for pg in r.pages]
    for i, key in enumerate(['M01', 'M02', 'E01', 'E02', 'A01']):
        assert key in text[i] and 'CB-35 Rev E' in text[i]
    assert '높이 여유 1.2' in text[0] and '가정' in text[0] and '원형 버튼' in text[0]
    assert '(10.0, 5.0)' in text[1] and '(25.0, 5.0)' in text[1]
    for ref in ['R1', 'R8', 'D1', 'Q1', 'Q2', 'Q3', 'R9', 'C3', 'J_5V', 'J_HOLD']:
        assert ref in text[2]
    assert '배터리 커넥터' in text[3] and '47' in text[3] and 'PWR_HOLD' in text[3] and 'AO3401A' in text[3]
    assert '배터리 커넥터' in text[4]
    assert not any('SW1' in t for t in text)
    assert 'P01' in text[5]

def test_no_missing_glyphs():
    assert drawings.missing_glyphs() == set()
