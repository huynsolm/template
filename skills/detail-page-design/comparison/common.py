"""Shared rules for the design comparison: outcomes, retries, HTML extraction, allowed mechanical fixes."""
import hashlib
import json
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / 'scripts'))
import render  # noqa: E402  (skill checker: source_strings, required_strings, run, ...)

KST = timezone(timedelta(hours=9))
RUNS = HERE / 'runs'
PACKAGES = HERE / 'packages'
CONFIG = HERE / 'pilot-config.json'

# Outcome of one attempt. Model-side outcomes are final results of the slot and are never retried;
# service-side failures (usage limit, service error) may be retried, up to MAX_ATTEMPTS per slot-round.
OUTCOMES = {
    'ok': '정상 출력',
    'no_html': 'HTML 없음',
    'truncated': '응답 잘림(</html> 없음)',
    'refused': '생성 거부',
    'usage_limit': '사용량 한도',
    'service_error': '서비스 오류',
}
RETRYABLE = {'usage_limit', 'service_error'}
OPERATOR_OUTCOMES = {'refused', 'usage_limit', 'service_error'}  # cannot be detected from the text
MAX_ATTEMPTS = 3  # first try + 2 retries

# The only edits allowed between page.raw.html and page.html. Anything else is not done.
ALLOWED_FIXES = {
    'IMAGE_PATH': '사진 경로의 폴더 부분을 지워 패키지 파일 이름으로 맞춤(파일 이름은 같아야 함)',
    'FONT_PATH': '글꼴 link 경로를 fonts/<id>/fonts.css로 맞춤(id는 허용 글꼴이어야 함)',
}


def now():
    return datetime.now(KST).isoformat(timespec='seconds')


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path: Path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def new_run_id(existing) -> str:
    while True:
        run_id = 'r-' + ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(6))
        if run_id not in existing:
            return run_id


# --- HTML extraction ------------------------------------------------------------------------------

# CommonMark: the info string of a backtick fence may not contain a backtick, so a line such as
# "```html``` 형식으로 작성했습니다" is text, not an opening fence.
OPEN_FENCE = re.compile(r'^[ \t]*(?:(`{3,})[ \t]*([\w+-]*)[^`\n]*|(~{3,})[ \t]*([\w+-]*)[^\n]*)$')
HTML_START = re.compile(r'\s*<(!doctype|html|head|body|style|section|div|main|header)', re.I)


def code_blocks(text: str):
    """Fenced code blocks in order: (language, body, closed). Line based, so CRLF and fences of any
    language pair up correctly (a closing fence is never taken for the next opening one)."""
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    blocks, i = [], 0
    while i < len(lines):
        opened = OPEN_FENCE.match(lines[i])
        if not opened:
            i += 1
            continue
        fence = opened.group(1) or opened.group(3)
        lang = (opened.group(2) if opened.group(1) else opened.group(4)).lower()
        body, i, closed = [], i + 1, False
        while i < len(lines):
            if re.match(rf'^[ \t]*{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$', lines[i]):
                closed = True
                i += 1
                break
            body.append(lines[i])
            i += 1
        blocks.append((lang, '\n'.join(body), closed))
    return blocks


def is_document(html: str) -> bool:
    return bool(re.search(r'<html\b', html, re.I) and re.search(r'</html\s*>', html, re.I))


def extract_html(text: str):
    """Mechanically pull the HTML out of a chat answer. Returns (html | None, outcome, info).

    Rule: fenced blocks marked html, or starting with an HTML tag. If exactly one of them is a whole
    document (<html> … </html>), it alone is the page and short example snippets are left out;
    otherwise the blocks are joined in order with a newline. Without fences, the text from <!doctype
    or <html to </html>. A missing </html> or an unclosed fence means the answer was cut off.
    """
    html_blocks = [(body, closed) for lang, body, closed in code_blocks(text)
                   if lang == 'html' or (not lang and HTML_START.match(body))]
    info = {'blocks': len(html_blocks), 'unclosed_fence': any(not closed for _, closed in html_blocks), 'used': 'joined'}
    documents = [(body, closed) for body, closed in html_blocks if is_document(body)]
    if len(documents) == 1:
        html, unclosed = documents[0][0], not documents[0][1]
        info['used'] = 'single_document'
    elif html_blocks:
        html, unclosed = '\n'.join(body for body, _ in html_blocks), info['unclosed_fence']
    else:
        start = re.search(r'<!doctype html|<html', text, re.I)
        if not start:
            return None, 'no_html', info
        end = re.search(r'</html\s*>', text[start.start():], re.I)
        html = text[start.start(): start.start() + end.end()] if end else text[start.start():]
        unclosed, info['used'] = False, 'unfenced'
    complete = bool(re.search(r'</html\s*>', html, re.I)) and not unclosed
    return html, 'ok' if complete else 'truncated', info


# --- allowed mechanical fixes ---------------------------------------------------------------------

REMOTE = re.compile(r'^(?:[a-z][a-z0-9+.-]*:)?//|^(?:https?|data|blob):', re.I)


