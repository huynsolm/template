"""Tests for the offline design intelligence engine (scripts/design_system.py) and CSV catalog."""
import csv
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parent.parent
DATA = SKILL / 'data'
CREAM = SKILL / 'evals' / 'hand-cream' / 'files'
VENT = SKILL / 'evals' / 'rich-ventilation-box' / 'files'

sys.path.insert(0, str(SKILL / 'scripts'))
import design_system as ds
import render


def test_csv_catalog_schema_fonts_and_no_external_urls():
    allowed_fonts = set(render.FONT_IDS)
    for name in ('styles.csv', 'palettes.csv', 'section-layouts.csv', 'reasoning.csv'):
        path = DATA / name
        assert path.is_file(), f'missing {name}'
        raw = path.read_text(encoding='utf-8')
        assert not re.search(r'https?://|@import', raw, re.I), f'external URL in {name}'
        with path.open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert rows, f'empty {name}'
        for idx, row in enumerate(rows, 2):
            assert None not in row, f'{name}:{idx} extra columns'
            assert all(v is not None for v in row.values()), f'{name}:{idx} missing column'

    cat = ds.load_catalog()
    assert len(cat['styles']) == 12
    assert set(cat['styles']) == set(cat['palettes'])
    for sid, st in cat['styles'].items():
        for fk in ('heading_font', 'body_font', 'display_font'):
            assert st[fk] in allowed_fonts, f'{sid}.{fk}={st[fk]} not in allowed local fonts'
    for rule in cat['reasoning']:
        assert rule['primary_style'] in cat['styles']
        for alt in rule['alt_styles'].split('|'):
            assert alt in cat['styles']


@pytest.mark.parametrize('query, expected_style', [
    ('화장품 핸드크림 감성', 'oliveyoung-editorial'),
    ('B2B 환기함 설비 도면', 'b2b-swiss-blueprint'),
    ('패션 룩북 가방 화보', 'musinsa-lookbook'),
    ('반려동물 간식 팝 포스터', 'pop-commerce-poster'),
    ('오디오 프로 다크 플래그십', 'dark-pro-flagship'),
    ('더마 클리니컬 필터 위생', 'clinical-trust-lab'),
])
def test_auto_recommendation_matches_korean_queries(query, expected_style):
    out = ds.build_design_system(query=query)
    assert out['style']['style_id'] == expected_style


def test_style_override_switches_all_12_styles_and_rejects_unknown():
    cat = ds.load_catalog()
    for sid in cat['styles']:
        out = ds.build_design_system(input_path=CREAM / 'input.json', style_id=sid)
        assert out['style']['style_id'] == sid
        css = ds.format_css_tokens(out)
        assert f'스타일: {sid}' in css and '--bg-dark:' in css and '--texture:' in css
    with pytest.raises(SystemExit, match='알 수 없는 스타일'):
        ds.build_design_system(style_id='non-existent-style')


@pytest.mark.parametrize('brand_hex', ['#F6E05E', '#00D4FF', '#102030', '#C9887B', '#35655B'])
def test_derived_palettes_meet_wcag_aa_contrast_across_all_styles(brand_hex):
    cat = ds.load_catalog()
    for sid in cat['styles']:
        pal = ds.derive_palette(sid, brand_hex, cat)
        assert pal['brand'] == brand_hex.upper()  # original brand hex preserved verbatim
        assert ds.contrast_ratio(pal['ink'], pal['bg_base']) >= 4.5
        assert ds.contrast_ratio(pal['ink'], pal['bg_alt']) >= 4.5
        assert ds.contrast_ratio(pal['ink'], pal['bg_tint']) >= 4.5
        assert ds.contrast_ratio(pal['ink_muted'], pal['bg_tint']) >= 4.5
        assert ds.contrast_ratio(pal['brand_text'], pal['bg_base']) >= 4.5
        assert ds.contrast_ratio(pal['brand_text'], pal['bg_tint']) >= 4.5
        assert ds.contrast_ratio(pal['ink_on_dark'], pal['bg_dark']) >= 7.0
        assert ds.contrast_ratio(pal['ink_muted_on_dark'], pal['bg_dark']) >= 4.5
        assert ds.contrast_ratio(pal['accent'], pal['bg_base']) >= 4.5
        assert ds.contrast_ratio(pal['accent_on_dark'], pal['bg_dark']) >= 4.5


