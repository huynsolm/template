"""Comparison tooling: packages, submission rules, checks, feedback, blind sheet, report.

No AI service, CLI or network is called: answers are fake text. Rendering uses the real Chromium.
Everything is written under tmp_path; committed files are not touched.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'comparison'))

import blind_sheet  # noqa: E402
import build_package  # noqa: E402
import check_run  # noqa: E402
import common  # noqa: E402
import feedback  # noqa: E402
import pilot  # noqa: E402
import report  # noqa: E402
import submit  # noqa: E402
from common import render  # noqa: E402

CREAM = SKILL / 'evals' / 'hand-cream' / 'files'
MODELS = {'claude': ('Model C 1', '기본'), 'chatgpt': ('Model G 1', '추론'), 'gemini': ('Model M 1', '기본')}


# --- helpers --------------------------------------------------------------------------------------

def make_page(doc, image_prefix='', extra='', style=''):
    """A plain page that shows every source string, each in its own element."""
    parts = []
    for section in doc['sections']:
        texts = [text for label, text in render.source_strings({'sections': [section]})]
        imgs = render.image_paths({'sections': [section]})
        body = ''.join(f'<p>{t}</p>' for t in texts)
        body += ''.join(f'<img src="{image_prefix}{name}" style="width:400px;height:auto">' for name in imgs)
        if section['type'] == 'gallery':
            body += '<p>연출 이미지입니다</p>'
        parts.append(f'<section data-section="{section["id"]}">{body}</section>')
    product = doc['product']
    head = f'<p>{product["name"]}</p><p>{product["category"]}</p><p>{product["price"]}</p>'
    return ('<!doctype html><html><head><meta charset="utf-8">'
            '<link rel="stylesheet" href="fonts/pretendard/fonts.css">'
            f'<style>html,body{{margin:0;width:860px;font-family:\'Pretendard\',sans-serif;font-size:26px;color:#222;background:#fff}}'
            f'p{{margin:8px 40px}}{style}</style></head><body>{head}{"".join(parts)}{extra}</body></html>')


def answer(html, before='디자인 브리프입니다.', after='덧붙인 라벨: 없음'):
    return f'{before}\n\n```html\n{html}\n```\n\n{after}\n'


@pytest.fixture
def env(tmp_path):
    packages, runs = tmp_path / 'packages', tmp_path / 'runs'
    build_package.build(CREAM / 'input.json', 'hand-cream', 1, packages)
    config = json.loads((SKILL / 'comparison' / 'pilot-config.json').read_text(encoding='utf-8'))
    config['packages'] = ['hand-cream-v1']
    config['locked_at'] = None
    for key, (model, mode) in MODELS.items():
        config['services'][key].update(model=model, mode=mode)
    config_path = tmp_path / 'pilot-config.json'
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
    doc = json.loads((CREAM / 'input.json').read_text(encoding='utf-8'))
    return {'tmp': tmp_path, 'packages': packages, 'runs': runs, 'config': config_path, 'doc': doc}


def run_submit(env, response_text, service='chatgpt', rep=1, outcome=None, model=None, round_no=1, run_id=None, extra=()):
    path = env['tmp'] / f'answer-{len(list(env["tmp"].glob("answer-*")))}.md'
    path.write_text(response_text, encoding='utf-8')
    model_name, mode = model or MODELS[service]
    args = ['--response', str(path), '--model-shown', model_name, '--mode-shown', mode, '--operator', 'tester',
            '--config', str(env['config']), '--runs', str(env['runs']), '--packages', str(env['packages'])]
    if round_no == 1:
        args += ['--package', 'hand-cream-v1', '--service', service, '--rep', str(rep), '--new-conversation',
                 '--memory', 'off', '--attachments-as-package']
    else:
        args += ['--round', '2', '--run-id', run_id, '--same-conversation']
    if outcome:
        args += ['--outcome', outcome]
    return submit.main(args + list(extra))


def cards(env):
    return [card for _, card in common.iter_runs(env['runs'])]


# --- extraction and fixes -------------------------------------------------------------------------

def test_extract_html_outcomes():
    full = '<!doctype html><html><body>x</body></html>'
    assert common.extract_html(answer(full))[1] == 'ok'
    assert common.extract_html('설명만 있고 코드는 없습니다.')[1] == 'no_html'
    assert common.extract_html('```html\n<!doctype html><html><body>잘린')[1] == 'truncated'
    assert common.extract_html('```html\n<html><body>x</body>\n```')[1] == 'truncated'  # no </html>
    html, outcome, info = common.extract_html(f'앞\n```html\n<html><head></head>\n```\n중간\n```html\n<body></body></html>\n```')
    assert outcome == 'ok' and info['blocks'] == 2 and html.rstrip().endswith('</html>')
    html, outcome, _ = common.extract_html(f'코드 블록 없이 {full} 끝')
    assert outcome == 'ok' and html == full


def test_allowed_fixes_change_paths_only():
    raw = ('<link rel="stylesheet" href="/static/pretendard/fonts.css"><link rel="stylesheet" href="fonts/gowun-batang/fonts.css">'
           '<img src="/mnt/data/cream-hero.png"><img src="cream-detail.png"><img src="other/unknown.png">'
           '<div style="background:url(\'sandbox:/mnt/data/cream-texture.png\')">글자</div>')
    fixed, changes = common.apply_allowed_fixes(raw, ['cream-hero.png', 'cream-detail.png', 'cream-texture.png'])
    assert [c['type'] for c in changes] == ['FONT_PATH', 'IMAGE_PATH', 'IMAGE_PATH']  # document order
    assert 'src="cream-hero.png"' in fixed and "url('cream-texture.png')" in fixed
    assert 'href="fonts/pretendard/fonts.css"' in fixed and 'src="other/unknown.png"' in fixed
    assert fixed.replace('cream-hero.png', '').count('글자') == 1
    assert common.apply_allowed_fixes(raw, ['cream-hero.png', 'cream-detail.png', 'cream-texture.png']) == (fixed, changes)


# --- packages -------------------------------------------------------------------------------------

def test_package_is_one_self_contained_message(env):
    pkg = env['packages'] / 'hand-cream-v1'
    prompt = (pkg / 'PROMPT.md').read_text(encoding='utf-8')
    manifest = json.loads((pkg / 'MANIFEST.json').read_text(encoding='utf-8'))
    for _, text in render.required_strings(env['doc']):
        assert f'- {text}' in prompt
    for name in build_package.REFERENCES:
        assert f'참고 기준 시작: {name}' in prompt
    assert '"name": "가상 데일리 핸드크림"' in prompt and 'portable-v1.1' in prompt
    assert manifest['image_order'] == render.image_paths(env['doc'])
    assert all(common.sha_file(pkg / rel) == digest for rel, digest in manifest['files'].items())
    with pytest.raises(SystemExit, match='버전을 올리세요'):
        build_package.build(CREAM / 'input.json', 'hand-cream', 1, env['packages'])


# --- submission rules -----------------------------------------------------------------------------

def test_model_must_be_locked_and_match(env):
    page = answer(make_page(env['doc']))
    with pytest.raises(SystemExit, match='lock'):
        run_submit(env, page)
    pilot.lock(env['config'])
    with pytest.raises(SystemExit, match='고정한 모델과 다릅니다'):
        run_submit(env, page, model=('Model G 2', '추론'))
    with pytest.raises(SystemExit, match='이미 고정'):
        pilot.lock(env['config'])


def test_round1_is_stored_verbatim_with_recorded_path_fixes(env):
    pilot.lock(env['config'])
    text = answer(make_page(env['doc'], image_prefix='/mnt/data/'))
    run_submit(env, text)
    (card,) = cards(env)
    record = card['rounds']['1']['attempts'][0]
    run_dir = env['runs'] / 'hand-cream-v1' / card['run_id']
    assert (run_dir / 'round-1' / 'response.md').read_text(encoding='utf-8') == text
    assert record['outcome'] == 'ok' and record['outcome_source'] == 'auto'
    changes = json.loads((run_dir / 'round-1' / 'changes.json').read_text(encoding='utf-8'))
    assert {c['type'] for c in changes} == {'IMAGE_PATH'} and record['changes'] == len(changes)
    assert card['model'] == 'Model G 1' and card['memory_and_custom_instructions'] == 'off' and card['attachments_match_package']


def test_failures_are_results_and_only_service_failures_retry(env):
    pilot.lock(env['config'])
    run_submit(env, '오늘 사용량 한도에 도달했습니다.', outcome='usage_limit')
    run_submit(env, '설명만 드립니다.')  # model-side result: final
    assert [c['rounds']['1']['outcome'] for c in sorted(cards(env), key=lambda c: c['slot_attempt'])] == ['usage_limit', 'no_html']
    with pytest.raises(SystemExit, match='이미 1라운드 결과'):
        run_submit(env, answer(make_page(env['doc'])))
    run_submit(env, '```html\n<!doctype html><html><body>잘', service='gemini')
    assert any(c['rounds']['1']['outcome'] == 'truncated' for c in cards(env))
    with pytest.raises(SystemExit, match='완전한 HTML'):
        run_submit(env, answer(make_page(env['doc'])), service='claude', outcome='refused')
    for _ in range(3):
        run_submit(env, '서비스 오류', service='claude', outcome='service_error')
    with pytest.raises(SystemExit, match='3회'):
        run_submit(env, answer(make_page(env['doc'])), service='claude')
    _, rows = pilot.slot_status(env['config'], env['runs'])
    status = {row['slot'].split('|')[0]: row['round1'] for row in rows}
    assert status == {'chatgpt': 'no_html', 'gemini': 'truncated', 'claude': 'stopped'}


def test_round2_continues_the_same_conversation_with_rule_based_feedback(env):
    pilot.lock(env['config'])
    run_submit(env, answer(make_page(env['doc'], style='p.low{color:#ddd}', extra='<p class="low">STEP</p>')))
    run_id = cards(env)[0]['run_id']
    with pytest.raises(SystemExit, match='feedback.py'):
        run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    check_run.check(run_id, env['runs'], env['packages'])
    run_dir = common.find_run(run_id, env['runs'])
    text = feedback.build_feedback(run_dir, env['packages'])
    assert text.startswith('[자동 검사 결과 — feedback-v1]') and '[CONTRAST]' in text and text.rstrip().endswith('다시 보내 주세요.')
    assert 'STEP' in text  # the low-contrast label itself
    with pytest.raises(SystemExit, match='same-conversation'):
        submit.main(['--round', '2', '--run-id', run_id, '--response', str(run_dir / 'round-1' / 'response.md'),
                     '--model-shown', 'Model G 1', '--mode-shown', '추론', '--operator', 't', '--config', str(env['config']),
                     '--runs', str(env['runs']), '--packages', str(env['packages'])])
    run_submit(env, '사용량 한도', round_no=2, run_id=run_id, outcome='usage_limit')
    run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    card = cards(env)[0]
    assert [a['outcome'] for a in card['rounds']['2']['attempts']] == ['usage_limit', 'ok']
    assert card['rounds']['2']['same_conversation'] and card['rounds']['2']['feedback_sha256']
    with pytest.raises(SystemExit, match='이미 2라운드'):
        run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)


def test_feedback_for_missing_html_uses_the_same_layout(env):
    pilot.lock(env['config'])
    run_submit(env, '코드 없이 설명만 드립니다.')
    run_dir = common.find_run(cards(env)[0]['run_id'], env['runs'])
    text = feedback.build_feedback(run_dir, env['packages'])
    assert '1. HTML 코드 블록이 없습니다.' in text and text.rstrip().endswith('다시 보내 주세요.')


# --- checks ---------------------------------------------------------------------------------------

def test_check_renders_raw_and_fixed_and_catches_manual_edits(env):
    pilot.lock(env['config'])
    run_submit(env, answer(make_page(env['doc'], image_prefix='/mnt/data/')))
    run_id = cards(env)[0]['run_id']
    check_run.check(run_id, env['runs'], env['packages'])
    result = cards(env)[0]['rounds']['1']['attempts'][0]['check']
    assert result['integrity'] == []
    assert result['raw']['errors_by_code'].get('IMAGE_MISSING')
    assert result['fixed']['errors'] == 0, result['fixed']
    assert result['render_conditions']['viewport_width'] == 860 and result['render_conditions']['chromium']
    run_dir = common.find_run(run_id, env['runs'])
    mobile = Image.open(run_dir / 'round-1' / 'check' / 'fixed' / 'page-mobile.jpg')
    assert mobile.width == 390
    page = run_dir / 'round-1' / 'page.html'
    page.write_text(page.read_text(encoding='utf-8').replace('font-size:26px', 'font-size:30px'), encoding='utf-8')
    check_run.check(run_id, env['runs'], env['packages'], force=True)
    result = cards(env)[0]['rounds']['1']['attempts'][0]['check']
    assert any('수작업 변경' in p for p in result['integrity']) and result['fixed'] is None


def test_checker_flags_clipping_stretching_and_strict_labels(env, tmp_path):
    work = tmp_path / 'page'
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    extra = ('<section data-section="extra"><span class="lab">구조</span>'
             '<div class="box"><span>가상 데일리 핸드크림</span></div>'
             '<img src="cream-hero.png" style="width:600px;height:200px">'
             '<span>보습 효과</span><span>미백 기능성 제품이 아닙니다</span><span>최고 품질</span></section>')
    style = '.box{width:60px;height:40px;overflow:hidden;white-space:nowrap}'
    (work / 'page.html').write_text(make_page(json.loads((CREAM / 'input.json').read_text(encoding='utf-8')),
                                              extra=extra, style=style), encoding='utf-8')
    result = render.run(work / 'page.html', CREAM / 'input.json', tmp_path / 'out')
    codes = {e['code'] for e in result['errors']}
    assert {'CLIPPED_TEXT', 'IMAGE_STRETCHED'} <= codes
    assert 'BANNED_WORD' not in codes and 'ADDED_TEXT' not in codes
    added = {a['text'] for a in result['added_text']}
    assert {'구조', '보습 효과', '미백 기능성 제품이 아닙니다', '최고 품질'} <= added
    candidates = {(c['word'], c['negated_context']) for c in result['claim_candidates']}
    assert ('보습', False) in candidates and ('효과', False) in candidates and ('미백', True) in candidates and ('최고', False) in candidates
    assert all(c['verdict'] is None for c in result['claim_candidates'])
    # Approved source text with an efficacy word (spec note "미백·주름 개선 기능성 화장품이 아닙니다") is not a candidate.
    assert not any('화장품이 아닙니다' in c['text'] for c in result['claim_candidates'])


# --- blind sheet and report -----------------------------------------------------------------------

def finished_runs(env):
    pilot.lock(env['config'])
    for service in MODELS:
        run_submit(env, answer(make_page(env['doc'])), service=service)
    check_run.check(None, env['runs'], env['packages'])


def test_blind_sheet_hides_services_and_keeps_the_key_outside(env):
    finished_runs(env)
    out = env['tmp'] / 'blind' / 'pilot-1-round-1'
    out, key_path, sheet = blind_sheet.make_sheet(1, out, env['runs'], env['config'], env['packages'])
    assert key_path.parent == out.parent and not key_path.is_relative_to(out)
    exposed = '\n'.join(p.name for p in out.rglob('*')) + (out / 'index.html').read_text(encoding='utf-8')
    for key, (model, _) in MODELS.items():
        assert key not in exposed.lower() and model not in exposed
    for card in cards(env):
        assert card['run_id'] not in exposed
    assert len({i['code'] for i in sheet['items']}) == 3
    key = json.loads(key_path.read_text(encoding='utf-8'))
    assert {v['service'] for v in key['codes'].values()} == set(MODELS)
    with pytest.raises(SystemExit, match='덮어쓰지'):
        blind_sheet.make_sheet(1, out, env['runs'], env['config'], env['packages'])


def test_report_keeps_checks_and_ratings_apart(env):
    finished_runs(env)
    out = env['tmp'] / 'blind' / 's1'
    _, key_path, sheet = blind_sheet.make_sheet(1, out, env['runs'], env['config'], env['packages'])
    ratings = {'sheet_id': sheet['sheet_id'], 'round': 1, 'rater': '사용자', 'complete': True,
               'ratings': [{'code': item['code'], 'package': item['package'], 'scores': {c[0]: 3 + i % 2 for c in blind_sheet.CRITERIA},
                            'rank': i + 1, 'usability': 'with_edits', 'comment': ''} for i, item in enumerate(sheet['items'])]}
    rating_file = env['tmp'] / 'ratings.json'
    rating_file.write_text(json.dumps(ratings, ensure_ascii=False), encoding='utf-8')
    text = report.build_report(env['config'], env['runs'], [rating_file], [key_path])
    assert '단일 평가자' in text and '모델 자체의 절대 성능을 뜻하지 않습니다' in text
    assert '합산' in text and '총점' not in text
    assert '## 1라운드' in text and '## 2라운드' in text and '평가 결과가 아직 없습니다' in text
    for key in MODELS:
        assert f'| {key} | 1 |' in text
