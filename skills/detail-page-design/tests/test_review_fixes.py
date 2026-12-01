"""Regressions for the independent review (SKILL_REVIEW_GEMINI.md, findings #1–#19).

Each test reproduces a reported case. No AI service or network is called; rendering uses the real
Chromium; everything is written under tmp_path.
"""
import json
import shutil

import pytest

from test_comparison import (CREAM, MODELS, answer, blind_sheet, build_package, cards, check_run, common, env,  # noqa: F401
                             feedback, make_page, pilot, render, report, run_submit, submit)

DOC = json.loads((CREAM / 'input.json').read_text(encoding='utf-8'))


def render_page(tmp_path, html, folder='page'):
    work = tmp_path / folder
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    (work / 'page.html').write_text(html, encoding='utf-8')
    return render.run(work / 'page.html', CREAM / 'input.json', tmp_path / f'out-{folder}')


def codes(result):
    return {e['code'] for e in result['errors']}


# #1 file:// paths with percent-encoding (Korean / spaces)
def test_images_in_a_korean_folder_with_spaces_are_found(tmp_path):
    result = render_page(tmp_path, make_page(DOC), folder='작업 폴더')
    assert 'IMAGE_MISSING' not in codes(result), result['errors']
    assert common.render.local_path('file:///C:/%EC%9E%91%EC%97%85/a.png', tmp_path).name == 'a.png'


# #2, #15 code block extraction
def test_extraction_handles_crlf_other_languages_and_example_snippets():
    crlf = '```html\r\n<html><head></head>\r\n```\r\n중간 설명\r\n```html\r\n<body></body></html>\r\n```'
    html, outcome, info = common.extract_html(crlf)
    assert outcome == 'ok' and info['blocks'] == 2 and '```' not in html and '중간' not in html
    css_first = '```css\na{color:red}\n```\n설명\n```html\n<html><head></head>\n```\n```html\n<body>ok</body></html>\n```'
    html, outcome, info = common.extract_html(css_first)
    assert outcome == 'ok' and info['blocks'] == 2 and 'color:red' not in html and '```' not in html
    snippet = '예시:\n```html\n<div>snippet</div>\n```\n전체:\n```html\n<!doctype html><html><body>main</body></html>\n```'
    html, outcome, info = common.extract_html(snippet)
    assert outcome == 'ok' and info['used'] == 'single_document' and 'snippet' not in html
    assert common.extract_html('```html\r\n<!doctype html><html><body>잘')[1] == 'truncated'


# #3, #10 rejected submissions leave nothing behind; stricter outcome and message rules
def test_a_rejected_submission_can_be_sent_again(env):
    pilot.lock(env['config'])
    full = answer(make_page(env['doc']))
    with pytest.raises(SystemExit, match='정상 출력'):
        run_submit(env, full, outcome='service_error')  # complete HTML is never a service failure
    assert not list(env['runs'].glob('*/*')) if env['runs'].exists() else True
    run_submit(env, full)
    run_id = cards(env)[0]['run_id']
    check_run.check(run_id, env['runs'], env['packages'])
    feedback.build_feedback(common.find_run(run_id, env['runs']))
    with pytest.raises(SystemExit, match='정상 출력'):
        run_submit(env, full, round_no=2, run_id=run_id, outcome='refused')
    with pytest.raises(SystemExit, match='추가 요청 0회'):
        run_submit(env, full, round_no=2, run_id=run_id, extra=['--extra-messages', '2'])
    run_submit(env, full, round_no=2, run_id=run_id)  # no FileExistsError
    assert cards(env)[0]['rounds']['2']['outcome'] == 'ok'
    with pytest.raises(SystemExit, match='이미 2라운드'):
        feedback.build_feedback(common.find_run(run_id, env['runs']))


# #4 XML namespaces and comments are not external requests
def test_svg_namespace_and_comments_are_not_external_urls(tmp_path):
    extra = ('<section data-section="x"><svg xmlns="http://www.w3.org/2000/svg" width="24" height="24">'
             '<title>아이콘</title><circle cx="12" cy="12" r="10"/></svg></section><!-- https://example.com/note -->')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    assert 'EXTERNAL_URL' not in codes(result)
    assert not any(a['text'] == '아이콘' for a in result['added_text'])  # SVG <title> is not page text
    result = render_page(tmp_path, make_page(DOC, extra='<img src="https://example.com/a.png">'), folder='ext')
    assert 'EXTERNAL_URL' in codes(result)