def test_dials_and_section_planner_adapt_to_input_documents():
    airy = ds.build_design_system(input_path=CREAM / 'input.json', style_id='oliveyoung-editorial', variance=2, density=2)
    dense = ds.build_design_system(input_path=VENT / 'input.json', style_id='b2b-swiss-blueprint', variance=9, density=9)
    assert int(airy['spacing']['sec_pad_y'].rstrip('px')) > int(dense['spacing']['sec_pad_y'].rstrip('px'))
    assert int(airy['typography']['hero_size'].rstrip('px')) > int(dense['typography']['hero_size'].rstrip('px'))

    # Ventilation box has long stats values & a common spec column -> avoids cramped S1 and picks SP2
    vent_sections = {s['type']: s for s in dense['sections']}
    assert vent_sections['stats']['pattern_id'] != 'S1'
    assert vent_sections['spec']['pattern_id'] == 'SP2'
    # Surfaces alternate across sections (at least 3 distinct surface types used)
    surfaces = [s['surface'] for s in dense['sections']]
    assert len(set(surfaces)) >= 3
    for prev, cur in zip(dense['sections'], dense['sections'][1:]):
        if cur['type'] != 'notice':
            assert prev['surface'] != cur['surface'], f'consecutive same surface: {prev["id"]} -> {cur["id"]}'


def test_cli_list_tokens_persist_and_design_toml(tmp_path):
    r_list = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'design_system.py'), '--list-styles'],
                            capture_output=True, text=True, check=True)
    assert 'oliveyoung-editorial' in r_list.stdout and 'pop-commerce-poster' in r_list.stdout

    r_json = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'design_system.py'),
                             '--input', str(CREAM / 'input.json'), '--style', 'musinsa-lookbook', '--tokens', 'json'],
                            capture_output=True, text=True, check=True)
    parsed = json.loads(r_json.stdout)
    assert parsed['style']['style_id'] == 'musinsa-lookbook'

    out_md = tmp_path / 'design-system.md'
    subprocess.run([sys.executable, str(SKILL / 'scripts' / 'design_system.py'),
                    '--input', str(CREAM / 'input.json'), '--persist', str(out_md)],
                   capture_output=True, text=True, check=True)
    assert out_md.is_file() and 'oliveyoung-editorial' in out_md.read_text(encoding='utf-8')
    # Refuses overwrite without --force
    r_dup = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'design_system.py'),
                            '--input', str(CREAM / 'input.json'), '--persist', str(out_md)],
                           capture_output=True, text=True)
    assert r_dup.returncode != 0
    # Overwrites with --force
    subprocess.run([sys.executable, str(SKILL / 'scripts' / 'design_system.py'),
                    '--input', str(CREAM / 'input.json'), '--style', 'luxury-atelier', '--persist', str(out_md), '--force'],
                   capture_output=True, text=True, check=True)
    assert 'luxury-atelier' in out_md.read_text(encoding='utf-8')

    # Gemini CLI command TOML stays valid
    toml_path = REPO / '.gemini' / 'commands' / 'detail-page' / 'design.toml'
    parsed_toml = tomllib.loads(toml_path.read_text(encoding='utf-8'))
    assert 'design_system.py' in parsed_toml['prompt']


