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
    feedback.build_feedback(common.find_run(run_id, env['runs']), env['packages'])
    with pytest.raises(SystemExit, match='정상 출력'):
        run_submit(env, full, round_no=2, run_id=run_id, outcome='refused')
    with pytest.raises(SystemExit, match='추가 요청 0회'):
        run_submit(env, full, round_no=2, run_id=run_id, extra=['--extra-messages', '2'])
    run_submit(env, full, round_no=2, run_id=run_id)  # no FileExistsError
    assert cards(env)[0]['rounds']['2']['outcome'] == 'ok'
    with pytest.raises(SystemExit, match='이미 2라운드'):
        feedback.build_feedback(common.find_run(run_id, env['runs']), env['packages'])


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
    assert {'No. 1', '%'} <= words  # recorded as shown on the page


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
    _, key_path, sheet = blind_sheet.make_sheet(1, env['tmp'] / 'blind' / 's', env['runs'], env['config'], env['packages'])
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
    feedback.build_feedback(common.find_run(run_id, env['runs']), env['packages'])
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
    text = feedback.build_feedback(common.find_run(run_id, env['runs']), env['packages'])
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
    _, key_path, sheet = blind_sheet.make_sheet(1, env['tmp'] / 'blind' / 's', env['runs'], env['config'], env['packages'])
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
    feedback.build_feedback(run_dir, env['packages'])
    path = run_dir / 'round-1' / 'feedback.md'
    path.write_text(path.read_text(encoding='utf-8') + '\n디자인을 더 화려하게.', encoding='utf-8')
    with pytest.raises(SystemExit, match='다릅니다'):
        run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    feedback.build_feedback(run_dir, env['packages'])
    run_submit(env, answer(make_page(env['doc'])), round_no=2, run_id=run_id)
    card = cards(env)[0]
    assert card['rounds']['2']['feedback_sha256'] == card['rounds']['1']['feedback']['sha256']


# --- GEMINI re-review (SKILL_REVIEW_GEMINI_FIX.md) and remaining CODEX findings --------------------

def vent_page_with_spec(spec_html):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    html = make_page(doc)
    start = html.index('<section data-section="spec-1">')
    end = html.index('</section>', start) + len('</section>')
    return html[:start] + f'<section data-section="spec-1">{spec_html}</section>' + html[end:]


# R-1 SP2 "공통 사양": a column with one value in every row may be shown once
def test_common_spec_value_shown_once_is_accepted(tmp_path):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    table = next(s for s in doc['sections'] if s['type'] == 'spec')['spec_table']
    assert len({row[2] for row in table['rows']}) == 1  # "구분" is the same in every row
    rows = ''.join(f'<p>{a}</p><p>{b}</p>' for a, b, _ in table['rows'])
    notes = ''.join(f'<p>{n}</p>' for n in table['notes'])
    common_once = f'<p>공통 사양</p><p>{table["columns"][2]}</p><p>{table["rows"][0][2]}</p><p>{table["columns"][0]}</p><p>{table["columns"][1]}</p>{rows}{notes}'
    result = render_doc(tmp_path, VENT, vent_page_with_spec(common_once), 'sp2')
    assert 'MISSING_REQUIRED' not in codes(result), result['errors']
    dropped = common_once.replace(f'<p>{table["rows"][1][1]}</p>', '', 1)  # a cell that differs per row
    result = render_doc(tmp_path, VENT, vent_page_with_spec(dropped), 'sp2-drop')
    assert any(e['code'] == 'MISSING_REQUIRED' and e['section'] == 'spec-1' for e in result['errors'])


# R-2 a line with inline ```html``` is text, not a fence
def test_inline_triple_backticks_are_not_a_fence():
    text = '```html``` 형식으로 작성했습니다.\n\n```html\n<!doctype html><html><body>ok</body></html>\n```\n'
    html, outcome, _ = common.extract_html(text)
    assert outcome == 'ok' and html == '<!doctype html><html><body>ok</body></html>'