# #5 standalone numbers and "No. 1" are not order numbers
def test_standalone_numbers_and_rank_words_are_caught(tmp_path):
    extra = '<section data-section="x"><span>No. 1</span><span>50</span><span>%</span><span>99</span><span>01</span></section>'
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    numbers = [e['message'] for e in result['errors'] if e['code'] == 'ADDED_NUMBER']
    assert any('No. 1' in m for m in numbers) and any('"50"' in m for m in numbers) and any('"99"' in m for m in numbers)
    assert not any('"01"' in m for m in numbers)
    words = {c['word'] for c in result['claim_candidates']}
    assert {'No.1', '%'} <= words  # matched on the text with spaces removed


# #6 opacity and modern colour syntax are part of the contrast check
def test_opacity_and_oklch_low_contrast_are_errors(tmp_path):
    extra = ('<section data-section="x"><span style="color:#000;opacity:.15;font-size:40px">02</span>'
             '<p style="color:oklch(0.95 0 0);background:#fff">STEP</p></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    contrast = [e['message'] for e in result['errors'] if e['code'] == 'CONTRAST']
    assert any('"02"' in m for m in contrast) and any('"STEP"' in m for m in contrast)


# #7 rewritten copy and dropped spec rows
def test_rewritten_headline_and_dropped_spec_row_are_errors(tmp_path):
    html = make_page(DOC).replace('<p>가방 속에 두고 수시로 바르는 핸드크림</p>', '<p>하루 종일 촉촉한 핸드크림</p>')
    html = html.replace('<p>용량</p><p>50 mL</p>', '', 1)  # spec row; the stats section still shows both
    assert html.count('<p>50 mL</p>') == 1
    result = render_page(tmp_path, html)
    missing = [e for e in result['errors'] if e['code'] == 'MISSING_TEXT']
    assert any('가방 속에' in e['message'] for e in missing)
    required = [e for e in result['errors'] if e['code'] == 'MISSING_REQUIRED']
    assert any(e['section'] == 'spec-1' and '50 mL' in e['message'] for e in required)


# #8 a tampered answer is neither rendered nor rated
def test_tampered_raw_is_not_rendered_or_put_on_the_sheet(env):
    pilot.lock(env['config'])
    for service in MODELS:
        run_submit(env, answer(make_page(env['doc'])), service=service)
    target = cards(env)[0]['run_id']
    raw = common.find_run(target, env['runs']) / 'round-1' / 'page.raw.html'
    raw.write_text(raw.read_text(encoding='utf-8').replace('핸드크림', 'X'), encoding='utf-8')
    check_run.check(None, env['runs'], env['packages'])
    record = next(c for c in cards(env) if c['run_id'] == target)['rounds']['1']['attempts'][0]
    assert record['check']['integrity'] and record['check']['raw'] is None and record['check']['fixed'] is None
    _, key_path, sheet = blind_sheet.make_sheet(1, env['tmp'] / 'blind' / 's', env['runs'], env['config'])
    key = json.loads(key_path.read_text(encoding='utf-8'))
    assert target not in {v['run_id'] for v in key['codes'].values()} and len(sheet['items']) == 2
    # missing files are reported, not a crash
    (common.find_run(target, env['runs']) / 'round-1' / 'response.md').unlink()
    check_run.check(target, env['runs'], env['packages'], force=True)


# #9 only local paths are rewritten
def test_allowed_fixes_leave_remote_urls_and_comments_alone():
    raw = ('<link rel="stylesheet" href="https://cdn.example.com/pretendard/fonts.css">'
           '<img src="https://example.com/x/cream-hero.png"><img src="sandbox:/mnt/data/cream-detail.png">'
           '<!-- <img src="/mnt/data/cream-texture.png"> -->')
    fixed, changes = common.apply_allowed_fixes(raw, ['cream-hero.png', 'cream-detail.png', 'cream-texture.png'])
    assert [c['after'] for c in changes] == ['cream-detail.png']
    assert 'https://example.com/x/cream-hero.png' in fixed and 'https://cdn.example.com/pretendard/fonts.css' in fixed
    assert '/mnt/data/cream-texture.png' in fixed


# #10 runs of another pilot in the same folder are kept apart
def test_other_pilots_in_the_same_runs_folder_are_ignored(env):
    pilot.lock(env['config'])
    run_submit(env, '사용량 한도', outcome='usage_limit')
    card_path = next(env['runs'].glob('*/*/run-card.json'))
    data = json.loads(card_path.read_text(encoding='utf-8'))
    data['pilot_id'] = 'pilot-0'
    card_path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    _, rows = pilot.slot_status(env['config'], env['runs'])
    assert all(row['attempts'] == 0 for row in rows)


# #11 report keeps every service-side failure; status shows a stopped round 2
def test_report_counts_retried_failures_and_pending_claims(env):
    pilot.lock(env['config'])
    run_submit(env, '서비스 오류', outcome='service_error')
    run_submit(env, answer(make_page(env['doc'], extra='<section data-section="x"><span>최고</span></section>')))
    check_run.check(None, env['runs'], env['packages'])
    run_id = next(c for c in cards(env) if c['rounds']['1']['outcome'] == 'ok')['run_id']
    feedback.build_feedback(common.find_run(run_id, env['runs']))
    for _ in range(3):
        run_submit(env, '사용량 한도', round_no=2, run_id=run_id, outcome='usage_limit')
    text = report.build_report(env['config'], env['runs'])
    assert '서비스 오류 1' in text and '판정 대기' in text
    _, rows = pilot.slot_status(env['config'], env['runs'])
    assert next(r for r in rows if r['run_id'] == run_id)['round2'] == 'stopped'


# #12 colour effects on wrappers, nested CSS content
def test_wrapper_filters_and_nested_css_content(tmp_path):
    style = ('.tint{filter:hue-rotate(90deg)}.shadow{filter:drop-shadow(0 4px 8px rgba(0,0,0,.2))}'
             '@media screen{.claim::before{content:"1위 특가"}}')
    html = make_page(DOC, style=style).replace('<img src="cream-hero.png"', '<span class="tint"><img src="cream-hero.png"', 1)
    html = html.replace('<img src="cream-texture.png" style="width:400px;height:auto">',
                        '<span class="shadow"><img src="cream-texture.png" style="width:400px;height:auto"></span>', 1)
    html = html.replace('</body>', '<span class="claim"></span></body>')
    result = render_page(tmp_path, html)
    filters = [e['message'] for e in result['errors'] if e['code'] == 'IMAGE_FILTER']
    assert any('cream-hero.png' in m for m in filters) and not any('cream-texture.png' in m for m in filters)
    assert 'PSEUDO_CONTENT' in codes(result)


# #13 image descriptions and the staged label
def test_alt_text_is_optional_and_staged_label_is_not_designer_text(tmp_path):
    result = render_page(tmp_path, make_page(DOC))
    assert not any('alt' in w['message'] for w in result['warnings'] + result['errors'])
    assert not any(a['text'] == '연출 이미지입니다' for a in result['added_text'])


# #14 the package message lists words, not regular expressions
def test_package_prompt_lists_plain_claim_words(tmp_path):
    pkg = build_package.build(CREAM / 'input.json', 'hand-cream', 9, tmp_path)
    prompt = (pkg / 'PROMPT.md').read_text(encoding='utf-8')
    assert 'No. 1' in prompt and 'No.?s*1' not in prompt and '\\' not in prompt.split('## 출력 규격')[0]


# #16 cut-off answers get their fixed line only
def test_feedback_for_truncated_answers_is_the_fixed_line(env):
    pilot.lock(env['config'])
    run_submit(env, '```html\n<!doctype html><html><body><p>가상 데일리 핸드크림</p>')
    run_id = cards(env)[0]['run_id']
    check_run.check(run_id, env['runs'], env['packages'])
    text = feedback.build_feedback(common.find_run(run_id, env['runs']))
    assert '1. HTML이 </html> 전에 끊겼습니다.' in text and '2.' not in text


# #18 stars must match a rating; verdict typos and duplicate rating files
def test_stars_verdicts_and_duplicate_ratings(env, tmp_path):
    doc = dict(DOC, sections=DOC['sections'] + [{'id': 'review-1', 'type': 'review', 'items': [
        {'text': '가상 후기 문장입니다.', 'rating': 4, 'source': '테스트 작성자', 'permission_confirmed': True}]}])
    source = tmp_path / 'input.json'
    source.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    work = tmp_path / 'stars'
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    (work / 'page.html').write_text(make_page(doc, extra='<section data-section="review-1"><span>★★★★★</span></section>'), encoding='utf-8')
    result = render.run(work / 'page.html', source, tmp_path / 'out')
    assert 'ADDED_STARS' in codes(result)

    pilot.lock(env['config'])
    for service in MODELS:
        run_submit(env, answer(make_page(env['doc'], extra='<section data-section="x"><span>최고</span></section>')), service=service)
    check_run.check(None, env['runs'], env['packages'])
    attempt = common.find_run(cards(env)[0]['run_id'], env['runs']) / 'round-1'
    (attempt / 'claim-verdicts.json').write_text(json.dumps({'verdicts': [{'index': 0, 'verdict': 'not-claim'}]}), encoding='utf-8')
    _, key_path, sheet = blind_sheet.make_sheet(1, env['tmp'] / 'blind' / 's', env['runs'], env['config'])
    files = []
    for n, stamp in enumerate(['2026-12-01T10:00:00Z', '2026-12-01T11:00:00Z']):
        data = {'sheet_id': sheet['sheet_id'], 'round': 1, 'rater': '사용자', 'complete': True, 'submitted_at': stamp,
                'ratings': [{'code': i['code'], 'package': i['package'], 'scores': {c[0]: 2 + n for c in blind_sheet.CRITERIA},
                             'rank': k + 1, 'usability': 'as_is', 'comment': ''} for k, i in enumerate(sheet['items'])]}
        path = env['tmp'] / f'r{n}.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        files.append(path)
    text = report.build_report(env['config'], env['runs'], files, [key_path])
    assert '알 수 없는 판정값 1건' in text
    assert '| claude | 1 | 3 (3–3)' in text  # the later file only, counted once


# --- Codex review (SKILL_REVIEW_CODEX.md) ---------------------------------------------------------

VENT = CREAM.parents[1] / 'rich-ventilation-box' / 'files'


def render_doc(tmp_path, files, html, folder):
    work = tmp_path / folder
    work.mkdir()
    for image in files.glob('*.png'):
        shutil.copy2(image, work / image.name)
    (work / 'page.html').write_text(html, encoding='utf-8')
    return render.run(work / 'page.html', files / 'input.json', tmp_path / f'out-{folder}')


# C-1 managed browsers that block file:// — pages are served on 127.0.0.1 and file:// is never loaded
def test_pages_are_served_on_loopback_and_file_urls_are_blocked(tmp_path):
    result = render_page(tmp_path, make_page(DOC))
    assert result['info']['render_conditions']['served_from'].startswith('http://127.0.0.1')
    assert 'IMAGE_MISSING' not in codes(result)
    outside = (CREAM / 'cream-hero.png').resolve().as_uri()
    result = render_page(tmp_path, make_page(DOC, extra=f'<img src="{outside}">'), folder='file-url')
    # The browser refuses file:// from an http page (or our route blocks it): never loaded, always an error.
    assert any(e['code'] in ('NETWORK', 'IMAGE_MISSING') and outside in e['message'] for e in result['errors'])


# C-2 a changed number that contains the source number ("3개" -> "13개", "2.4 kg" -> "12.4 kg")
@pytest.mark.parametrize('before, after', [('3개', '13개'), ('2.4 kg', '12.4 kg'), ('320 mm', '3200 mm')])
def test_numbers_changed_around_a_source_value_are_errors(tmp_path, before, after):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    html = make_page(doc)
    assert f'<p>{before}</p>' in html
    html = html.replace(f'<p>{before}</p>', f'<p>{after}</p>')
    result = render_doc(tmp_path, VENT, html, 'num')
    found = codes(result)
    assert 'ADDED_NUMBER' in found and ({'MISSING_REQUIRED', 'MISSING_TEXT'} & found), result['errors']


# C-3 round 2 needs the feedback that feedback.py made, unchanged
def test_round2_rejects_hand_written_or_edited_feedback(env):
    pilot.lock(env['config'])
    run_submit(env, answer(make_page(env['doc'])))
    run_id = cards(env)[0]['run_id']
    run_dir = common.find_run(run_id, env['runs'])
    check_run.check(run_id, env['runs'], env['packages'])
    (run_dir / 'round-1' / 'feedback.md').write_text('손으로 쓴 피드백', encoding='utf-8')
    with pytest.raises(SystemExit, match='feedback.py'):
        run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    feedback.build_feedback(run_dir)
    path = run_dir / 'round-1' / 'feedback.md'
    path.write_text(path.read_text(encoding='utf-8') + '\n디자인을 더 화려하게.', encoding='utf-8')
    with pytest.raises(SystemExit, match='다릅니다'):
        run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    feedback.build_feedback(run_dir)
    run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    card = cards(env)[0]
    assert card['rounds']['2']['feedback_sha256'] == card['rounds']['1']['feedback']['sha256']