def apply_allowed_fixes(raw: str, image_names):
    """Deterministic: the same raw HTML always gives the same page.html and change list.

    Only real resource references are touched: src / srcset / SVG <image href> / stylesheet <link href>
    attributes inside tags, and url(...) in <style> blocks and style="..." attributes. Text on the page
    (even text that looks like src="..."), HTML comments, remote (http, https, //), data: and blob:
    values are left byte for byte, so their errors stay visible.
    """
    changes = []
    names = set(image_names)

    def image_value(value):
        if REMOTE.match(value.strip()):
            return value
        base = re.split(r'[/\\]', value.split('?')[0].split('#')[0])[-1]
        if base in names and value != base:
            changes.append({'type': 'IMAGE_PATH', 'before': value, 'after': base, 'reason': ALLOWED_FIXES['IMAGE_PATH']})
            return base
        return value

    def font_value(value):
        if REMOTE.match(value.strip()):
            return value
        found = re.search(rf'({"|".join(render.FONT_IDS)})/fonts\.css$', value)
        target = f'fonts/{found.group(1)}/fonts.css' if found else None
        if target and value != target:
            changes.append({'type': 'FONT_PATH', 'before': value, 'after': target, 'reason': ALLOWED_FIXES['FONT_PATH']})
            return target
        return value

    def css_urls(css):
        def urls(chunk):
            return re.sub(r'(url\(\s*["\']?)([^"\')]+)(["\']?\s*\))',
                          lambda m: m.group(1) + image_value(m.group(2)) + m.group(3), chunk, flags=re.I)
        # CSS comments stay byte for byte, like HTML comments.
        return ''.join(part if part.startswith('/*') else urls(part) for part in re.split(r'(/\*.*?\*/)', css, flags=re.S))

    def srcset(value):
        # A srcset with a remote or data: candidate (whose URL may contain commas) is left as it is. Otherwise
        # only the URL characters of each candidate change; spaces and descriptors are kept.
        if re.search(r'(^|,)\s*(?:[a-z][a-z0-9+.-]*:|//)', value, re.I):
            return value
        return re.sub(r'(^|,)(\s*)([^\s,]+)', lambda m: m.group(1) + m.group(2) + image_value(m.group(3)), value)

    def tag(token):
        name = re.match(r'<\s*([a-zA-Z][\w:-]*)', token).group(1).lower()

        def attribute(m):
            prefix, attr = m.group(1), m.group(2).lower()
            quote, value = (m.group(3), m.group(4)) if m.group(3) else ('', m.group(5))
            if attr == 'src':
                value = image_value(value)
            elif attr == 'srcset':
                value = srcset(value)
            elif attr in ('href', 'xlink:href') and name == 'image':
                value = image_value(value)
            elif attr == 'href' and name == 'link':
                value = font_value(value)
            elif attr == 'style':
                value = css_urls(value)
            return f'{prefix}{quote}{value}{quote}'

        # Quoted values, or unquoted ones (<img src=/x/a.png>) as HTML allows.
        return re.sub(r'(\s(src|srcset|href|xlink:href|style)\s*=\s*)(?:(["\'])(.*?)\3|([^\s"\'=<>`]+))',
                      attribute, token, flags=re.I | re.S)

    def fix(part):
        out, pos = [], 0
        for m in re.finditer(r'<style\b[^>]*>.*?</style\s*>|<[a-zA-Z][^<>]*>', part, flags=re.I | re.S):
            out.append(part[pos:m.start()])
            token = m.group(0)
            out.append(css_urls(token) if token[:6].lower() == '<style' else tag(token))
            pos = m.end()
        out.append(part[pos:])
        return ''.join(out)

    pieces = re.split(r'(<!--.*?-->)', raw, flags=re.S)
    fixed = ''.join(piece if piece.startswith('<!--') else fix(piece) for piece in pieces)
    return fixed, changes


# --- config and runs ------------------------------------------------------------------------------

def load_config(path: Path = CONFIG):
    config = read_json(path)
    return config, sha_text(json.dumps(config, ensure_ascii=False, sort_keys=True))


def package_dir(name: str, packages: Path = PACKAGES) -> Path:
    path = packages / name
    if not (path / 'MANIFEST.json').is_file():
        raise SystemExit(f'패키지가 없습니다: {path}')
    return path


def package_images(pkg: Path):
    return [p.name for p in sorted((pkg / 'images').iterdir())] if (pkg / 'images').is_dir() else []


def iter_runs(runs: Path = RUNS, pilot_id: str | None = None):
    """Runs, optionally only those of one pilot (several pilots may share a runs folder)."""
    for card in sorted(runs.glob('*/*/run-card.json')):
        data = read_json(card)
        if pilot_id is None or data.get('pilot_id') == pilot_id:
            yield card.parent, data


def find_run(run_id: str, runs: Path = RUNS) -> Path:
    for run_dir, card in iter_runs(runs):
        if card['run_id'] == run_id:
            return run_dir
    raise SystemExit(f'run_id를 찾지 못했습니다: {run_id}')


def slot_key(card) -> str:
    return f'{card["service"]}|{card["package"]}|rep{card["rep"]}'


def slot_runs(runs: Path, service: str, package: str, rep: int, pilot_id: str | None = None):
    return sorted(((d, c) for d, c in iter_runs(runs, pilot_id)
                   if c['service'] == service and c['package'] == package and c['rep'] == rep),
                  key=lambda item: item[1]['created_at'])


def attempt_dir(run_dir: Path, card, round_no: int) -> Path | None:
    """Folder of the latest attempt of a round (round 1: one attempt per run; round 2: retries in the same conversation)."""
    data = card['rounds'].get(str(round_no))
    if not data:
        return None
    return run_dir / data['attempts'][-1]['dir']
