"""Render a detail-page HTML to an 860px JPG and check it against the approved source document.

Usage:
    python render.py page.html --source input.json --out out/ [--fonts-dir DIR] [--split 0]

Writes out/page.jpg (and out/page-01.jpg... with --split), out/check-report.json, and prints a
summary. Exit code 1 when any error is found. No network access: every non-file request is blocked.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PAGE_WIDTH = 860
FONT_IDS = ('pretendard', 'gowun-batang', 'black-han-sans')
ALLOWED_FAMILIES = {'pretendard', 'gowun batang', 'black han sans', 'noto sans cjk kr'}
MIN_FONT_PX = 22
STAGED_LABEL = '연출 이미지입니다'
# Words a designer must never add on their own: superlatives, rankings, discounts, certifications.
BANNED = re.compile(r'최고|최초|최저|최상|1위|No\.?\s*1|유일|할인|특가|세일|SALE|무료|보장|완벽|인증|특허|정품|베스트|BEST|%', re.I)
ORDINAL = re.compile(r'^(?:(?:STEP|POINT|NO\.?|CASE|PART|#)\s*)?0?\d{1,2}\.?$', re.I)
QA = re.compile(r'^[QA][.:]?$')
STARS = re.compile(r'^[★☆]{1,5}$')
NON_TEXT_KEYS = {'id', 'type', 'image', 'fact_ids', 'fact_id', 'permission_confirmed', 'brand_color',
                 'schema_version', 'staged', 'rating'}


def norm(text: str) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFC', text))


# --- source document ------------------------------------------------------------------------------

def source_strings(doc: dict):
    """(label, text) for every string the page may show."""
    out = []

    def walk(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                if key not in NON_TEXT_KEYS:
                    walk(item, f'{path}.{key}' if path else key)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, f'{path}[{index}]')
        elif isinstance(value, str) and value.strip():
            out.append((path, value))

    walk(doc.get('product', {}), 'product')
    for section in doc.get('sections', []):
        walk({k: v for k, v in section.items()}, f'{section.get("type")}#{section.get("id")}')
    return out


def required_strings(doc: dict):
    """Strings whose absence is an error: buying decisions and legal notices depend on them."""
    req = [('상품명', doc['product']['name'])]
    if doc['product'].get('price'):
        req.append(('가격', doc['product']['price']))
    for section in doc.get('sections', []):
        kind = section.get('type')
        if kind == 'notice':
            req.append(('구매 안내', section['body']))
        elif kind == 'spec':
            if section.get('rows'):
                req += [('사양표', cell) for row in section['rows'] for cell in row]
            table = section.get('spec_table')
            if table:
                req += [('사양표 열', c) for c in table['columns']]
                req += [('사양표', cell) for row in table['rows'] for cell in row]
                req += [('사양표 주석', n) for n in table.get('notes', [])]
        elif kind == 'review':
            for item in section['items']:
                req += [('후기', item['text']), ('후기 출처', item['source'])]
    return req


def source_images(doc: dict, base: Path):
    paths = set()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == 'image' and isinstance(item, str):
                    paths.add(item)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(doc.get('sections', []))
    return {sha(base / p): p for p in paths if (base / p).is_file()}


def staged_count(doc: dict) -> int:
    count = 0
    for section in doc.get('sections', []):
        if section.get('type') == 'image' and section.get('staged'):
            count += 1
        if section.get('type') == 'gallery':
            count += sum(1 for item in section['items'] if item.get('staged'))
    return count


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- static HTML checks ---------------------------------------------------------------------------

def static_checks(html: str, report):
    if re.search(r'<script\b', html, re.I):
        report.error('SCRIPT', '<script>는 쓸 수 없습니다.')
    if re.search(r'@import', html, re.I):
        report.error('IMPORT', '@import는 쓸 수 없습니다.')
    for match in re.finditer(r'(?:https?:)?//[a-z0-9.-]+\.[a-z]{2,}', html, re.I):
        report.error('EXTERNAL_URL', f'외부 주소: {match.group(0)}')
    for href in re.findall(r'<link\b[^>]*href\s*=\s*["\']([^"\']+)', html, re.I):
        if not re.fullmatch(rf'fonts/({"|".join(FONT_IDS)})/fonts\.css', href):
            report.error('LINK', f'허용되지 않은 link: {href} (fonts/<id>/fonts.css만 허용)')


def stage_fonts(html: str, html_dir: Path, fonts_dir: Path | None):
    needed = re.findall(rf'href\s*=\s*["\']fonts/({"|".join(FONT_IDS)})/fonts\.css', html)
    for font_id in set(needed):
        target = html_dir / 'fonts' / font_id
        if target.is_dir():
            continue
        if fonts_dir is None:
            raise SystemExit(f'글꼴 폴더를 찾지 못했습니다. --fonts-dir로 font-library 위치를 지정하세요.')
        shutil.copytree(fonts_dir / font_id, target)


def find_fonts_dir():
    for parent in Path(__file__).resolve().parents:
        candidate = parent / 'detail-page-auto' / 'assets' / 'font-library'
        if candidate.is_dir():
            return candidate
    return None


# --- browser --------------------------------------------------------------------------------------

def chromium_executable(default: str):
    if Path(default).is_file():
        return default
    for candidate in [Path('/opt/pw-browsers/chromium'), Path('/opt/pw-browsers/chromium/chrome-linux/chrome'),
                      Path('/opt/pw-browsers/chromium/chrome-linux64/chrome')]:
        if candidate.is_file():
            return str(candidate)
    return shutil.which('chromium')


COLLECT_JS = r"""
() => {
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const blend = (top, bottom) => { const a = top[3]; return [0,1,2].map(i => top[i]*a + bottom[i]*(1-a)).concat([1]); };
  const visible = el => { for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e);
    if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) return false; } return true; };
  const texts = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    const raw = node.textContent; if (!raw.trim()) continue;
    const el = node.parentElement; if (!el || ['STYLE','TITLE','SCRIPT'].includes(el.tagName) || !visible(el)) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter(r => r.width > 0 && r.height > 0); if (!rects.length) continue;
    const r0 = rects[0]; window.scrollTo(0, Math.max(0, r0.top + window.scrollY - 200));
    const r = [...range.getClientRects()].filter(r => r.width > 0 && r.height > 0)[0];
    const cx = r.left + Math.min(r.width/2, 6), cy = r.top + r.height/2;
    const s = getComputedStyle(el);
    let bg = null, uncertain = false; const layers = [];
    for (const under of document.elementsFromPoint(cx, cy)) {
      if (['IMG','VIDEO','CANVAS','svg','PICTURE'].includes(under.tagName) && under !== el) { uncertain = true; break; }
      const us = getComputedStyle(under);
      if (us.backgroundImage !== 'none') { uncertain = true; break; }
      const c = parse(us.backgroundColor); if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    if (!uncertain) { bg = [255,255,255,1]; for (const c of layers.reverse()) bg = blend(c, bg); }
    let fg = parse(s.color); if (bg && fg && fg[3] < 1) fg = blend(fg, bg);
    const sec = el.closest('[data-section]');
    texts.push({text: raw, section: sec ? sec.getAttribute('data-section') : null, family: s.fontFamily,
      size: parseFloat(s.fontSize), weight: Number(s.fontWeight) || 400, fg, bg, uncertain});
  }
  window.scrollTo(0, 0);
  const pseudo = [];
  for (const sheet of document.styleSheets) { let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
    for (const rule of rules) { const c = rule.style && rule.style.getPropertyValue('content');
      if (c && /["'][^"']*[\p{L}\p{N}][^"']*["']|counter\(/u.test(c)) pseudo.push({selector: rule.selectorText, content: c}); } }
  const images = [];
  for (const el of document.querySelectorAll('*')) {
    const s = getComputedStyle(el); const urls = [];
    if (el.tagName === 'IMG') urls.push({src: el.currentSrc || el.src, broken: !(el.complete && el.naturalWidth > 0)});
    for (const m of s.backgroundImage.matchAll(/url\("?([^")]+)"?\)/g)) urls.push({src: m[1], broken: false});
    for (const u of urls) { const sec = el.closest('[data-section]');
      images.push(Object.assign(u, {filter: s.filter, blend: s.mixBlendMode, opacity: Number(s.opacity),
        section: sec ? sec.getAttribute('data-section') : null})); }
  }
  const loaded = [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/["']/g, ''));
  return {texts, pseudo, images, loaded: [...new Set(loaded)],
          width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight};
}
"""


def contrast(fg, bg):
    def lum(c):
        def ch(v):
            v /= 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# --- report ---------------------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.errors, self.warnings, self.added_text, self.visual_checks = [], [], [], []
        self.info = {}

    def error(self, code, message, section=None):
        self.errors.append({'code': code, 'message': message, 'section': section})

    def warn(self, code, message, section=None):
        self.warnings.append({'code': code, 'message': message, 'section': section})

    def as_dict(self):
        return {'ok': not self.errors, 'errors': self.errors, 'warnings': self.warnings,
                'added_text': self.added_text, 'visual_checks': self.visual_checks, 'info': self.info}


def classify_text(data, doc, report):
    sources = [norm(text) for _, text in source_strings(doc)] if doc else []
    has_review = bool(doc) and any(s.get('type') == 'review' for s in doc.get('sections', []))
    for item in data['texts']:
        text = item['text'].strip()
        key = norm(text)
        if not key or (doc and any(key in s for s in sources)):
            continue
        if not doc:
            continue
        if STARS.match(key):
            if not has_review:
                report.error('ADDED_STARS', f'후기가 없는데 별 기호를 넣었습니다: {text}', item['section'])
            continue
        if ORDINAL.match(key) or QA.match(key):
            continue
        if not re.search(r'[\w가-힣]', key):
            continue  # symbols only: arrows, checks, quotes
        entry = {'text': text, 'section': item['section']}
        if BANNED.search(text):
            report.error('BANNED_WORD', f'원문에 없는 금지 표현: "{text}"', item['section'])
        elif re.search(r'\d', key):
            report.error('ADDED_NUMBER', f'원문에 없는 숫자가 들어간 글자: "{text}"', item['section'])
        elif len(key) > 24:
            report.error('ADDED_TEXT', f'원문에 없는 긴 문장: "{text}" (라벨은 24자 이하)', item['section'])
        else:
            report.added_text.append(entry)
    for rule in data['pseudo']:
        report.warn('PSEUDO_CONTENT', f'CSS content로 넣은 글자: {rule["selector"]} {{content: {rule["content"]}}} — 검사에서 빠지므로 HTML 글자로 바꾸세요.')


def coverage(data, doc, report):
    page = norm(''.join(item['text'] for item in data['texts']))
    reported = set()
    for label, text in required_strings(doc):
        if norm(text) not in page and norm(text) not in reported:
            reported.add(norm(text))
            report.error('MISSING_REQUIRED', f'{label}이(가) 페이지에 없습니다: "{text[:60]}"')
    staged = staged_count(doc)
    if staged and page.count(norm(STAGED_LABEL)) < staged:
        report.error('MISSING_STAGED_LABEL', f'연출 이미지 {staged}장에 "{STAGED_LABEL}" 표시가 모두 있어야 합니다.')
    seen = {norm(t) for _, t in required_strings(doc)}
    for label, text in source_strings(doc):
        if norm(text) not in seen and norm(text) not in page:
            seen.add(norm(text))
            report.warn('MISSING_TEXT', f'입력 문구가 페이지에 없습니다({label}): "{text[:60]}"')


def font_checks(data, report):
    used = set()
    for item in data['texts']:
        first = item['family'].split(',')[0].strip().strip('"\'').lower()
        used.add(first)
        if first not in ALLOWED_FAMILIES:
            report.error('FONT', f'허용되지 않은 글꼴 "{first}": "{item["text"].strip()[:30]}"', item['section'])
        if item['size'] < MIN_FONT_PX - 0.01:
            report.warn('SMALL_TEXT', f'{item["size"]:.0f}px 글자(최소 {MIN_FONT_PX}px): "{item["text"].strip()[:30]}"', item['section'])
    loaded = {f.lower() for f in data['loaded']}
    for family in used & (ALLOWED_FAMILIES - {'noto sans cjk kr'}):
        if family not in loaded:
            report.error('FONT_NOT_LOADED', f'글꼴 "{family}"을(를) 불러오지 못했습니다. <link href="fonts/<id>/fonts.css">를 확인하세요.')
    report.info['fonts_used'] = sorted(used)


def contrast_checks(data, report):
    seen = set()
    for item in data['texts']:
        text = item['text'].strip()[:30]
        if item['uncertain']:
            key = (item['section'], text)
            if key not in seen:
                seen.add(key)
                report.visual_checks.append({'text': text, 'section': item['section'], 'why': '사진·그라데이션 위 글자 — 눈으로 대비 확인'})
            continue
        if not item['fg'] or not item['bg']:
            continue
        ratio = contrast(item['fg'], item['bg'])
        large = item['size'] >= 48 or (item['size'] >= 32 and item['weight'] >= 700)
        need = 3.0 if large else 4.5
        if ratio < need:
            report.error('CONTRAST', f'대비 {ratio:.2f}:1 (기준 {need}:1): "{text}"', item['section'])


def image_checks(data, doc, html_dir: Path, source_dir: Path, report):
    allowed = source_images(doc, source_dir) if doc else {}
    used = set()
    for image in data['images']:
        src = image['src']
        if src.startswith('data:'):
            report.error('DATA_IMAGE', 'data: 이미지는 쓸 수 없습니다(입력 사진만 사용).', image['section'])
            continue
        path = Path(re.sub(r'^file://', '', src)).resolve() if src.startswith('file://') else (html_dir / src).resolve()
        if image['broken'] or not path.is_file():
            report.error('IMAGE_MISSING', f'사진을 불러오지 못했습니다: {src}', image['section'])
            continue
        if doc:
            digest = sha(path)
            if digest not in allowed:
                report.error('IMAGE_NOT_IN_SOURCE', f'입력에 없는 사진: {path.name}', image['section'])
            used.add(digest)
        if image['filter'] != 'none' or image['blend'] != 'normal':
            report.error('IMAGE_FILTER', f'사진 색을 바꾸는 효과(filter/mix-blend-mode): {path.name}', image['section'])
        if image['opacity'] < 1:
            report.warn('IMAGE_OPACITY', f'사진이 반투명합니다({image["opacity"]}): {path.name}', image['section'])
    for digest, rel in allowed.items():
        if digest not in used:
            report.warn('IMAGE_UNUSED', f'쓰지 않은 입력 사진: {rel}')


# --- main -----------------------------------------------------------------------------------------

def screenshot(page, height, out: Path, split: int):
    chunk = 4000
    canvas = Image.new('RGB', (PAGE_WIDTH, height), 'white')
    for top in range(0, height, chunk):
        part = page.screenshot(full_page=True, type='png',
                               clip={'x': 0, 'y': top, 'width': PAGE_WIDTH, 'height': min(chunk, height - top)})
        canvas.paste(Image.open(io.BytesIO(part)).convert('RGB'), (0, top))
    files = [out / 'page.jpg']
    canvas.save(files[0], quality=92, optimize=True)
    if split:
        for index, top in enumerate(range(0, height, split), 1):
            name = out / f'page-{index:02d}.jpg'
            canvas.crop((0, top, PAGE_WIDTH, min(height, top + split))).save(name, quality=92, optimize=True)
            files.append(name)
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('html', type=Path)
    parser.add_argument('--source', type=Path, help='승인된 입력 JSON(draft.json / input.json). 없으면 원문 대조를 건너뜁니다.')
    parser.add_argument('--out', type=Path, default=Path('out'))
    parser.add_argument('--fonts-dir', type=Path, default=None)
    parser.add_argument('--split', type=int, default=0, help='이 높이(px)마다 잘라 page-01.jpg…도 저장')
    args = parser.parse_args(argv)

    html_path = args.html.resolve()
    html = html_path.read_text(encoding='utf-8')
    doc = json.loads(args.source.read_text(encoding='utf-8')) if args.source else None
    source_dir = args.source.resolve().parent if args.source else html_path.parent
    args.out.mkdir(parents=True, exist_ok=True)
    report = Report()
    if doc is None:
        report.warn('NO_SOURCE', '--source가 없어 원문 대조·필수 정보·사진 출처 검사를 하지 않았습니다.')

    static_checks(html, report)
    stage_fonts(html, html_path.parent, args.fonts_dir or find_fonts_dir())

    blocked = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium_executable(p.chromium.executable_path),
                                    args=['--font-render-hinting=none'])
        page = browser.new_page(viewport={'width': PAGE_WIDTH, 'height': 1200}, device_scale_factor=1)

        def route(r):
            if r.request.url.startswith(('file:', 'data:')):
                r.continue_()
            else:
                blocked.append(r.request.url)
                r.abort()
        page.route('**/*', route)
        page.goto(html_path.as_uri(), wait_until='load')
        page.evaluate('document.fonts.ready')
        page.wait_for_timeout(200)
        data = page.evaluate(COLLECT_JS)
        files = screenshot(page, data['height'], args.out, args.split)
        browser.close()

    for url in blocked:
        report.error('NETWORK', f'외부 요청 차단: {url}')
    if data['width'] > PAGE_WIDTH:
        report.error('WIDTH', f'페이지 폭이 {data["width"]}px입니다(860px 초과, 가로 스크롤).')
    report.info.update({'width': data['width'], 'height': data['height'], 'files': [str(f) for f in files]})
    classify_text(data, doc, report)
    if doc:
        coverage(data, doc, report)
    font_checks(data, report)
    contrast_checks(data, report)
    image_checks(data, doc, html_path.parent, source_dir, report)

    result = report.as_dict()
    (args.out / 'check-report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'렌더링: {files[0]} ({PAGE_WIDTH}×{data["height"]}px)')
    print(f'오류 {len(report.errors)}건, 경고 {len(report.warnings)}건, 덧붙인 라벨 {len(report.added_text)}개, 눈으로 확인 {len(report.visual_checks)}곳')
    for e in report.errors:
        print(f'  [오류] {e["code"]} {e["section"] or ""} {e["message"]}')
    for w in report.warnings:
        print(f'  [경고] {w["code"]} {w["section"] or ""} {w["message"]}')
    if report.added_text:
        print('  덧붙인 라벨(사람 확인): ' + ', '.join(f'"{a["text"]}"' for a in report.added_text))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
