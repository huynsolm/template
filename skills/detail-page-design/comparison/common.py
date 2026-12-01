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

FENCE = re.compile(r'```[ \t]*(html|HTML)?[ \t]*\n(.*?)(```|\Z)', re.S)


def extract_html(text: str):
    """Mechanically pull the HTML out of a chat answer. Returns (html | None, outcome, info).

    Rule: every fenced block that is marked html or starts with an HTML tag, joined in order with a
    newline. Without fences, the text from <!doctype or <html to </html>. A missing </html> means
    the answer was cut off.
    """
    blocks, unclosed = [], False
    for match in FENCE.finditer(text):
        lang, body, end = match.groups()
        if lang or re.match(r'\s*<(!doctype|html|head|body|style|section|div)', body, re.I):
            blocks.append(body)
            unclosed = unclosed or end != '```'
    if blocks:
        html = '\n'.join(blocks)
    else:
        start = re.search(r'<!doctype html|<html', text, re.I)
        if not start:
            return None, 'no_html', {'blocks': 0}
        end = re.search(r'</html\s*>', text[start.start():], re.I)
        html = text[start.start(): start.start() + end.end()] if end else text[start.start():]
    complete = bool(re.search(r'</html\s*>', html, re.I)) and not unclosed
    return html, 'ok' if complete else 'truncated', {'blocks': len(blocks), 'unclosed_fence': unclosed}


# --- allowed mechanical fixes ---------------------------------------------------------------------

def apply_allowed_fixes(raw: str, image_names):
    """Deterministic: the same raw HTML always gives the same page.html and change list."""
    changes = []
    names = set(image_names)

    def image(match):
        prefix, value, suffix = match.group(1), match.group(2), match.group(3)
        base = re.split(r'[/\\]', value.split('?')[0])[-1]
        if base in names and value != base:
            changes.append({'type': 'IMAGE_PATH', 'before': value, 'after': base, 'reason': ALLOWED_FIXES['IMAGE_PATH']})
            return prefix + base + suffix
        return match.group(0)

    fixed = re.sub(r'(\bsrc\s*=\s*["\'])([^"\']+)(["\'])', image, raw, flags=re.I)
    fixed = re.sub(r'(url\(\s*["\']?)([^"\')]+)(["\']?\s*\))', image, fixed, flags=re.I)

    def font(match):
        prefix, value, suffix = match.groups()
        found = re.search(rf'({"|".join(render.FONT_IDS)})/fonts\.css$', value)
        target = f'fonts/{found.group(1)}/fonts.css' if found else None
        if target and value != target:
            changes.append({'type': 'FONT_PATH', 'before': value, 'after': target, 'reason': ALLOWED_FIXES['FONT_PATH']})
            return prefix + target + suffix
        return match.group(0)

    fixed = re.sub(r'(<link\b[^>]*href\s*=\s*["\'])([^"\']+)(["\'])', font, fixed, flags=re.I)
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


def iter_runs(runs: Path = RUNS):
    for card in sorted(runs.glob('*/*/run-card.json')):
        yield card.parent, read_json(card)


def find_run(run_id: str, runs: Path = RUNS) -> Path:
    for run_dir, card in iter_runs(runs):
        if card['run_id'] == run_id:
            return run_dir
    raise SystemExit(f'run_id를 찾지 못했습니다: {run_id}')


def slot_key(card) -> str:
    return f'{card["service"]}|{card["package"]}|rep{card["rep"]}'


def slot_runs(runs: Path, service: str, package: str, rep: int):
    return sorted(((d, c) for d, c in iter_runs(runs)
                   if c['service'] == service and c['package'] == package and c['rep'] == rep),
                  key=lambda item: item[1]['created_at'])


def attempt_dir(run_dir: Path, card, round_no: int) -> Path | None:
    """Folder of the latest attempt of a round (round 1: one attempt per run; round 2: retries in the same conversation)."""
    data = card['rounds'].get(str(round_no))
    if not data:
        return None
    return run_dir / data['attempts'][-1]['dir']
