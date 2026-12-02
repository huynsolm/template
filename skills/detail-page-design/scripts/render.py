"""Render a detail-page HTML to an 860px JPG and check it against the approved source document.

Usage:
    python render.py page.html --source input.json --out out/ [--fonts-dir DIR] [--split 0]

Writes out/page.jpg, out/page-mobile.jpg (390px wide, for reading checks), out/page-01.jpg... with
--split, out/check-report.json, and prints a summary. Exit code 1 when any error is found.
No network access: every non-file request is blocked.

Errors are objective rule breaks (text not in the source, missing required info, clipped text,
external requests...). Claim words (superlatives, discounts, certifications, efficacy) are only
*review candidates*: a word alone does not make a false claim ("미백 기능성 제품이 아닙니다" is not
a whitening claim), so a person decides.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from urllib.request import url2pathname

from PIL import Image
from playwright.sync_api import sync_playwright

PAGE_WIDTH = 860
MOBILE_WIDTH = 390
FONT_IDS = ('pretendard', 'gowun-batang', 'black-han-sans')
ALLOWED_FAMILIES = {'pretendard', 'gowun batang', 'black han sans', 'noto sans cjk kr'}
MIN_FONT_PX = 22
MAX_LABEL_CHARS = 24
STAGED_LABEL = '연출 이미지입니다'
# Words a designer must not add on their own. Shown to people as plain words (PROMPT.md), matched as regex.
# v3 (2026-12-02, user decision): cosmetics / promotion words added — 촉촉, 수분, 탄력, 기능성, KC, FDA, 식약처,
# 사은품, 증정, 이벤트, 누적, 재구매.
CLAIM_WORDS = {
    '과장·순위': ['최고', '최초', '최저', '최상', '1위', 'No. 1', '유일', '완벽', '베스트', 'BEST', '누적', '재구매'],
    '할인·판촉': ['할인', '특가', '세일', 'SALE', '무료', '%', '사은품', '증정', '이벤트'],
    '인증·보장': ['인증', '특허', '정품', '보장', '임상', '검증', 'KC', 'FDA', '식약처'],
    '효능': ['보습', '미백', '주름', '개선', '예방', '치료', '살균', '항균', '효과', '효능', '진정', '재생', '저자극',
           '무독성', '천연', '피부과', '안전', '촉촉', '수분', '탄력', '기능성'],
}
CLAIM_KINDS = {kind: '|'.join(r'No\.?\s*1' if w == 'No. 1' else re.escape(w) for w in words)
               for kind, words in CLAIM_WORDS.items()}
NEGATION = re.compile(r'아닙|아니|않|없|아님|무관')
# Order numbers only (01–20, STEP 02). "No. 1", "50", "99" are not order numbers.
ORDINAL = re.compile(r'^(?:(?:STEP|POINT|CASE|PART|#)\s*)?(?:0?[1-9]|1\d|20)\.?$', re.I)
QA = re.compile(r'^[QA][.:]?$')
STARS = re.compile(r'^[★☆]{1,5}$')
NON_TEXT_KEYS = {'id', 'type', 'image', 'fact_ids', 'fact_id', 'permission_confirmed', 'brand_color',
                 'schema_version', 'staged', 'rating', 'alt'}
OPTIONAL_KEYS = {'alt'}  # approved text that may be shown but need not be (image descriptions)
WARN_ONLY_MISSING = re.compile(r'^product\.category$|groups\[\d+\]\.name$')
KST = timezone(timedelta(hours=9))


def norm(text: str) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFC', text))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- source document ------------------------------------------------------------------------------

def source_strings(doc: dict, optional: bool = False):
    """(label, text) for every string the page should show; with optional=True also those it may show (alt)."""
    out = []
    skip = NON_TEXT_KEYS - (OPTIONAL_KEYS if optional else set())

    def walk(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                if key not in skip:
                    walk(item, f'{path}.{key}' if path else key)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, f'{path}[{index}]')
        elif isinstance(value, str) and value.strip():
            out.append((path, value))

    walk(doc.get('product', {}), 'product')
    for section in doc.get('sections', []):
        walk(section, f'{section.get("type")}#{section.get("id")}')
    return out


def required_items(doc: dict):
    """(label, text, section id or None) whose absence is an error: buying decisions and legal notices depend on them.
    Items with a section id must appear inside that section, as many times as the source lists them."""
    req = [('상품명', doc['product']['name'], None)]
    if doc['product'].get('price'):
        req.append(('가격', doc['product']['price'], None))
    for section in doc.get('sections', []):
        kind, sid = section.get('type'), section.get('id')
        if kind == 'notice':
            req.append(('구매 안내', section['body'], sid))
        elif kind == 'spec':
            if section.get('rows'):
                req += [('사양표', cell, sid) for row in section['rows'] for cell in row]
            table = section.get('spec_table')
            if table:
                rows = table['rows']
                # A column with the same value in every row may be shown once as "공통 사양" (input-format,
                # section-patterns SP2): its value is then required once; every other cell once per row.
                common = {i for i in range(len(table['columns']))
                          if len(rows) > 1 and len({norm(row[i]) for row in rows}) == 1}
                req += [('사양표 열', c, sid) for c in table['columns']]
                req += [('사양표 공통 값', rows[0][i], sid) for i in sorted(common)]
                req += [('사양표', cell, sid) for row in rows for i, cell in enumerate(row) if i not in common]
                req += [('사양표 주석', n, sid) for n in table.get('notes', [])]
        elif kind == 'review':
            for item in section['items']:
                req += [('후기', item['text'], sid), ('후기 출처', item['source'], sid)]
    return req


def required_strings(doc: dict):
    return [(label, text) for label, text, _ in required_items(doc)]


def image_paths(doc: dict):
    paths = []

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == 'image' and isinstance(item, str) and item not in paths:
                    paths.append(item)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(doc.get('sections', []))
    return paths


def source_images(doc: dict, base: Path):
    return {sha(base / p): p for p in image_paths(doc) if (base / p).is_file()}


def staged_count(doc: dict) -> int:
    count = 0
    for section in doc.get('sections', []):
        if section.get('type') == 'image' and section.get('staged'):
            count += 1
        if section.get('type') == 'gallery':
            count += sum(1 for item in section['items'] if item.get('staged'))
    return count


# --- static HTML checks ---------------------------------------------------------------------------

XML_NAMESPACE = re.compile(r'\bxmlns(?::\w+)?\s*=\s*["\']https?://www\.w3\.org/[^"\']*["\']', re.I)


def static_checks(html: str, report):
    # Comments and XML namespace names are not requests; the browser blocks real requests anyway.
    html = re.sub(r'<!--.*?-->|/\*.*?\*/', '', html, flags=re.S)
    html = XML_NAMESPACE.sub('', html)
    if re.search(r'<script\b', html, re.I):
        report.error('SCRIPT', '<script>는 쓸 수 없습니다.')
    if re.search(r'@import', html, re.I):
        report.error('IMPORT', '@import는 쓸 수 없습니다.')
    for match in re.finditer(r'(?:https?:)?//[a-z0-9.-]+\.[a-z]{2,}', html, re.I):
        report.error('EXTERNAL_URL', f'외부 주소: {match.group(0)}')
    for href in re.findall(r'<link\b[^>]*href\s*=\s*["\']([^"\']+)', html, re.I):
        if not re.fullmatch(rf'fonts/({"|".join(FONT_IDS)})/fonts\.css', href):
            report.error('LINK', f'허용되지 않은 link: {href} (fonts/<id>/fonts.css만 허용)')


@lru_cache(maxsize=8)  # about a second per call; the library does not change while a check runs
def fonts_hash(fonts_dir: Path | None) -> str | None:
    """One hash over the allowed font folders of the library, so reports can tell renders used the same fonts."""
    if not fonts_dir:
        return None
    digest = hashlib.sha256()
    for font_id in FONT_IDS:
        for path in sorted(p for p in (fonts_dir / font_id).rglob('*') if p.is_file()):
            digest.update(f'{path.relative_to(fonts_dir).as_posix()}:{sha(path)}\n'.encode())
    return digest.hexdigest()


def stage_fonts(html: str, html_dir: Path, fonts_dir: Path | None):
    needed = re.findall(rf'href\s*=\s*["\']fonts/({"|".join(FONT_IDS)})/fonts\.css', html, re.I)
    for font_id in set(needed):
        target = html_dir / 'fonts' / font_id
        if target.is_dir():
            continue
        if fonts_dir is None:
            raise SystemExit('글꼴 폴더를 찾지 못했습니다. --fonts-dir로 font-library 위치를 지정하세요.')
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
  // Any CSS colour (rgb, oklch, lab, color(), color-mix...) normalised to sRGB through a 1x1 canvas.
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  const parse = c => { if (!c || c === 'transparent') return [0,0,0,0];
    ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = 'rgba(0,0,0,0)'; ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const opacityOf = el => { let o = 1; for (let e = el; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };
  const blend = (top, bottom) => { const a = top[3]; return [0,1,2].map(i => top[i]*a + bottom[i]*(1-a)).concat([1]); };
  const visible = el => { for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e);
    if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) return false; } return true; };
  const pageWidth = document.documentElement.clientWidth;
  const texts = [];
  // Block container of a text: the nearest ancestor that is not inline-level. Text in the same block flows
  // together (a cell, a paragraph), whatever inline spans, <br>, spacing or margins split it; flex/grid items
  // and table cells are blocks of their own.
  const INLINE = new Set(['inline', 'inline-block', 'inline-flex', 'inline-grid', 'inline-table', 'contents', 'ruby', 'ruby-base', 'ruby-text']);
  const blockIds = new WeakMap(); let nextBlock = 0;
  const blockOf = el => { let e = el;
    while (e && e !== document.body && INLINE.has(getComputedStyle(e).display)) e = e.parentElement;
    e = e || document.body; if (!blockIds.has(e)) blockIds.set(e, ++nextBlock); return blockIds.get(e); };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    const raw = node.textContent; if (!raw.trim()) continue;
    const el = node.parentElement; if (!el || ['STYLE','TITLE','SCRIPT'].includes(el.tagName.toUpperCase()) || !visible(el)) continue;
    // Measure the visible characters only: leading/trailing spaces of the node are not part of its box,
    // so a space inside a tag ("<span>01 </span>") separates exactly like a space between tags.
    const range = document.createRange();
    range.setStart(node, raw.search(/\S/)); range.setEnd(node, raw.length - raw.match(/\s*$/)[0].length);
    const all = () => [...range.getClientRects()].filter(r => r.width > 0 && r.height > 0);
    let rects = all(); if (!rects.length) continue;
    window.scrollTo(0, Math.max(0, rects[0].top + window.scrollY - 200));
    rects = all();
    // Clipped: part of the text lies outside an ancestor that hides overflow, or is cut with an ellipsis.
    let clipped = false;
    for (let a = el; a && a !== document.documentElement && !clipped; a = a.parentElement) {
      const as = getComputedStyle(a);
      if (as.textOverflow === 'ellipsis' && a.scrollWidth > a.clientWidth + 1) clipped = true;
      if (as.overflowX === 'visible' && as.overflowY === 'visible') continue;
      const ar = a.getBoundingClientRect();
      for (const r of rects) if (r.left < ar.left - 1 || r.right > ar.right + 1 || r.top < ar.top - 1 || r.bottom > ar.bottom + 1) clipped = true;
    }
    const pageHeight = document.documentElement.scrollHeight;
    const offscreen = rects.some(r => r.left + window.scrollX < -1 || r.right + window.scrollX > pageWidth + 1 ||
                                      r.top + window.scrollY < -1 || r.bottom + window.scrollY > pageHeight + 1);
    const r = rects[0];
    const cx = r.left + Math.min(r.width/2, 6), cy = r.top + r.height/2;
    const s = getComputedStyle(el);
    let bg = null, uncertain = false; const layers = [];
    for (const under of document.elementsFromPoint(cx, cy)) {
      if (['IMG','VIDEO','CANVAS','SVG','PICTURE'].includes(under.tagName.toUpperCase()) && under !== el) { uncertain = true; break; }
      const us = getComputedStyle(under);
      if (us.backgroundImage !== 'none') { uncertain = true; break; }
      const c = parse(us.backgroundColor); c[3] *= opacityOf(under);
      if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    if (!uncertain) { bg = [255,255,255,1]; for (const c of layers.reverse()) bg = blend(c, bg); }
    let fg = parse(s.color); fg[3] *= opacityOf(el); if (bg && fg[3] < 1) fg = blend(fg, bg);
    const sec = el.closest('[data-section]');
    const box = q => [q.left + window.scrollX, q.top + window.scrollY, q.right + window.scrollX, q.bottom + window.scrollY];
    texts.push({text: raw, section: sec ? sec.getAttribute('data-section') : null, family: s.fontFamily,
      size: parseFloat(s.fontSize), weight: Number(s.fontWeight) || 400, fg, bg, uncertain, clipped, offscreen,
      first: box(rects[0]), last: box(rects[rects.length - 1]), in_svg: !!el.closest('svg'),
      block: blockOf(el), letter_spacing: parseFloat(s.letterSpacing) || 0});
  }
  window.scrollTo(0, 0);
  const pseudo = [];
  const walkRules = rules => { for (const rule of rules) {
    if (rule.cssRules) walkRules(rule.cssRules);  // @media, @supports, @layer, nesting
    const c = rule.style && rule.style.getPropertyValue('content');
    if (c && /["'][^"']*[\p{L}\p{N}][^"']*["']|counter\(|attr\(/u.test(c)) pseudo.push({selector: rule.selectorText, content: c}); } };
  for (const sheet of document.styleSheets) { try { walkRules(sheet.cssRules); } catch (e) { continue; } }
  const onlyShadow = f => f.replace(/drop-shadow\((?:[^()]|\([^()]*\))*\)/g, '').trim() === '';
  const colourEffects = el => { const out = [];
    for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e);
      if (s.filter !== 'none' && !onlyShadow(s.filter)) out.push('filter: ' + s.filter);
      if (s.mixBlendMode !== 'normal') out.push('mix-blend-mode: ' + s.mixBlendMode); }
    return out; };
  const svgTitles = [...document.querySelectorAll('svg title, svg desc')].map(e => e.textContent.trim()).filter(Boolean);
  const images = [];
  for (const el of document.querySelectorAll('*')) {
    const s = getComputedStyle(el); const urls = [];
    if (el.tagName.toLowerCase() === 'image' && el.closest('svg')) {  // SVG <image href>: a picture like <img>
      const href = (el.href && el.href.baseVal) || el.getAttribute('href') || el.getAttribute('xlink:href');
      if (href) urls.push({src: new URL(href, document.baseURI).href, broken: false});
    }
    if (el.tagName === 'IMG') urls.push({src: el.currentSrc || el.src, broken: !(el.complete && el.naturalWidth > 0),
      natural: [el.naturalWidth, el.naturalHeight], box: [el.clientWidth, el.clientHeight], fit: s.objectFit});
    for (const m of s.backgroundImage.matchAll(/url\("?([^")]+)"?\)/g)) urls.push({src: m[1], broken: false});
    for (const u of urls) { const sec = el.closest('[data-section]');
      images.push(Object.assign(u, {effects: colourEffects(el), opacity: opacityOf(el),
        section: sec ? sec.getAttribute('data-section') : null})); }
  }
  const loaded = [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/["']/g, ''));
  return {texts, pseudo, images, svgTitles, loaded: [...new Set(loaded)],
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
        self.errors, self.warnings, self.added_text, self.claim_candidates, self.visual_checks = [], [], [], [], []
        self.info = {}

    def error(self, code, message, section=None):
        self.errors.append({'code': code, 'message': message, 'section': section})

    def warn(self, code, message, section=None):
        self.warnings.append({'code': code, 'message': message, 'section': section})

    def as_dict(self):
        return {'ok': not self.errors, 'errors': self.errors, 'warnings': self.warnings,
                'added_text': self.added_text, 'claim_candidates': self.claim_candidates,
                'visual_checks': self.visual_checks, 'info': self.info}


TOUCH_EM = 0.12  # narrower than a word space (about 0.25em): digits this close read as one number
SIZE_RATIO = 2.2  # a much larger piece that overlaps the text is a background decoration (e.g. 120px badge, 24px value)


def touching(prev: dict, cur: dict) -> bool:
    """Do two text pieces read as one word on the page? Same line, and the gap between them is narrower than
    a word space (letter-spacing added, since all letters are that far apart), overlaps included. Judged on
    the rendered page, so hidden <br>/spaces, margins, flex/grid items or font-size tricks change nothing:
    what touches on screen joins, what is visibly apart does not."""
    a, b = prev.get('last'), cur.get('first')
    if not a or not b:
        return True
    height = min(a[3] - a[1], b[3] - b[1])
    if min(a[3], b[3]) - max(a[1], b[1]) <= 0.5 * height:
        return False  # not on the same line
    small, large = sorted((prev.get('size', 0), cur.get('size', 0)))
    gap = b[0] - a[2]
    if small and large > SIZE_RATIO * small and gap < 0:
        # A much larger number that overlaps the text is a decoration layered behind it (a 120px "01" under a
        # 24px value), not part of its number. Side by side, any size difference still reads as one number.
        return False
    size = small
    limit = max(1.5, TOUCH_EM * size) + max(prev.get('letter_spacing', 0), 0)
    return -size <= gap <= limit


def seam(prev: dict, cur: dict):
    """(same_cell, touching) for two consecutive text nodes.
    same_cell: both lie in one block container (paragraph, table cell, list item…), so a source string may run
    across them (inline spans, <br>); flex/grid items and table cells are cells of their own.
    touching: they read as one word on screen, so digits on both sides form one number."""
    same = prev.get('block') == cur.get('block') if 'block' in prev and 'block' in cur else True
    return same, touching(prev, cur)


class Seams(dict):
    """position -> (same_cell, touching) for every node start after the first, plus, for every node start
    and end, the normalised text of the piece that touches it on screen on the left (before) and on the
    right (after). Visual neighbours, not DOM neighbours: row-reverse, order or positioned digits count."""
    def __init__(self):
        super().__init__()
        self.before, self.after = {}, {}


def link_neighbours(items):
    """For each text piece, the text that touches it on screen on the left and on the right.

    Candidates come only from pieces on the same line (found by bisecting on the vertical centre, not by
    comparing every pair). When the touching piece is very short — a lone "." or "," — the chain is followed
    to the next touching piece, so "<span>1</span><span>.</span><span>3개</span>" reads "1.3개"."""
    import bisect
    n = len(items)
    for item in items:
        item['_left'] = item['_right'] = None
    by_last = sorted(((o['last'][1] + o['last'][3]) / 2, j) for j, o in enumerate(items) if o.get('last'))
    by_first = sorted(((o['first'][1] + o['first'][3]) / 2, j) for j, o in enumerate(items) if o.get('first'))
    last_keys, first_keys = [c for c, _ in by_last], [c for c, _ in by_first]
    left_of, right_of = [None] * n, [None] * n
    for i, item in enumerate(items):
        if item.get('first'):
            top, bottom = item['first'][1], item['first'][3]
            reach = (bottom - top) * SIZE_RATIO  # a taller neighbour on the same line may centre outside this box
            lo, hi = bisect.bisect_left(last_keys, top - reach), bisect.bisect_right(last_keys, bottom + reach)
            lefts = [j for _, j in by_last[lo:hi] if j != i and touching(items[j], item)]
            if lefts:
                left_of[i] = sorted(lefts, key=lambda j: -items[j]['last'][2])
        if item.get('last'):
            top, bottom = item['last'][1], item['last'][3]
            reach = (bottom - top) * SIZE_RATIO
            lo, hi = bisect.bisect_left(first_keys, top - reach), bisect.bisect_right(first_keys, bottom + reach)
            rights = [j for _, j in by_first[lo:hi] if j != i and touching(item, items[j])]
            if rights:
                right_of[i] = sorted(rights, key=lambda j: items[j]['first'][0])

    def chain(i, first, step, join):
        text, seen, j = '', {i}, first
        # Keep going only past pieces that are nothing but a decimal point or comma.
        while j is not None and j not in seen and (text == '' or re.fullmatch(r'[.,]+', text)):
            text = join(text, norm(items[j]['text']))
            seen.add(j)
            j = (step[j] or [None])[0]
        return text

    # Every touching neighbour counts (a decorative "·" overlapping closer must not hide a touching digit).
    for i, item in enumerate(items):
        item['_left'] = [chain(i, j, left_of, lambda acc, piece: piece + acc) for j in (left_of[i] or [])] or None
        item['_right'] = [chain(i, j, right_of, lambda acc, piece: acc + piece) for j in (right_of[i] or [])] or None


def joined(items):
    """Normalised text of consecutive text nodes and its Seams."""
    text, seams = '', Seams()
    for i, item in enumerate(items):
        if i:
            seams[len(text)] = seam(items[i - 1], item)
        seams.before[len(text)] = item.get('_left')
        text += norm(item['text'])
        seams.after[len(text)] = item.get('_right')
    return text, seams


def _joins_number(text: str, start: int, end: int, seams=None) -> bool:
    """Would text[start:end] be part of a longer number? ("3개" inside "13개", "2.4" inside "12.4")
    Inside a piece the neighbouring characters count; at the edge of a piece, the characters of the piece
    that touches it on screen (left or right) count, so separate badges never join and touching digits do,
    in any layout order."""
    before_edge = getattr(seams, 'before', {})
    after_edge = getattr(seams, 'after', {})
    lefts = (before_edge[start] or []) if start in before_edge else [text[max(0, start - 2):start]]
    rights = (after_edge[end] or []) if end in after_edge else [text[end:end + 2]]
    # ('' means no neighbour; '' must not count as a separator). Any touching neighbour that continues the
    # number is enough.
    if text[start].isdigit():
        for left in lefts:
            b1, b2 = left[-1:], left[-2:-1]
            if b1.isdigit() or (b1 != '' and b1 in '.,' and b2.isdigit()):
                return True
    if text[end - 1].isdigit():
        for right in rights:
            a1, a2 = right[:1], right[1:2]
            if a1.isdigit() or (a1 != '' and a1 in '.,' and a2.isdigit()):
                return True
    return False


def occurrences(text: str, source: str, seams=None):
    """Start positions of source in text, not counting matches that sit inside a longer number."""
    index = text.find(source)
    while index != -1:
        if not _joins_number(text, index, index + len(source), seams):
            yield index
        index = text.find(source, index + 1)


def count_occurrences(text: str, source: str, seams=None) -> int:
    return sum(1 for _ in occurrences(text, source, seams))


def crosses_gap(start: int, end: int, seams) -> bool:
    """Does text[start:end] run across two separate cells (block containers)?"""
    return any(start < at < end and not same_cell for at, (same_cell, _) in (seams or {}).items())


def consume_counts(text: str, keys, seams=None):
    """How often each key appears in text when longer keys take their characters first: "가상 사양" inside
    the note "가상 사양이며 …" belongs to the note and does not count as the table cell.
    Matches inside one cell (block container: inline pieces and <br> included) are taken first, for all keys; only then may a key
    match across separate elements. So the cells "상품" and "구성" are not swallowed by "상품 구성"."""
    taken = bytearray(len(text))
    counts = Counter()
    ordered = sorted(set(keys), key=len, reverse=True)
    for across in (False, True):
        for key in ordered:
            for index in occurrences(text, key, seams):
                end = index + len(key)
                if crosses_gap(index, end, seams) != across or any(taken[index:end]):
                    continue
                taken[index:end] = b'\x01' * len(key)
                counts[key] += 1
    return counts


def covered_mask(nodes, doc, seams=None):
    """Which characters of the page text belong to an occurrence of a whole source string.

    A short designer label that merely appears *inside* a source sentence somewhere else on the page
    (e.g. "구조" vs. "구조도에서…") is not covered, so it is reported as added text.
    """
    page = ''.join(nodes)
    mask = bytearray(len(page))
    starts, pos = [], 0
    for node in nodes:
        starts.append(pos)
        pos += len(node)
    sources = {norm(text) for _, text in source_strings(doc, optional=True)}
    if staged_count(doc):
        sources.add(norm(STAGED_LABEL))  # required label, not designer text
    for source in sources:
        if len(source) < 2:
            for start, node in zip(starts, nodes):
                if node == source:
                    mask[start:start + len(node)] = b'\x01' * len(node)
            continue
        for index in occurrences(page, source, seams):
            mask[index:index + len(source)] = b'\x01' * len(source)
    return page, mask, starts


def uncovered_segments(node, start, mask):
    segment = ''
    for offset, char in enumerate(node):
        if mask[start + offset]:
            if segment:
                yield segment
            segment = ''
        else:
            segment += char
    if segment:
        yield segment


SENTENCE = re.compile(r'[^.!?。\n]+[.!?。]?')


def word_pattern(word: str):
    """Regex for a claim word in the shown text. Latin words (KC, FDA, BEST, No. 1) only as whole words, so
    "QUICK CHECK" or "BACKCASE" do not give "KC"; Korean words and symbols anywhere."""
    if word == 'No. 1':
        return re.compile(r'(?<![A-Za-z])No\.?\s*1(?!\d)', re.I)
    if re.fullmatch(r'[A-Za-z]+', word):
        return re.compile(rf'(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])', re.I)
    return re.compile(re.escape(word), re.I)


def negated(text: str, start: int) -> bool:
    """Is there a negation in the sentence that holds the match at this offset?"""
    for sentence in SENTENCE.finditer(text):
        if sentence.start() <= start < sentence.end():
            return bool(NEGATION.search(sentence.group(0)))
    return False


def claim_candidates(item, covered):
    """Claim words in text the designer added, once per element. Matched on the shown text (with spaces),
    and a match counts only if none of its characters belongs to approved wording: covered[i] tells, for
    the i-th non-space character of the element, whether it is part of a source string."""
    text = unicodedata.normalize('NFC', item['text'])
    index_of, count = [], 0  # shown-text offset -> index among non-space characters
    for char in text:
        index_of.append(count)
        if not char.isspace():
            count += 1
    found = []
    for kind, words in CLAIM_WORDS.items():
        for word in words:
            for match in word_pattern(word).finditer(text):
                chars = [index_of[i] for i in range(match.start(), match.end()) if not text[i].isspace()]
                if any(i < len(covered) and covered[i] for i in chars):
                    continue
                found.append({
                    'kind': kind, 'word': match.group(0), 'text': text.strip(), 'section': item['section'],
                    'negated_context': negated(text, match.start()),
                    'verdict': None,  # filled by a person: 'claim' | 'not_claim'
                })
    return found


def classify_text(data, doc, report):
    for rule in data['pseudo']:
        report.error('PSEUDO_CONTENT', f'CSS content로 넣은 글자: {rule["selector"]} {{content: {rule["content"]}}} — 검사할 수 없으므로 HTML 글자로 쓰세요.')
    for title in data.get('svgTitles', []):
        report.error('SVG_TEXT', f'SVG 안의 글자(<title>/<desc>): "{title[:30]}" — 글자는 HTML로 쓰세요.')
    for item in data['texts']:
        if item.get('in_svg'):
            report.error('SVG_TEXT', f'SVG 안의 글자(<text>): "{item["text"].strip()[:30]}" — 글자는 HTML로 쓰세요.', item['section'])
    if not doc:
        return
    ratings = {item['rating'] for s in doc.get('sections', []) if s.get('type') == 'review' for item in s['items']}
    review_ids = {s.get('id') for s in doc.get('sections', []) if s.get('type') == 'review'}
    marked = any(item['section'] for item in data['texts'])
    nodes = [norm(item['text']) for item in data['texts']]
    _, seams = joined(data['texts'])
    _, mask, starts = covered_mask(nodes, doc, seams)
    for item, node, start in zip(data['texts'], nodes, starts):
        report.claim_candidates += claim_candidates(item, mask[start:start + len(node)])
        segments = list(uncovered_segments(node, start, mask))
        whole = len(segments) == 1 and segments[0] == node
        for segment in segments:
            shown = item['text'].strip() if whole else segment
            if STARS.match(segment):
                if segment.count('★') not in ratings:
                    report.error('ADDED_STARS', f'후기 rating과 맞지 않는 별 기호: {shown}', item['section'])
                elif marked and item['section'] not in review_ids:
                    report.error('ADDED_STARS', f'후기 구간 밖의 별 기호: {shown}', item['section'])
                continue
            # Order numbers and Q/A count only as an element of their own, never as a piece of a source string.
            if (whole and (ORDINAL.match(segment) or QA.match(segment))) or not re.search(r'[\w가-힣]', segment):
                continue
            if re.search(r'\d', segment):
                report.error('ADDED_NUMBER', f'원문에 없는 숫자가 들어간 글자: "{shown}"', item['section'])
            elif len(segment) > MAX_LABEL_CHARS:
                report.error('ADDED_TEXT', f'원문에 없는 긴 글자: "{shown}" (라벨은 {MAX_LABEL_CHARS}자 이하)', item['section'])
            else:
                report.added_text.append({'text': shown, 'section': item['section']})


def in_order(text: str, seams, sequence) -> bool:
    """Do the keys appear one after another in this order?"""
    position = 0
    for key in sequence:
        found = next((i for i in occurrences(text, key, seams) if i >= position), None)
        if found is None:
            return False
        position = found + len(key)
    return True


def spec_rows_linked(doc, sections, report):
    """Swapping values between two rows keeps every cell count. The varying cells must therefore appear
    row by row (or column by column for a transposed table); if neither order holds, a person checks."""
    for section in doc.get('sections', []):
        table = section.get('spec_table') if section.get('type') == 'spec' else None
        sid = section.get('id')
        if not table or len(table['rows']) < 2 or sid not in sections:
            continue
        text, seams = sections[sid]
        rows = table['rows']
        varying = [i for i in range(len(table['columns'])) if len({norm(row[i]) for row in rows}) > 1]
        by_row = [norm(row[i]) for row in rows for i in varying]
        by_column = [norm(row[i]) for i in varying for row in rows]
        if not (in_order(text, seams, by_row) or in_order(text, seams, by_column)):
            report.warn('SPEC_ROW_LINK', '사양표 칸이 원래 행(또는 열) 순서로 나오지 않습니다. 행끼리 값이 바뀌지 않았는지 사람이 확인하세요.', sid)
            report.visual_checks.append({'text': '사양표 행 연결', 'section': sid, 'why': '칸 순서로 행 연결을 확인할 수 없음 — 원래 사양표와 행별로 대조'})


def coverage(data, doc, report):
    page, page_seams = joined(data['texts'])
    grouped = defaultdict(list)
    for item in data['texts']:
        grouped[item['section']].append(item)
    sections = {sid: joined(items) for sid, items in grouped.items()}
    present = set(sections) - {None}
    # Required items: product name and price anywhere; spec/notice/review items inside their own section,
    # as many times as the source lists them (a spec row cannot be dropped because its value is shown elsewhere).
    # Within a section, longer required strings claim their characters first.
    needed = Counter((label, norm(text), sid) for label, text, sid in required_items(doc))
    shown_text = {norm(t): t for _, t, _ in required_items(doc)}
    section_counts = {}
    for sid in {sid for _, _, sid in needed if sid}:
        if sid in sections:
            text, seams = sections[sid]
            section_counts[sid] = consume_counts(text, [key for _, key, s in needed if s == sid], seams)
    for (label, key, sid), count in needed.items():
        scoped = sid if sid and present else None
        if scoped:
            found = section_counts.get(sid, Counter())[key]
        else:
            found = count_occurrences(page, key, page_seams)
        if found < count:
            where = f'구간 {sid}에 ' if scoped else '페이지에 '
            report.error('MISSING_REQUIRED', f'{label}이(가) {where}{count}번 있어야 하는데 {found}번입니다: "{shown_text[key][:60]}"', scoped)
    staged = staged_count(doc)
    if staged and count_occurrences(page, norm(STAGED_LABEL), page_seams) < staged:
        report.error('MISSING_STAGED_LABEL', f'연출 이미지 {staged}장에 "{STAGED_LABEL}" 표시가 모두 있어야 합니다.')
    # Every other approved string must be on the page too: a rewritten sentence shows up as missing + added text.
    seen = set(shown_text)
    for label, text in source_strings(doc):
        if norm(text) not in seen and not count_occurrences(page, norm(text), page_seams):
            seen.add(norm(text))
            message = f'입력 문구가 페이지에 없습니다(바뀌었거나 빠짐, {label}): "{text[:60]}"'
            if WARN_ONLY_MISSING.search(label):
                report.warn('MISSING_TEXT', message)
            else:
                report.error('MISSING_TEXT', message)
    if not present:
        # Without marks, spec rows and notices cannot be checked in their own section: an error, as the
        # instructions require data-section on every section.
        report.error('NO_SECTION_MARKS', 'data-section 표시가 없어 사양표·구매 안내 위치와 구간별 누락을 확인할 수 없습니다. 각 섹션에 data-section="<id>"를 붙이세요.')
        return
    spec_rows_linked(doc, sections, report)
    for section in doc.get('sections', []):
        if section.get('id') not in present:
            report.warn('MISSING_SECTION', f'data-section="{section.get("id")}"({section.get("type")}) 구간이 페이지에 없습니다.')


def layout_checks(data, report):
    for item in data['texts']:
        text = item['text'].strip()[:30]
        if item['clipped']:
            report.error('CLIPPED_TEXT', f'글자가 잘렸습니다(overflow·말줄임): "{text}"', item['section'])
        if item['offscreen']:
            report.error('OFFSCREEN_TEXT', f'글자가 페이지 밖으로 나갔습니다: "{text}"', item['section'])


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


def local_path(src: str, html_dir: Path, base_url: str | None = None) -> Path:
    """A URL seen by the browser to a local path: the local preview server, file:// URLs
    (percent-encoded, Windows drive letters), or a relative path."""
    if base_url and src.startswith(base_url):
        return html_dir / unquote(urlparse(src).path.lstrip('/'))
    if src.startswith('file:'):
        return Path(url2pathname(urlparse(src).path))
    return html_dir / unquote(src.split('#')[0].split('?')[0])


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder: Path):
    """Serve the page folder on 127.0.0.1 only. Some managed browsers block file:// pages; a loopback
    server works everywhere and keeps every other request blockable."""
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_address[1]}/'


def image_checks(data, doc, html_dir: Path, source_dir: Path, report, base_url: str | None = None):
    allowed = source_images(doc, source_dir) if doc else {}
    used = set()
    for image in data['images']:
        src = image['src']
        if src.startswith('data:'):
            report.error('DATA_IMAGE', 'data: 이미지는 쓸 수 없습니다(입력 사진만 사용).', image['section'])
            continue
        path = local_path(src, html_dir, base_url).resolve()
        if image['broken'] or not path.is_file():
            report.error('IMAGE_MISSING', f'사진을 불러오지 못했습니다: {src}', image['section'])
            continue
        if doc:
            digest = sha(path)
            if digest not in allowed:
                report.error('IMAGE_NOT_IN_SOURCE', f'입력에 없는 사진: {path.name}', image['section'])
            used.add(digest)
        if image['effects']:
            report.error('IMAGE_FILTER', f'사진 색을 바꾸는 효과({"; ".join(image["effects"])}): {path.name}', image['section'])
        if image['opacity'] < 1:
            report.warn('IMAGE_OPACITY', f'사진이 반투명합니다({image["opacity"]:.2f}): {path.name}', image['section'])
        natural, box = image.get('natural'), image.get('box')
        if natural and box and image.get('fit') in ('fill', None) and all(natural) and all(box):
            ratio = (box[0] / box[1]) / (natural[0] / natural[1])
            if abs(ratio - 1) > 0.02:
                report.error('IMAGE_STRETCHED', f'사진 비율이 {ratio:.2f}배로 늘어났습니다(object-fit 없이 크기 지정): {path.name}', image['section'])
    for digest, rel in allowed.items():
        if digest not in used:
            report.warn('IMAGE_UNUSED', f'쓰지 않은 입력 사진: {rel}')


# --- render ---------------------------------------------------------------------------------------

def screenshot(page, height, out: Path, split: int):
    chunk = 4000
    canvas = Image.new('RGB', (PAGE_WIDTH, height), 'white')
    for top in range(0, height, chunk):
        part = page.screenshot(full_page=True, type='png',
                               clip={'x': 0, 'y': top, 'width': PAGE_WIDTH, 'height': min(chunk, height - top)})
        canvas.paste(Image.open(io.BytesIO(part)).convert('RGB'), (0, top))
    files = [out / 'page.jpg', out / 'page-mobile.jpg']
    canvas.save(files[0], quality=92, optimize=True)
    canvas.resize((MOBILE_WIDTH, round(height * MOBILE_WIDTH / PAGE_WIDTH)), Image.LANCZOS).save(files[1], quality=90)
    if split:
        for index, top in enumerate(range(0, height, split), 1):
            name = out / f'page-{index:02d}.jpg'
            canvas.crop((0, top, PAGE_WIDTH, min(height, top + split))).save(name, quality=92, optimize=True)
            files.append(name)
    return files


def git_commit():
    try:
        result = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=Path(__file__).parent, capture_output=True, text=True, timeout=10)
        return result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def run(html_path: Path, source: Path | None = None, out: Path = Path('out'), fonts_dir: Path | None = None, split: int = 0,
        images_dir: Path | None = None) -> dict:
    html_path = html_path.resolve()
    html = html_path.read_text(encoding='utf-8')
    doc = json.loads(source.read_text(encoding='utf-8')) if source else None
    source_dir = Path(images_dir).resolve() if images_dir else (source.resolve().parent if source else html_path.parent)
    out.mkdir(parents=True, exist_ok=True)
    report = Report()
    if doc is None:
        report.warn('NO_SOURCE', '--source가 없어 원문 대조·필수 정보·사진 출처 검사를 하지 않았습니다.')

    static_checks(html, report)
    stage_fonts(html, html_path.parent, fonts_dir or find_fonts_dir())

    blocked = []
    server, base_url = serve(html_path.parent)
    try:
        with sync_playwright() as p:
            executable = chromium_executable(p.chromium.executable_path)
            browser = p.chromium.launch(executable_path=executable, args=['--font-render-hinting=none', '--no-proxy-server'])
            # The submitted page's own scripts never run (inline <script>, onload=...): only the checker's
            # evaluate() calls do. A <script> is still reported as an error by the static check.
            context = browser.new_context(viewport={'width': PAGE_WIDTH, 'height': 1200}, device_scale_factor=1,
                                          java_script_enabled=False)
            page = context.new_page()

            def route(r):
                if r.request.url.startswith((base_url, 'data:')):
                    r.continue_()
                else:
                    blocked.append(r.request.url)
                    r.abort()
            page.route('**/*', route)
            response = page.goto(base_url + quote(html_path.name), wait_until='load')
            if not response or not response.ok:
                raise SystemExit(f'페이지를 열지 못했습니다: {html_path}')
            page.evaluate('document.fonts.ready')
            page.wait_for_timeout(200)
            data = page.evaluate(COLLECT_JS)
            files = screenshot(page, data['height'], out, split)
            chromium_version = browser.version
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    for url in blocked:
        report.error('NETWORK', f'외부 요청 차단: {url}')
    if data['width'] > PAGE_WIDTH:
        report.error('WIDTH', f'페이지 폭이 {data["width"]}px입니다(860px 초과, 가로 스크롤).')
    report.info.update({
        'width': data['width'], 'height': data['height'], 'files': [str(f) for f in files],
        'render_conditions': {
            'render_py_sha256': sha(Path(__file__)), 'git_commit': git_commit(),
            'chromium': chromium_version, 'chromium_path': executable,
            'viewport_width': PAGE_WIDTH, 'device_scale_factor': 1, 'mobile_width': MOBILE_WIDTH,
            'fonts_dir': str(fonts_dir or find_fonts_dir()), 'network': 'blocked', 'served_from': 'http://127.0.0.1 (loopback, page folder only)',
            'page_javascript': 'disabled',
            'fonts_sha256': fonts_hash(fonts_dir or find_fonts_dir()),
            'rendered_at': datetime.now(KST).isoformat(timespec='seconds'),
        },
        'html_sha256': sha(html_path), 'source_sha256': sha(source) if source else None,
    })
    link_neighbours(data['texts'])
    classify_text(data, doc, report)
    if doc:
        coverage(data, doc, report)
    layout_checks(data, report)
    font_checks(data, report)
    contrast_checks(data, report)
    image_checks(data, doc, html_path.parent, source_dir, report, base_url)

    result = report.as_dict()
    (out / 'check-report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


def print_summary(result):
    info = result['info']
    print(f'렌더링: {info["files"][0]} ({PAGE_WIDTH}×{info["height"]}px)')
    print(f'오류 {len(result["errors"])}건, 경고 {len(result["warnings"])}건, 덧붙인 라벨 {len(result["added_text"])}개, '
          f'표현 검토 후보 {len(result["claim_candidates"])}건, 눈으로 확인 {len(result["visual_checks"])}곳')
    for e in result['errors']:
        print(f'  [오류] {e["code"]} {e["section"] or ""} {e["message"]}')
    for w in result['warnings']:
        print(f'  [경고] {w["code"]} {w["section"] or ""} {w["message"]}')
    for c in result['claim_candidates']:
        hint = ' (부정 문맥일 수 있음)' if c['negated_context'] else ''
        print(f'  [검토 후보] {c["kind"]} "{c["word"]}" in "{c["text"][:40]}"{hint}')
    if result['added_text']:
        print('  덧붙인 라벨(사람 확인): ' + ', '.join(f'"{a["text"]}"' for a in result['added_text']))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('html', type=Path)
    parser.add_argument('--source', type=Path, help='승인된 입력 JSON(draft.json / input.json). 없으면 원문 대조를 건너뜁니다.')
    parser.add_argument('--out', type=Path, default=Path('out'))
    parser.add_argument('--fonts-dir', type=Path, default=None)
    parser.add_argument('--split', type=int, default=0, help='이 높이(px)마다 잘라 page-01.jpg…도 저장')
    parser.add_argument('--images-dir', type=Path, help='입력 사진 폴더(기본: --source 파일이 있는 폴더)')
    args = parser.parse_args(argv)
    result = run(args.html, args.source, args.out, args.fonts_dir, args.split, args.images_dir)
    print_summary(result)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