# R-4 background opacity in contrast; stars only in the review section
def test_background_opacity_and_stars_outside_reviews(tmp_path):
    extra = ('<section data-section="x" style="background:#000;opacity:.2;color:#fff">'
             '<p style="color:#fff">POINT</p></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    assert any(e['code'] == 'CONTRAST' and 'POINT' in e['message'] for e in result['errors'])
    doc = dict(DOC, sections=DOC['sections'] + [{'id': 'review-1', 'type': 'review', 'items': [
        {'text': '가상 후기 문장입니다.', 'rating': 5, 'source': '테스트 작성자', 'permission_confirmed': True}]}])
    source = tmp_path / 'review.json'
    source.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    work = tmp_path / 'stars-out'
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    (work / 'page.html').write_text(make_page(doc).replace('<section data-section="hero-1">', '<section data-section="hero-1"><span>★★★★★</span>'), encoding='utf-8')
    result = render.run(work / 'page.html', source, tmp_path / 'out-stars')
    assert any(e['code'] == 'ADDED_STARS' and '구간 밖' in e['message'] for e in result['errors'])


# CODEX #4 page text that looks like an attribute is not rewritten; srcset is
def test_path_fixes_touch_attributes_not_page_text():
    raw = ('<p>예시: src="/example/cream-hero.png"</p>'
           '<img src="/mnt/data/cream-hero.png" srcset="/x/cream-hero.png 1x, /x/cream-detail.png 2x">'
           '<style>.a{background:url("/b/cream-texture.png")}</style>')
    fixed, changes = common.apply_allowed_fixes(raw, ['cream-hero.png', 'cream-detail.png', 'cream-texture.png'])
    assert '<p>예시: src="/example/cream-hero.png"</p>' in fixed
    assert 'srcset="cream-hero.png 1x, cream-detail.png 2x"' in fixed and 'url("cream-texture.png")' in fixed
    assert len(changes) == 4


# CODEX #6 the submitted page's scripts never run
def test_page_scripts_do_not_run(tmp_path):
    html = make_page(DOC).replace('<body>', '<body onload="document.body.insertAdjacentHTML(\'beforeend\',\'<p>ONLOAD</p>\')">')
    html = html.replace('</body>', "<script>document.write('<p>SCRIPT</p>')</script></body>")
    result = render_page(tmp_path, html)
    assert 'SCRIPT' in codes(result)
    assert not any(a['text'] in ('ONLOAD', 'SCRIPT') for a in result['added_text'])
    assert result['info']['render_conditions']['page_javascript'] == 'disabled'


# CODEX #1, #5 a render failure is recorded per copy; changes after a check are caught before rating
def test_render_failures_are_recorded_and_changed_results_are_not_rated(env, monkeypatch):
    pilot.lock(env['config'])
    for service in MODELS:
        run_submit(env, answer(make_page(env['doc'])), service=service)
    real_run = render.run

    failures = []

    def failing_raw(html, *args, **kwargs):  # the first raw copy cannot be opened
        if html.parent.name == 'raw' and not failures:
            failures.append(html)
            raise SystemExit('페이지를 열지 못했습니다')
        return real_run(html, *args, **kwargs)
    monkeypatch.setattr(check_run.render, 'run', failing_raw)
    check_run.check(None, env['runs'], env['packages'])
    monkeypatch.setattr(check_run.render, 'run', real_run)
    checks = [c['rounds']['1']['attempts'][0]['check'] for c in cards(env)]
    failed = [c for c in checks if c['render_errors']]
    assert len(failed) == 1 and 'raw' in failed[0]['render_errors'] and failed[0]['fixed'] is not None
    assert all(c['fixed'] for c in checks)
    # a rendered JPG replaced after the check: the run is re-checked or left off the sheet
    target = cards(env)[1]
    jpg = common.find_run(target['run_id'], env['runs']) / 'round-1' / 'check' / 'fixed' / 'page.jpg'
    jpg.write_bytes(jpg.read_bytes() + b'x')
    _, key_path, sheet = blind_sheet.make_sheet(1, env['tmp'] / 'blind' / 'after', env['runs'], env['config'], env['packages'])
    key = json.loads(key_path.read_text(encoding='utf-8'))
    assert target['run_id'] not in {v['run_id'] for v in key['codes'].values()}
    assert check_run.check(None, env['runs'], env['packages'])  # check() notices the change and renders again


# CODEX finding-table #2/#3: negation per sentence; vertical off-page text; sections must be marked
def test_negation_sentence_offscreen_and_section_marks(tmp_path):
    extra = ('<section data-section="x"><p>자극 없는 포장입니다. 미백 효과</p>'
             '<p style="position:absolute;top:-400px">STEP</p></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    whitening = [c for c in result['claim_candidates'] if c['word'] == '미백']
    assert whitening and whitening[0]['negated_context'] is False
    assert any(e['code'] == 'OFFSCREEN_TEXT' and 'STEP' in e['message'] for e in result['errors'])
    unmarked = make_page(DOC).replace(' data-section="', ' data-x="')
    result = render_page(tmp_path, unmarked, folder='unmarked')
    assert 'NO_SECTION_MARKS' in codes(result)


# --- v3 decisions (2026-12-02): more claim words, portable-v1.1 rules -----------------------------

def test_v3_claim_words_and_instruction_rules(tmp_path):
    extra = ('<section data-section="x"><span>촉촉한 수분</span><span>KC 식약처</span><span>사은품 증정</span>'
             '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><path d="M0 0L20 20"/></svg></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    words = {c['word'] for c in result['claim_candidates']}
    assert {'촉촉', '수분', 'KC', '식약처', '사은품', '증정'} <= words
    assert not any('기능성' in c['text'] for c in result['claim_candidates'])  # approved spec note / FAQ are not candidates
    assert 'EXTERNAL_URL' not in codes(result)
    pkg = build_package.build(CREAM / 'input.json', 'hand-cream', 9, tmp_path / 'pkgs')
    prompt = (pkg / 'PROMPT.md').read_text(encoding='utf-8')
    assert 'portable-v1.1' in prompt and 'drop-shadow' in prompt and '<img alt=' in prompt and '<svg>' in prompt
    assert '할인·판촉: 할인, 특가, 세일, SALE, 무료, %, 사은품, 증정, 이벤트' in prompt


# --- v3 re-review (SKILL_REVIEW_GEMINI_V3.md, SKILL_REVIEW_CODEX_V3.md) ---------------------------

def vent_spec(rows_override=None, keep_common=True, notes=True):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    table = next(s for s in doc['sections'] if s['type'] == 'spec')['spec_table']
    rows = rows_override or table['rows']
    html = ''.join(f'<p>{c}</p>' for c in table['columns'])
    if keep_common:
        html += f'<p>공통 사양</p><p>{table["rows"][0][2]}</p>'
    html += ''.join(f'<p>{a}</p><p>{b}</p>' for a, b, _ in rows)
    if notes:
        html += ''.join(f'<p>{n}</p>' for n in table['notes'])
    return table, vent_page_with_spec(html)


# GEMINI V3-1: an order badge set apart from a number is not "0150 mL"; glued inline text still is
def test_separate_elements_do_not_join_numbers_but_glued_ones_do(tmp_path):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    html = make_page(doc).replace('<p>320 mm</p>', '<div style="display:flex;gap:24px"><span>01</span><strong>320 mm</strong></div>', 1)
    result = render_doc(tmp_path, VENT, html, 'badge')
    assert not any(e['code'] == 'ADDED_NUMBER' for e in result['errors']), result['errors']
    glued_html = make_page(doc).replace('<p>3개</p>', '<p><span>1</span><span>3개</span></p>', 1)
    result = render_doc(tmp_path, VENT, glued_html, 'glued')
    # The stats value now reads "13개": an added number (the spec table still shows the approved "3개").
    assert any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors'])


# GEMINI V3-2, CODEX #5: Latin words only as whole words; negation by the sentence of each match
def test_latin_claim_words_need_word_boundaries_and_negation_is_per_match(tmp_path):
    extra = ('<section data-section="x"><span>QUICK CHECK</span><span>OF DAILY</span><span>BACKCASE</span>'
             '<span>KC 인증</span><span>수분이 좋습니다. 수분 효과는 없습니다.</span></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    kc = [c for c in result['claim_candidates'] if c['word'].upper() in ('KC', 'FDA')]
    assert [c['text'] for c in kc] == ['KC 인증']
    moisture = [c['negated_context'] for c in result['claim_candidates'] if c['word'] == '수분']
    assert moisture == [False, True]


# GEMINI V3-3: the common value cannot be satisfied by the note that contains it
def test_common_value_inside_the_note_does_not_count(tmp_path):
    _, html = vent_spec(keep_common=False)
    result = render_doc(tmp_path, VENT, html, 'no-common')
    assert any(e['code'] == 'MISSING_REQUIRED' and '가상 사양' in e['message'] for e in result['errors'])
    _, html = vent_spec()
    result = render_doc(tmp_path, VENT, html, 'with-common')
    assert 'MISSING_REQUIRED' not in codes(result), result['errors']


# CODEX V3 #2: values swapped between rows keep every count, so the order is checked and flagged
def test_swapped_spec_values_are_flagged_for_a_person(tmp_path):
    table, html = vent_spec()
    assert not any(w['code'] == 'SPEC_ROW_LINK' for w in render_doc(tmp_path, VENT, html, 'rows-ok')['warnings'])
    rows = [list(r) for r in table['rows']]
    rows[0][1], rows[1][1] = rows[1][1], rows[0][1]
    _, html = vent_spec(rows_override=rows)
    result = render_doc(tmp_path, VENT, html, 'rows-swapped')
    assert any(w['code'] == 'SPEC_ROW_LINK' for w in result['warnings'])
    assert any(v['section'] == 'spec-1' for v in result['visual_checks'])


# GEMINI V3-4, CODEX V3 #4: SVG <image> is checked like any picture; text inside SVG is an error
def test_svg_images_and_svg_text(tmp_path):
    pixel = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
    extra = (f'<section data-section="x"><svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
             f'<image href="{pixel}" width="40" height="40"/></svg>'
             '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"><title>아이콘</title>'
             '<text x="0" y="30" font-size="24">BEST</text></svg></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    assert 'DATA_IMAGE' in codes(result)
    svg = [e['message'] for e in result['errors'] if e['code'] == 'SVG_TEXT']
    assert any('BEST' in m for m in svg) and any('아이콘' in m for m in svg)


# GEMINI V3-5, CODEX V3 #1: feedback only from an unchanged check; a page that could not render gets the fixed line
def test_feedback_requires_the_recorded_check_and_handles_render_failure(env, monkeypatch):
    pilot.lock(env['config'])
    run_submit(env, answer(make_page(env['doc'])))
    run_submit(env, answer(make_page(env['doc'])), service='gemini')
    first, second = sorted(cards(env), key=lambda c: c['service'])
    real_run = render.run

    def failing_fixed(html, *args, **kwargs):
        if html.parent.name == 'fixed' and second['run_id'] in str(html):
            raise SystemExit('페이지를 열지 못했습니다')
        return real_run(html, *args, **kwargs)
    monkeypatch.setattr(check_run.render, 'run', failing_fixed)
    check_run.check(None, env['runs'], env['packages'])
    monkeypatch.setattr(check_run.render, 'run', real_run)
    report_path = common.find_run(first['run_id'], env['runs']) / 'round-1' / 'check' / 'fixed' / 'check-report.json'
    data = json.loads(report_path.read_text(encoding='utf-8'))
    data['errors'].append({'code': 'FIXTURE', 'message': '가상 편집', 'section': None})
    report_path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(SystemExit, match='다시 검사'):
        feedback.build_feedback(common.find_run(first['run_id'], env['runs']), env['packages'])
    text = feedback.build_feedback(common.find_run(second['run_id'], env['runs']), env['packages'])
    assert '1. HTML을 브라우저에서 열 수 없었습니다.' in text and '2.' not in text
    assert '렌더링 실패' in report.build_report(env['config'], env['runs'])


# GEMINI V3-6, CODEX V3 #3: srcset spacing, data: URLs, unquoted attributes, CSS comments
def test_path_fixes_keep_srcset_text_and_handle_unquoted_attributes():
    names = ['a.png', 'cream-hero.png', 'cream-detail.png']
    for raw in ['<img srcset="cream-hero.png 1x,cream-detail.png 2x">',
                '<img srcset="data:image/png;base64,AA== 1x, /x/a.png 2x">',
                '<img srcset="https://cdn.example.com/w_400,q_80/a.png 1x">']:
        assert common.apply_allowed_fixes(raw, names) == (raw, [])
    fixed, changes = common.apply_allowed_fixes('<img src=/x/a.png alt=x><style>/* url(/x/a.png) */ .a{background:url(/x/a.png)}</style>', names)
    assert fixed == '<img src=a.png alt=x><style>/* url(/x/a.png) */ .a{background:url(a.png)}</style>' and len(changes) == 2


# --- v3 fix confirmation (SKILL_REVIEW_GEMINI_V3_FIX.md, SKILL_REVIEW_CODEX_V3_FIX.md) -------------

# CODEX #1: separate cells "상품" | "구성" are not swallowed by the longer value "상품 구성"
def test_separate_cells_are_not_taken_by_a_longer_value(tmp_path):
    doc = json.loads(json.dumps(DOC))
    spec = next(s for s in doc['sections'] if s['type'] == 'spec')
    spec['spec_table'] = {'columns': ['항목', '내용'], 'rows': [['상품', '구성'], ['분류', '상품 구성']], 'notes': []}
    source = tmp_path / 'cells.json'
    source.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    work = tmp_path / 'cells'
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    table = ('<table><tr><td>항목</td><td>내용</td></tr><tr><td>상품</td><td>구성</td></tr>'
             '<tr><td>분류</td><td>상품 구성</td></tr></table>')
    html = make_page(doc)
    start = html.index('<section data-section="spec-1">')
    end = html.index('</section>', start) + len('</section>')
    html = html[:start] + f'<section data-section="spec-1">{table}</section>' + html[end:]
    (work / 'page.html').write_text(html, encoding='utf-8')
    result = render.run(work / 'page.html', source, tmp_path / 'out-cells')
    assert 'MISSING_REQUIRED' not in codes(result), result['errors']
    inline = html.replace('<td>상품 구성</td>', '<td>상품 <em>구성</em></td>')  # one cell split by inline markup
    (work / 'page.html').write_text(inline, encoding='utf-8')
    result = render.run(work / 'page.html', source, tmp_path / 'out-inline')
    assert 'MISSING_REQUIRED' not in codes(result), result['errors']


# GEMINI VF-1, CODEX #2: approved wording in the same element is never a candidate; no duplicates; "No 1"
def test_claim_candidates_come_only_from_added_characters(tmp_path):
    extra = ('<section data-section="x"><p>미백·주름 개선 기능성 화장품이 아닙니다. 미백 강조</p>'
             '<p>최고! 가상 데일리 핸드크림 최고!</p><span>No 1</span></section>')
    result = render_page(tmp_path, make_page(DOC, extra=extra))
    whitening = [c for c in result['claim_candidates'] if c['word'] == '미백']
    assert len(whitening) == 1 and whitening[0]['negated_context'] is False
    assert not any(c['word'] in ('주름', '개선', '기능성') for c in result['claim_candidates'])
    assert len([c for c in result['claim_candidates'] if c['word'] == '최고']) == 2
    assert any(c['word'] == 'No 1' for c in result['claim_candidates'])


# GEMINI VF-2, CODEX #3: a badge next to a big number is separate whether the gap is 4px or 16px
@pytest.mark.parametrize('gap, size', [(4, 26), (16, 64)])
def test_order_badges_with_a_small_gap_are_separate(tmp_path, gap, size):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    badge = (f'<div style="display:flex;align-items:center;gap:{gap}px"><span style="background:#eee">01</span>'
             f'<strong style="font-size:{size}px">320 mm</strong></div>')
    html = make_page(doc).replace('<p>320 mm</p>', badge, 1)
    result = render_doc(tmp_path, VENT, html, f'gap{gap}')
    assert not any(e['code'] == 'ADDED_NUMBER' for e in result['errors']), result['errors']


# --- v3 fix confirmation 2 (SKILL_REVIEW_GEMINI_V3_FIX2.md, SKILL_REVIEW_CODEX_V3_FIX2.md) ---------

# CODEX #1, GEMINI VF2-2: digits split inside one paragraph join whatever the spacing; flex badges never do
@pytest.mark.parametrize('name, html, joined', [
    ('inline-block-2px', '<p><span style="display:inline-block;margin-right:2px">1</span><span style="display:inline-block">3개</span></p>', True),
    ('negative-margin', '<p><span style="margin-right:-4px">1</span><span>3개</span></p>', True),
    ('letter-spacing', '<p style="letter-spacing:4px"><span>1</span><span>3개</span></p>', True),
    ('flex-badge-4px', '<div style="display:flex;gap:4px"><span style="background:#eee">1</span><span>3개</span></div>', False),
    ('grid-badge', '<div style="display:grid;grid-template-columns:auto auto;column-gap:12px"><span>01</span><strong>3개</strong></div>', False),
    # CODEX fix3: what touches on screen joins, whatever the structure; what is visibly apart does not
    ('flex-gap-0', '<div style="display:flex"><span>1</span><span>3개</span></div>', True),
    ('flex-contents', '<div style="display:flex"><div style="display:contents"><span>1</span><span>3개</span></div></div>', True),
    ('hidden-br', '<p><span>1</span><br style="display:none"><span>3개</span></p>', True),
    ('hidden-space', '<p><span>1</span><span style="display:none"> </span><span>3개</span></p>', True),
    ('font-size-0-space', '<p style="font-size:0"><span style="font-size:26px">1</span> <span style="font-size:26px">3개</span></p>', True),
    ('inline-badge-8px', '<p><span style="background:#eee;margin-right:8px">01</span><strong>3개</strong></p>', False),
])
def test_number_joins_follow_what_is_seen(tmp_path, name, html, joined):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace('<p>3개</p>', html, 1)
    result = render_doc(tmp_path, VENT, page, name)
    flagged = any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors'])
    assert flagged is joined, result['errors']


# CODEX #2: a value split by <br> inside one cell is read whole; separate cells stay separate
def test_br_inside_one_cell_keeps_the_value_whole(tmp_path):
    doc = json.loads(json.dumps(DOC))
    spec = next(s for s in doc['sections'] if s['type'] == 'spec')
    spec['spec_table'] = {'columns': ['항목', '내용'], 'rows': [['상품', '구성'], ['분류', '상품 구성']], 'notes': []}
    source = tmp_path / 'br.json'
    source.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    work = tmp_path / 'br'
    work.mkdir()
    for image in CREAM.glob('*.png'):
        shutil.copy2(image, work / image.name)
    html = make_page(doc)
    start = html.index('<section data-section="spec-1">')
    end = html.index('</section>', start) + len('</section>')
    table = ('<table><tr><td>항목</td><td>내용</td></tr><tr><td>상품</td><td>구성</td></tr>'
             '<tr><td>분류</td><td>상품<br>구성</td></tr></table>')
    (work / 'page.html').write_text(html[:start] + f'<section data-section="spec-1">{table}</section>' + html[end:], encoding='utf-8')
    result = render.run(work / 'page.html', source, tmp_path / 'out-br')
    assert 'MISSING_REQUIRED' not in codes(result), result['errors']


# GEMINI VF2-1: a note broken with <br> is still one note and still claims "가상 사양" inside it
def test_note_with_br_is_whole_and_does_not_supply_the_common_value(tmp_path):
    table, _ = vent_spec()
    note = table['notes'][0].replace('이며 ', '이며<br>', 1)
    assert '<br>' in note
    rows = ''.join(f'<p>{a}</p><p>{b}</p>' for a, b, _ in table['rows'])
    head = ''.join(f'<p>{c}</p>' for c in table['columns'])
    with_common = vent_page_with_spec(f'{head}<p>공통 사양</p><p>{table["rows"][0][2]}</p>{rows}<p>{note}</p>')
    assert 'MISSING_REQUIRED' not in codes(render_doc(tmp_path, VENT, with_common, 'note-br')), 'note with <br>'
    without = vent_page_with_spec(f'{head}{rows}<p>{note}</p>')
    result = render_doc(tmp_path, VENT, without, 'note-br-missing')
    missing = [e['message'] for e in result['errors'] if e['code'] == 'MISSING_REQUIRED']
    assert missing and all('가상 사양이며' not in m for m in missing) and any('"가상 사양"' in m for m in missing)


# --- confirmation 4 (SKILL_REVIEW_CODEX_V3_FIX4.md) -------------------------------------------------

# CODEX #1: the same visible gap gives the same result wherever the space sits in the HTML
@pytest.mark.parametrize('name, html', [
    ('space-between-tags', '<span>01</span> <strong>320 mm</strong>'),
    ('space-inside-first', '<span>01 </span><strong>320 mm</strong>'),
    ('space-inside-second', '<span>01</span><strong> 320 mm</strong>'),
    ('nbsp-inside-first', '<span>01&nbsp;</span><strong>320 mm</strong>'),
])
def test_a_space_separates_wherever_it_sits(tmp_path, name, html):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace('<p>320 mm</p>', f'<p>{html}</p>', 1)
    result = render_doc(tmp_path, VENT, page, name)
    assert not any(e['code'] == 'ADDED_NUMBER' for e in result['errors']), result['errors']


# CODEX #2: digits that touch on screen join in any layout order (row-reverse, order, positioning)
@pytest.mark.parametrize('name, html', [
    ('row-reverse', '<div style="display:flex;flex-direction:row-reverse;justify-content:flex-end;gap:0"><span>3개</span><span>1</span></div>'),
    ('flex-order', '<div style="display:flex"><span style="order:2">3개</span><span style="order:1">1</span></div>'),
    ('positioned', '<div style="position:relative;padding-left:20px"><span style="position:absolute;left:0;width:20px;text-align:right">1</span><span>3개</span></div>'),
])
def test_touching_digits_join_in_any_layout_order(tmp_path, name, html):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace('<p>3개</p>', html, 1)
    result = render_doc(tmp_path, VENT, page, name)
    assert any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors']), result['errors']


# --- confirmation 5 (SKILL_REVIEW_CODEX_V3_FIX5.md) -------------------------------------------------

# CODEX #1: a decimal point in its own element still joins the digits it touches; a separate dot does not
@pytest.mark.parametrize('name, html, joined', [
    ('dot-own-span', '<p><span>1</span><span>.</span><span>3개</span></p>', True),
    ('comma-own-span', '<p><span>1</span><span>,</span><span>3개</span></p>', True),
    ('dot-with-digit', '<p><span>1.</span><span>3개</span></p>', True),
    ('dot-apart', '<p><span>1</span><span style="margin:0 12px">.</span><span>3개</span></p>', False),
])
def test_separator_pieces_are_followed_to_the_next_touching_digit(tmp_path, name, html, joined):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace('<p>3개</p>', html, 1)
    result = render_doc(tmp_path, VENT, page, name)
    flagged = any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors'])
    assert flagged is joined, result['errors']


# CODEX #2: neighbours are searched on the same line only, so many pieces stay fast and give the same result
def test_neighbour_search_is_line_limited():
    items = []
    for row in range(40):
        for col in range(25):  # 1,000 touching pieces, 25 per line
            x = col * 20
            y = row * 40
            items.append({'text': str(col % 10), 'size': 26, 'letter_spacing': 0,
                          'first': [x, y, x + 20, y + 30], 'last': [x, y, x + 20, y + 30]})
    import time
    started = time.perf_counter()
    render.link_neighbours(items)
    assert time.perf_counter() - started < 0.25  # every-pair search took about 0.6 s here, line-limited about 0.03 s
    assert items[1]['_left'] == ['0'] and items[1]['_right'] == ['2'] and items[0]['_left'] is None
    assert items[24]['_right'] is None and items[25]['_left'] is None  # line ends do not join the next line


# GEMINI fix5 #1: bare-text separators, separators in reversed layouts, and a closer decorative mark
@pytest.mark.parametrize('name, old, html', [
    ('bare-dot-node', '<p>3개</p>', '<p><span>1</span>.<span>3개</span></p>'),
    ('dot-span-value', '<p>320 mm</p>', '<p><span>1</span><span>.</span><span>320 mm</span></p>'),
    ('reversed-with-dot', '<p>3개</p>', '<div style="display:flex;flex-direction:row-reverse;justify-content:flex-end;gap:0"><span>3개</span><span>.</span><span>1</span></div>'),
    ('decorative-overlap', '<p>3개</p>', '<p style="position:relative"><span>1</span><span style="position:absolute;left:12px;color:#999">·</span><span>3개</span></p>'),
])
def test_split_numbers_are_caught_through_separators_and_overlaps(tmp_path, name, old, html):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace(old, html, 1)
    result = render_doc(tmp_path, VENT, page, name)
    assert any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors']), result['errors']


# GEMINI fix5 #2: a large decorative number behind a value does not join it, whatever the DOM order
@pytest.mark.parametrize('badge_first', [True, False])
def test_large_background_number_does_not_join_the_value(tmp_path, badge_first):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    badge = '<span style="position:absolute;left:0;top:0;font-size:120px;line-height:1;color:#767676">01</span>'
    value = '<p style="position:relative;margin:0;padding-top:40px;padding-left:120px;font-size:24px">320 mm</p>'
    inner = badge + value if badge_first else value + badge
    page = make_page(doc).replace('<p>320 mm</p>', f'<div style="position:relative;height:140px">{inner}</div>', 1)
    result = render_doc(tmp_path, VENT, page, f'bg-{badge_first}')
    assert not any(e['code'] == 'ADDED_NUMBER' for e in result['errors']), result['errors']


# --- confirmation 6 (CODEX fa98f37 result, SKILL_REVIEW_GEMINI fa98f37 result) ---------------------

# CODEX: a much larger digit side by side still joins; only an overlapping larger decoration is separate.
# GEMINI Minor: top-aligned pieces of very different sizes are still found as neighbours.
@pytest.mark.parametrize('name, html, joined', [
    ('54px-24px-inline', '<p><span style="font-size:54px">1</span><span style="font-size:24px">3개</span></p>', True),
    ('48px-24px-inline', '<p><span style="font-size:48px">1</span><span style="font-size:24px">3개</span></p>', True),
    ('44px-22px-top', '<p><span style="font-size:44px;vertical-align:top">1</span><span style="font-size:22px;vertical-align:top">3개</span></p>', True),
    ('70px-24px-flex', '<div style="display:flex;align-items:baseline"><span style="font-size:70px">1</span><span style="font-size:24px">3개</span></div>', True),
    ('120px-behind', '<div style="position:relative;height:140px"><span style="position:absolute;left:0;top:0;font-size:120px;line-height:1;color:#767676">1</span><p style="position:relative;margin:0;padding-top:40px;padding-left:40px;font-size:24px">3개</p></div>', False),
])
def test_size_difference_alone_does_not_separate_a_number(tmp_path, name, html, joined):
    doc = json.loads((VENT / 'input.json').read_text(encoding='utf-8'))
    page = make_page(doc).replace('<p>3개</p>', html, 1)
    result = render_doc(tmp_path, VENT, page, name)
    flagged = any(e['code'] == 'ADDED_NUMBER' and e['section'] == 'stats-1' for e in result['errors'])
    assert flagged is joined, result['errors']
