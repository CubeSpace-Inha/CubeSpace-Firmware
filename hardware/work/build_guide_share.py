"""조립 가이드를 저장소 밖에 나눠 줄 한 파일로 만든다: output/pdf/assembly-guide/share/조립가이드.html.

START_조립가이드.html(먼저 work/build_guide_boards.py로 만든 것)을 읽어
- 단계 그림·제품 사진·guide-photos.css/js를 파일 안에 넣는다(그림은 단계가 실제로 쓰는 것만),
- 저장소 안 다른 파일로 가는 링크(문서·회로도·CSV·옛 PDF)는 지우거나 글로 바꾼다(https 링크는 둔다),
- 색을 :root 변수로 모으고 어두운 화면 값(prefers-color-scheme·data-theme)을 붙인다,
- 개인 경로·이름·메일 주소가 없는지 검사한다.
실행: hardware 폴더에서 PYTHONDONTWRITEBYTECODE=1 python3 -B work/build_guide_share.py"""
import base64, colorsys, json, re
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[1] / 'output' / 'pdf' / 'assembly-guide'
SRC = GUIDE / 'START_조립가이드.html'
OUT = GUIDE / 'share' / '조립가이드.html'
LIMIT = 12_000_000
MIME = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}


def data_uri(path):
    if path.suffix == '.svg':
        t = re.sub(r'\s*\n\s*', ' ', path.read_text(encoding='utf-8'))
        t = t.replace('%', '%25').replace('#', '%23').replace('<', '%3C')
        return 'data:image/svg+xml;charset=utf-8,' + t
    return f'data:{MIME[path.suffix.lower()]};base64,' + base64.b64encode(path.read_bytes()).decode()


def clean_paths(t):
    """글 속 저장소 경로: 문서(.md)는 문서 이름만, 코드·자료 파일 경로는 뺀다."""
    t = re.sub(r'(?:[\w.-]+/)+([\w.-]+)\.md\b', r'\1', t)
    return re.sub(r'\s*\(?(?:[\w.-]+/)*[\w.-]*\w\.(?:py|ino|csv|stl|scad|json)\b\)?', '', t)


def clean(v):
    if isinstance(v, str):
        return v if re.match(r'(?:https?|data):', v) else clean_paths(v)
    if isinstance(v, list):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    return v


def json_at(s, key):
    """'key=' 다음 JSON 값과 그 범위."""
    i = s.index(key) + len(key)
    v, n = json.JSONDecoder().raw_decode(s[i:])
    return v, i, i + n


def local(url):
    return bool(url) and not re.match(r'https?://', url)