def _build_styled_hand_cream_html(doc: dict, style_id: str) -> str:
    sys_data = ds.build_design_system(input_path=CREAM / 'input.json', style_id=style_id)
    tokens = ds.format_css_tokens(sys_data)
    p = doc['product']
    secs = {s['type']: s for s in doc['sections']}
    hero, stats, pain, sol = secs['hero'], secs['stats'], secs['pain'], secs['solution']
    feats, how, gal, spec, faq, notice = secs['features'], secs['how_to'], secs['gallery'], secs['spec'], secs['faq'], secs['notice']

    is_pop = style_id == 'pop-commerce-poster'
    arch_radius = '14px' if is_pop else '360px 360px 24px 24px'
    card_extra = 'border: 2.5px solid var(--ink); box-shadow: 6px 6px 0 var(--ink);' if is_pop else 'border: var(--border-card); box-shadow: var(--shadow-card);'

    stats_html = ''.join(
        f'<div class="stat-tile"><span class="idx">0{i}</span><strong class="stat-val">{it["value"]}</strong><span class="stat-lab">{it["label"]}</span></div>'
        for i, it in enumerate(stats['items'], 1)
    )
    pain_html = ''.join(
        f'<div class="pain-bubble {"right" if i % 2 else ""}"><svg class="ic" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8 12h8" stroke="currentColor" stroke-width="2"/></svg><p>{item}</p></div>'
        for i, item in enumerate(pain['items'])
    )
    feat_html = []
    for i, it in enumerate(feats['items'], 1):
        img = f'<div class="feat-media"><img src="{it["image"]}" alt="{it["title"]}"></div>' if it.get('image') else ''
        rev = ' rev' if i % 2 == 0 and img else ''
        feat_html.append(
            f'<div class="feat-row{rev}">{img}<div class="feat-body"><span class="feat-num">0{i}</span>'
            f'<h3>{it["title"]}</h3><p>{it["desc"]}</p></div></div>'
        )
    how_html = ''.join(
        f'<div class="step-card"><span class="step-tag">STEP 0{i}</span><h3>{st["title"]}</h3><p>{st["desc"]}</p></div>'
        for i, st in enumerate(how['steps'], 1)
    )
    gal_html = ''.join(
        f'<figure class="gal-frame"><img src="{it["image"]}" alt="{it.get("alt", "")}">'
        + ('<figcaption class="staged-cap">연출 이미지입니다</figcaption>' if it.get('staged') else '')
        + '</figure>'
        for it in gal['items']
    )
    spec_rows = ''.join(f'<tr><th>{r[0]}</th><td>{r[1]}</td></tr>' for r in spec['spec_table']['rows'])
    spec_notes = ''.join(f'<p class="spec-note">{n}</p>' for n in spec['spec_table']['notes'])
    faq_html = ''.join(
        f'<div class="faq-item"><div class="faq-q"><span class="qa-badge">Q</span><p>{it["q"]}</p></div>'
        f'<div class="faq-a"><span class="qa-badge a">A</span><p>{it["a"]}</p></div></div>'
        for it in faq['items']
    )
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
{tokens}
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;width:860px;background:var(--bg-base);color:var(--ink);font-family:var(--font-body);font-size:var(--size-body);line-height:1.68;word-break:keep-all;overflow-wrap:anywhere}}
img{{display:block;max-width:100%}}
.masthead{{display:flex;justify-content:space-between;align-items:center;padding:22px var(--sec-pad-x);border-bottom:1px solid var(--border);font-size:22px;letter-spacing:.08em}}
.masthead-cat{{font-weight:700;color:var(--brand-text)}}
.masthead-meta{{display:flex;gap:16px;color:var(--ink-muted)}}
section[data-section="hero-1"]{{background:var(--bg-tint);background-image:var(--texture);background-size:{"16px 16px" if is_pop else "100% 100%"};padding:0 0 84px}}
.hero-inner{{padding:64px var(--sec-pad-x) 0}}
.hero-eyebrow{{display:inline-block;padding:8px 18px;border-radius:999px;background:var(--bg-dark);color:var(--ink-on-dark);font-size:22px;letter-spacing:.12em;margin-bottom:24px}}
h1{{margin:0 0 24px;font-family:var(--font-display);font-size:var(--size-hero);line-height:1.2;letter-spacing:-0.03em;color:var(--ink)}}
.hero-sub{{margin:0 0 40px;font-size:28px;color:var(--ink-muted);max-width:680px}}
.hero-stage{{border-radius:{arch_radius};overflow:hidden;background:var(--bg-base);{card_extra}}}
.hero-stage img{{width:100%;height:520px;object-fit:cover}}
section[data-section="stats-1"]{{background:var(--bg-base);padding:72px var(--sec-pad-x)}}
.stats-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}
.stat-tile{{padding:28px 20px;background:var(--bg-alt);border-radius:var(--radius-card);{card_extra};text-align:center;display:flex;flex-direction:column;gap:8px;align-items:center}}
.idx{{font-size:22px;font-weight:700;color:var(--brand-text);letter-spacing:.1em}}
.stat-val{{font-family:var(--font-display);font-size:52px;line-height:1.1;font-variant-numeric:tabular-nums;color:var(--ink)}}
.stat-lab{{font-size:22px;color:var(--ink-muted)}}
section[data-section="pain-1"]{{background:var(--bg-dark);color:var(--ink-on-dark);padding:96px var(--sec-pad-x) 84px}}
.sec-label{{display:inline-block;font-size:22px;font-weight:700;letter-spacing:.14em;margin-bottom:16px;color:var(--brand-text)}}
section[data-section="pain-1"] .sec-label{{color:var(--accent-on-dark)}}
h2{{margin:0 0 36px;font-family:var(--font-heading);font-size:var(--size-h2);line-height:1.28;letter-spacing:-0.025em}}
.pain-list{{display:flex;flex-direction:column;gap:20px}}
.pain-bubble{{display:flex;gap:16px;align-items:flex-start;padding:28px 32px;background:rgba(255,255,255,0.08);border:1px solid var(--border-on-dark);border-radius:var(--radius-card);max-width:660px}}
.pain-bubble.right{{margin-left:auto}}
.pain-bubble p{{margin:0;color:var(--ink-on-dark)}}
.ic{{width:28px;height:28px;flex:0 0 28px;margin-top:6px;color:var(--accent-on-dark)}}
.bridge{{width:0;height:0;margin:0 auto;border-left:30px solid transparent;border-right:30px solid transparent;border-top:26px solid var(--bg-dark)}}
section[data-section="solution-1"]{{background:var(--bg-tint);padding:0 var(--sec-pad-x) 96px;text-align:center}}
.sol-inner{{padding-top:68px;max-width:700px;margin:0 auto}}
.sol-inner p{{margin:0;font-size:28px;color:var(--ink-muted)}}
section[data-section="features-1"]{{background:var(--bg-base);padding:96px var(--sec-pad-x)}}
.feat-row{{display:flex;gap:32px;align-items:center;padding:32px;margin-bottom:24px;background:var(--bg-alt);border-radius:var(--radius-card);{card_extra}}}
.feat-row.rev{{flex-direction:row-reverse}}
.feat-media{{flex:0 0 280px;border-radius:var(--radius-photo);overflow:hidden}}
.feat-media img{{width:280px;height:240px;object-fit:cover}}
.feat-body{{flex:1}}
.feat-num{{display:inline-block;font-size:24px;font-weight:800;color:var(--brand-text);margin-bottom:10px}}
.feat-body h3{{margin:0 0 12px;font-family:var(--font-heading);font-size:34px;line-height:1.3}}
.feat-body p{{margin:0;color:var(--ink-muted)}}
section[data-section="how-1"]{{background:var(--bg-alt);padding:92px var(--sec-pad-x)}}
.steps-grid{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}
.step-card{{background:var(--bg-base);padding:32px;border-radius:var(--radius-card);{card_extra}}}
.step-tag{{display:inline-block;padding:6px 14px;background:var(--bg-dark);color:var(--ink-on-dark);border-radius:999px;font-size:22px;font-weight:700;margin-bottom:16px}}
.step-card h3{{margin:0 0 10px;font-size:32px}}
.step-card p{{margin:0;color:var(--ink-muted)}}
section[data-section="gallery-1"]{{background:var(--bg-tint);padding:88px var(--sec-pad-x)}}
.gal-frame{{margin:0;border-radius:var(--radius-photo);overflow:hidden;background:var(--bg-base);{card_extra}}}
.gal-frame img{{width:100%;height:460px;object-fit:cover}}
.staged-cap{{padding:16px 24px;font-size:22px;color:var(--ink-muted);text-align:right;border-top:1px solid var(--border)}}
section[data-section="spec-1"]{{background:var(--bg-base);padding:92px var(--sec-pad-x)}}
.spec-table{{width:100%;border-collapse:collapse;margin-bottom:24px;font-size:24px}}
.spec-table thead th{{background:var(--bg-dark);color:var(--ink-on-dark);padding:18px 22px;text-align:left}}
.spec-table tbody th{{width:30%;background:var(--bg-alt);color:var(--ink);padding:18px 22px;text-align:left;border-bottom:1px solid var(--border)}}
.spec-table tbody td{{padding:18px 22px;border-bottom:1px solid var(--border);color:var(--ink)}}
.spec-note{{margin:8px 0 0;font-size:22px;color:var(--ink-muted)}}
section[data-section="faq-1"]{{background:var(--bg-alt);padding:92px var(--sec-pad-x)}}
.faq-item{{background:var(--bg-base);border-radius:var(--radius-card);{card_extra};padding:28px 32px;margin-bottom:20px}}
.faq-q,.faq-a{{display:flex;gap:16px;align-items:flex-start}}
.faq-q{{margin-bottom:16px;font-weight:700}}
.faq-q p,.faq-a p{{margin:0}}
.faq-a p{{color:var(--ink-muted)}}
.qa-badge{{flex:0 0 40px;height:40px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--bg-dark);color:var(--ink-on-dark);font-size:22px;font-weight:800}}
.qa-badge.a{{background:var(--bg-tint);color:var(--brand-text);border:1px solid var(--border)}}
section[data-section="notice-1"]{{background:var(--bg-base);padding:64px var(--sec-pad-x) 84px}}
.notice-box{{padding:32px;background:var(--bg-alt);border:1px solid var(--border);border-radius:var(--radius-card)}}
.notice-title{{display:block;font-size:22px;font-weight:700;color:var(--ink);margin-bottom:12px}}
.notice-box p{{margin:0;font-size:22px;color:var(--ink-muted)}}
</style></head><body>
<section data-section="hero-1">
  <div class="masthead"><span class="masthead-cat">{p["category"]}</span><div class="masthead-meta"><span>{p["name"]}</span><span>{p["price"]}</span></div></div>
  <div class="hero-inner">
    <span class="hero-eyebrow">DAILY EDITION</span>
    <h1>{hero["headline"]}</h1>
    <p class="hero-sub">{hero["subcopy"]}</p>
    <div class="hero-stage"><img src="{hero["image"]}" alt="{p["name"]}"></div>
  </div>