# ---------------------------------------------------------------- 색 → :root 변수, 어두운 화면 값
COLOR = re.compile(r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|(?<![\w-])white(?![\w-])')


def hexpand(c):
    c = 'ffffff' if c == 'white' else c.lstrip('#').lower()
    return ''.join(x * 2 for x in c) if len(c) == 3 else c


def dark(c):
    """밝기를 뒤집어 어두운 화면 값을 만든다(배경은 어둡게, 글자는 밝게, 색상은 그대로). 반투명 색(가림막)은 그대로."""
    h6, a = c[:6], c[6:]
    if a:
        return '#' + c
    r, g, b = (int(h6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    ll = 0.1 + 0.82 * (1 - ll)
    r, g, b = colorsys.hls_to_rgb(hh, ll, ss * 0.85)
    return '#' + ''.join(f'{round(x * 255):02x}' for x in (r, g, b)) + a


def tokenize(css, seen):
    def rep(m):
        c = hexpand(m.group(0))
        seen.add(c)
        return f'var(--c-{c})'
    return COLOR.sub(rep, css)


def theme_css(seen):
    light = ';'.join(f'--c-{c}:#{c}' for c in sorted(seen))
    dk = ';'.join(f'--c-{c}:{dark(c)}' for c in sorted(seen))
    return (f':root{{{light};--diagram-bg:#ffffff}}'
            f'@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{{dk}}}}}'
            f':root[data-theme="dark"]{{{dk}}}')


def build():
    s = SRC.read_text(encoding='utf-8')
    steps, i, j = json_at(s, 'const STEPS=')
    for st in steps:
        st['drawing'] = data_uri(GUIDE / st['drawing'])
        if local(st['source']):
            st['source'] = ''
    s = s[:i] + json.dumps(clean(steps), ensure_ascii=False) + s[j:]
    shop, i, j = json_at(s, ',SHOP=')
    for r in shop:
        if local(r['구매처']):
            r['구매처'] = ''
    s = s[:i] + json.dumps(clean(shop), ensure_ascii=False) + s[j:]
    src, i, j = json_at(s, ',SOURCES=')
    src = [[n, '' if local(u) else u, clean_paths(d)] for n, u, d in src]
    s = s[:i] + json.dumps(src, ensure_ascii=False) + s[j:]
    tag = '<script id="guidePhotoData" type="application/json">'
    a = s.index(tag) + len(tag)
    b = s.index('</script>', a)
    photo = json.loads(s[a:b])
    keys = {it['key'] for items in photo['steps'].values() for it in items} | {'sensor', 'mux', 'zero', 'strip', 'strip-comparison'}
    for k, p in photo['catalog'].items():
        f = p.get('file')
        p['file'] = data_uri(GUIDE / f) if f and k in keys and (GUIDE / f).is_file() else None
        if local(p.get('url')):
            p['url'] = ''
    pj = json.dumps(photo, ensure_ascii=False, separators=(',', ':'))
    assert '</' not in pj
    s = s[:a] + pj + s[b:]

    # 밖으로 가는 링크·내려받기 없애기
    s = re.sub(r'<title>.*?</title>', '<title>큐브 스페이스 조립 가이드</title>', s, count=1)
    s = re.sub(r'<a class="download"[^>]*>.*?</a>', '', s)
    s = re.sub(r'<div class="filelinks">.*?</div>', '', s, flags=re.S)
    s = re.sub(r'<a href="(?:circuits/|DESIGN_)[^"]*"[^>]*>.*?</a>', '', s)   # 메뉴의 회로도·설계 페이지 링크
    s = re.sub(r'(<div class="notice" id="guide-update".*?</p>).*?(</div>)', r'\1\2', s, count=1, flags=re.S)   # 저장소 문서 링크 줄
    s = re.sub(r'<a href="(?!https?:|\$)[^"]*"[^>]*>(.*?)</a>', r'\1', s)       # 그 밖의 저장소 안 링크 → 글(JS 틀은 둠)
    js_fix = [  # (옛, 새) 링크 주소가 빈 항목은 글로 그린다
        ("SOURCES.map(([name,url,desc])=>`<div class=\"reference\"><a href=\"${escapeHtml(url)}\" target=\"_blank\" rel=\"noreferrer\">${escapeHtml(name)} ↗</a>",
         "SOURCES.map(([name,url,desc])=>`<div class=\"reference\">${url?`<a href=\"${escapeHtml(url)}\" target=\"_blank\" rel=\"noreferrer\">${escapeHtml(name)} ↗</a>`:`<b>${escapeHtml(name)}</b>`}"),
        ("<td><a href=\"${escapeHtml(r['구매처'])}\" target=\"_blank\" rel=\"noreferrer\">${escapeHtml(r['제품·규격'])} ↗</a>",
         "<td>${r['구매처']?`<a href=\"${escapeHtml(r['구매처'])}\" target=\"_blank\" rel=\"noreferrer\">${escapeHtml(r['제품·규격'])} ↗</a>`:`<b>${escapeHtml(r['제품·규격'])}</b>`}"),
    ]
    for old, new in js_fix:
        assert old in s, old[:60]
        s = s.replace(old, new)

    # CSS·JS를 안에 넣고 색을 변수로
    css = (GUIDE / 'guide-photos.css').read_text(encoding='utf-8')
    s = s.replace('<link rel="stylesheet" href="guide-photos.css">', f'<style>{css}</style>')
    s = s.replace('<script src="guide-photos.js"></script>', '<script>' + (GUIDE / 'guide-photos.js').read_text(encoding='utf-8') + '</script>')
    s = s.replace('.locator-svg{width:100%;max-height:600px;background:#fff;', '.locator-svg{width:100%;max-height:600px;background:var(--diagram-bg);')
    s = s.replace('main{padding:17px 13px 35px}', 'main{padding:17px 16px 35px}')
    seen = set()
    s = re.sub(r'<style>(.*?)</style>', lambda m: '<style>' + tokenize(m.group(1), seen) + '</style>', s, flags=re.S)
    s = re.sub(r'style="([^"]*)"', lambda m: 'style="' + tokenize(m.group(1), seen) + '"', s)
    extra = 'body{overflow-wrap:anywhere}img,svg{max-width:100%}@media(max-width:730px){#guide-update{margin:12px 16px!important}}'
    s = s.replace('<style>', '<style>' + theme_css(seen) + extra, 1)
    # 게시할 때 바깥 뼈대(doctype·html·head·body, charset·viewport)를 씌우므로 파일에는 넣지 않는다.
    s = re.sub(r'<!doctype html>\s*|</?html[^>]*>\s*|</?head>\s*|<body[^>]*>\s*|</body>\s*|<meta charset="utf-8">|<meta name="viewport"[^>]*>', '', s, flags=re.I)
    assert 'guide-photos.' not in s and '<link' not in s and '<script src' not in s
    check(s)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(s, encoding='utf-8')
    return s


def check(s):
    """공유 파일 검사: 크기, 남은 로컬 링크, 개인 정보, 금지 낱말. 그림 data: 안은 빼고 본다."""
    size = len(s.encode('utf-8'))
    assert size <= LIMIT, size
    text = re.sub(r'data:[\w/+.-]+;(?:base64|charset=utf-8),(?:[^"\\]|\\.)*', 'DATA', s)
    text = re.sub(r'https?://[^\s"\'<>`]+', 'URL', text)
    bad = {'로컬 경로': r'/Users/|/home/|[A-Za-z]:\\\\', '저장소 링크': r'(?:src|href)="(?:\.\./|drawings/|product-images/|circuits/)',
           '메일': r'[\w.+-]+@[\w-]+\.[a-z]{2,}', '사용자 이름': r'(?i)sungwo', '도구 이름': r'(?i)\bclaude\b|\banthropic\b|\bAI\b|에이전트|\bagents?\b',
           '파일 경로': r'\b[\w-]+/[\w./-]+\.(?:py|md|ino|csv|stl|scad|pdf)\b'}
    found = {k: sorted(set(re.findall(p, text)))[:5] for k, p in bad.items() if re.search(p, text)}
    assert not found, found


if __name__ == '__main__':
    out = build()
    print(f'{OUT.relative_to(GUIDE.parents[2])}: {len(out.encode("utf-8")) / 1e6:.2f} MB')