</section>
<section data-section="stats-1"><div class="stats-grid">{stats_html}</div></section>
<section data-section="pain-1"><span class="sec-label">CHECK POINT</span><h2>{pain["title"]}</h2><div class="pain-list">{pain_html}</div></section>
<section data-section="solution-1"><div class="bridge"></div><div class="sol-inner"><span class="sec-label">SOLUTION</span><h2>{sol["title"]}</h2><p>{sol["body"]}</p></div></section>
<section data-section="features-1"><span class="sec-label">KEY POINTS</span>{''.join(feat_html)}</section>
<section data-section="how-1"><span class="sec-label">HOW TO USE</span><div class="steps-grid">{how_html}</div></section>
<section data-section="gallery-1"><span class="sec-label">MOOD CUT</span>{gal_html}</section>
<section data-section="spec-1"><span class="sec-label">SPECIFICATION</span><table class="spec-table"><thead><tr><th>{spec['spec_table']['columns'][0]}</th><th>{spec['spec_table']['columns'][1]}</th></tr></thead><tbody>{spec_rows}</tbody></table>{spec_notes}</section>
<section data-section="faq-1"><span class="sec-label">FAQ</span>{faq_html}</section>
<section data-section="notice-1"><div class="notice-box"><span class="notice-title">구매 안내</span><p>{notice["body"]}</p></div></section>
</body></html>"""


@pytest.mark.parametrize('style_id', ['oliveyoung-editorial', 'pop-commerce-poster'])
def test_styled_pages_using_design_system_tokens_pass_render_zero_errors(tmp_path, style_id):
    doc = json.loads((CREAM / 'input.json').read_text(encoding='utf-8'))
    work = tmp_path / style_id
    work.mkdir()
    for img in CREAM.glob('*.png'):
        shutil.copy2(img, work / img.name)
    html_path = work / 'page.html'
    html_path.write_text(_build_styled_hand_cream_html(doc, style_id), encoding='utf-8')
    result = render.run(html_path, CREAM / 'input.json', tmp_path / f'out-{style_id}')
    assert result['ok'] and not result['errors'], result['errors']
