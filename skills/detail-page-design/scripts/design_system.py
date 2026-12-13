"""Offline design intelligence & token generator for 860px Korean detail pages.

Inspired by nextlevelbuilder/ui-ux-pro-max-skill (MIT), adapted specifically for
Korean e-commerce / B2B 860px vertical detail pages under strict offline, local-font,
and WCAG AA contrast rules (100% compatible with scripts/render.py).

Usage:
    python scripts/design_system.py --list-styles
    python scripts/design_system.py "화장품 핸드크림 감성" --input evals/hand-cream/files/input.json
    python scripts/design_system.py --input input.json --style musinsa-lookbook --variance 8 --density 4
    python scripts/design_system.py --input input.json --style b2b-swiss-blueprint --tokens css
    python scripts/design_system.py --input input.json --style pop-commerce-poster --persist out/design-system.md
"""
import argparse
import colorsys
import csv
import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / 'data'

FONT_META = {
    'pretendard': {'family': "'Pretendard', 'Noto Sans CJK KR', sans-serif", 'href': 'fonts/pretendard/fonts.css', 'label': 'Pretendard (45~920 가변 고딕)'},
    'gowun-batang': {'family': "'Gowun Batang', 'Noto Sans CJK KR', serif", 'href': 'fonts/gowun-batang/fonts.css', 'label': 'Gowun Batang (400/700 명조)'},
    'black-han-sans': {'family': "'Black Han Sans', 'Pretendard', 'Noto Sans CJK KR', sans-serif", 'href': 'fonts/black-han-sans/fonts.css', 'label': 'Black Han Sans (400 굵은 디스플레이)'},
}


# --- data loading ---------------------------------------------------------------------------------

def _load_csv(name: str) -> list[dict]:
    path = DATA_DIR / name
    with path.open('r', encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def load_catalog() -> dict:
    styles = {r['style_id']: r for r in _load_csv('styles.csv')}
    palettes = {r['style_id']: r for r in _load_csv('palettes.csv')}
    layouts = _load_csv('section-layouts.csv')
    reasoning = _load_csv('reasoning.csv')
    return {'styles': styles, 'palettes': palettes, 'layouts': layouts, 'reasoning': reasoning}


# --- color & WCAG AA contrast math (matches scripts/render.py) ------------------------------------

def hex_to_rgb(value: str) -> tuple[int, int, int]:
    cleaned = value.strip().lstrip('#')
    if len(cleaned) == 3:
        cleaned = ''.join(c * 2 for c in cleaned)
    if not re.fullmatch(r'[0-9a-fA-F]{6}', cleaned):
        raise ValueError(f'잘못된 HEX 색상입니다: {value}')
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return '#{:02X}{:02X}{:02X}'.format(*(max(0, min(255, round(v))) for v in rgb))


def rgb_to_hsl(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    h, l, s = colorsys.rgb_to_hls(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    return h * 360.0, s, l


def hsl_to_rgb(h_deg: float, s: float, l: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb((h_deg % 360.0) / 360.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return round(r * 255), round(g * 255), round(b * 255)


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(v: int) -> float:
        x = v / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    a, b = sorted((relative_luminance(hex_to_rgb(fg_hex)), relative_luminance(hex_to_rgb(bg_hex))), reverse=True)
    return (a + 0.05) / (b + 0.05)


def ensure_contrast(fg_hex: str, bg_hexes: list[str], min_ratio: float = 4.5, prefer_light: bool = False) -> str:
    """Adjust lightness of fg_hex along its own hue until contrast >= min_ratio against every bg."""
    if all(contrast_ratio(fg_hex, bg) >= min_ratio for bg in bg_hexes):
        return fg_hex.upper()
    h, s, l = rgb_to_hsl(hex_to_rgb(fg_hex))
    step = 0.02 if prefer_light else -0.02
    cur_l = l
    for _ in range(55):
        cur_l = max(0.0, min(1.0, cur_l + step))
        cand = rgb_to_hex(hsl_to_rgb(h, s, cur_l))
        if all(contrast_ratio(cand, bg) >= min_ratio for bg in bg_hexes):
            return cand
        if cur_l in (0.0, 1.0):
            break
    fallback = '#FFFFFF' if prefer_light else '#111111'
    return fallback


def pick_on_color(bg_hex: str) -> str:
    white = contrast_ratio('#FFFFFF', bg_hex)
    dark = contrast_ratio('#141414', bg_hex)
    return '#FFFFFF' if white >= dark else '#141414'


def derive_palette(style_id: str, brand_hex: str | None, catalog: dict) -> dict:
    pal = catalog['palettes'][style_id]
    brand = (brand_hex or pal['default_brand']).strip()
    try:
        brand_rgb = hex_to_rgb(brand)
    except ValueError:
        brand = pal['default_brand']
        brand_rgb = hex_to_rgb(brand)
    brand = rgb_to_hex(brand_rgb)
    h, s, l = rgb_to_hsl(brand_rgb)

    bg_base = pal['bg_base'].upper()
    bg_alt = pal['bg_alt'].upper()

    # Soft tint surface derived from brand hue
    tint_mode = pal['bg_tint_mode']
    if tint_mode == 'warm-tint':
        bg_tint = rgb_to_hex(hsl_to_rgb(h, min(s, 0.32) if s > 0.05 else 0.14, 0.955))
    elif tint_mode == 'cool-tint':
        bg_tint = rgb_to_hex(hsl_to_rgb(h, min(s, 0.28) if s > 0.05 else 0.10, 0.95))
    elif tint_mode == 'paper-tint':
        bg_tint = '#F4F2EC'
    else:
        bg_tint = rgb_to_hex(hsl_to_rgb(h, min(s, 0.18), 0.955))

    # Deep dark surface for hero / solution / contrast bands (always high contrast with #FFFFFF)
    dark_mode = pal['bg_dark_mode']
    if dark_mode == 'obsidian-deep':
        bg_dark = rgb_to_hex(hsl_to_rgb(h, min(s, 0.25), 0.10))
    elif dark_mode == 'charcoal-deep':
        bg_dark = rgb_to_hex(hsl_to_rgb(h, min(s, 0.10), 0.12))
    else:
        bg_dark = rgb_to_hex(hsl_to_rgb(h, min(max(s, 0.22), 0.52), 0.15))
    bg_dark = ensure_contrast(bg_dark, ['#FFFFFF'], min_ratio=7.5, prefer_light=False)

    light_surfaces = [bg_base, bg_alt, bg_tint]
    ink = ensure_contrast(pal['ink_base'], light_surfaces, min_ratio=7.0, prefer_light=False)
    ink_muted = ensure_contrast(pal['ink_muted'], light_surfaces, min_ratio=4.7, prefer_light=False)
    ink_on_dark = '#FFFFFF'
    ink_muted_on_dark = ensure_contrast('#CBD5E1', [bg_dark], min_ratio=4.8, prefer_light=True)

    # Brand text color for light backgrounds (AA >= 4.5:1) while keeping original --brand verbatim
    brand_text = ensure_contrast(brand, light_surfaces, min_ratio=4.6, prefer_light=False)
    on_brand = pick_on_color(brand)
    if contrast_ratio(on_brand, brand) < 4.5:
        brand_surface = ensure_contrast(brand, ['#FFFFFF'], min_ratio=4.6, prefer_light=False)
        on_brand_surface = '#FFFFFF'
    else:
        brand_surface = brand
        on_brand_surface = on_brand

    shift = float(pal['accent_shift_deg'])
    accent_sat = min(max(s, 0.45), 0.72) if s > 0.08 else 0.55
    accent_raw = rgb_to_hex(hsl_to_rgb((h + shift) % 360.0, accent_sat, 0.42))
    accent_text = ensure_contrast(accent_raw, light_surfaces, min_ratio=4.6, prefer_light=False)
    accent_on_dark = ensure_contrast(rgb_to_hex(hsl_to_rgb((h + shift) % 360.0, min(accent_sat + 0.1, 0.85), 0.68)),
                                     [bg_dark], min_ratio=4.6, prefer_light=True)

    alpha = float(pal['border_alpha'])
    ink_rgb = hex_to_rgb(ink)
    border = f'rgba({ink_rgb[0]}, {ink_rgb[1]}, {ink_rgb[2]}, {alpha:.2f})'
    border_strong = f'rgba({ink_rgb[0]}, {ink_rgb[1]}, {ink_rgb[2]}, {min(1.0, alpha + 0.20):.2f})'
    border_on_dark = 'rgba(255, 255, 255, 0.22)'

    return {
        'brand': brand,
        'brand_surface': brand_surface,
        'on_brand_surface': on_brand_surface,
        'brand_text': brand_text,
        'bg_base': bg_base,
        'bg_alt': bg_alt,
        'bg_tint': bg_tint,
        'bg_dark': bg_dark,
        'ink': ink,
        'ink_muted': ink_muted,
        'ink_on_dark': ink_on_dark,
        'ink_muted_on_dark': ink_muted_on_dark,
        'accent': accent_text,
        'accent_on_dark': accent_on_dark,
        'border': border,
        'border_strong': border_strong,
        'border_on_dark': border_on_dark,
        'texture_css': pal['texture_css'],
        'hero_surface': pal['hero_surface'],
        'solution_surface': pal['solution_surface'],
        'spec_surface': pal['spec_surface'],
        'contrast_verified': {
            'ink_on_base': round(contrast_ratio(ink, bg_base), 2),
            'ink_muted_on_tint': round(contrast_ratio(ink_muted, bg_tint), 2),
            'brand_text_on_tint': round(contrast_ratio(brand_text, bg_tint), 2),
            'white_on_dark': round(contrast_ratio(ink_on_dark, bg_dark), 2),
            'muted_on_dark': round(contrast_ratio(ink_muted_on_dark, bg_dark), 2),
            'accent_on_base': round(contrast_ratio(accent_text, bg_base), 2),
            'accent_on_dark': round(contrast_ratio(accent_on_dark, bg_dark), 2),
        },
    }


# --- search & reasoning engine --------------------------------------------------------------------

def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r'[a-z0-9가-힣]+', text.lower()) if len(t) >= 2 or t.isdigit()]


def _score_match(query_text: str, haystack: str) -> float:
    q_low = query_text.lower()
    h_low = haystack.lower()
    score = 0.0
    for kw in re.split(r'[,|/]+', h_low):
        kw = kw.strip()
        if not kw:
            continue
        if kw in q_low:
            score += 3.0 + min(len(kw) * 0.15, 2.0)
    for tok in _tokenize(q_low):
        if tok in h_low:
            score += 1.2
    return score


def select_reasoning_and_style(query: str, doc: dict | None, style_override: str | None,
                               variance: int | None, density: int | None, catalog: dict) -> tuple[dict, dict, int, int, str]:
    styles = catalog['styles']
    reasoning = catalog['reasoning']

    combined_parts = [query or '']
    if doc:
        prod = doc.get('product', {})
        combined_parts.append(prod.get('category', ''))
        combined_parts.append(prod.get('name', ''))
        for sec in doc.get('sections', []):
            if sec.get('type') == 'hero':
                combined_parts.append(sec.get('headline', ''))
            elif sec.get('type') == 'structure':
                combined_parts.append('도면 구조 부품')
    combined = ' '.join(p for p in combined_parts if p).strip()

    # Best reasoning rule
    best_rule = reasoning[-1]  # fallback: story-commerce-general
    best_rule_score = 0.0
    for rule in reasoning:
        sc = _score_match(combined, rule['category_keywords'])
        if sc > best_rule_score:
            best_rule_score = sc
            best_rule = rule

    if style_override:
        if style_override not in styles:
            valid = ', '.join(sorted(styles))
            raise SystemExit(f'알 수 없는 스타일 "{style_override}"입니다. 선택 가능: {valid}')
        chosen_style = styles[style_override]
        reason = f'사용자 지정 스타일 ({style_override})'
    else:
        # Check if query directly matches a style's own keywords strongly
        best_style = styles[best_rule['primary_style']]
        best_style_score = 0.0
        for st in styles.values():
            sc = _score_match(query or '', f"{st['style_id']}, {st['name_ko']}, {st['keywords']}")
            if sc > best_style_score:
                best_style_score = sc
                best_style = st
        if best_style_score >= 4.0:
            chosen_style = best_style
            reason = f'요청 키워드 직접 매칭 → {chosen_style["name_ko"]}'
        else:
            chosen_style = styles[best_rule['primary_style']]
            reason = f'상품 범주·추론 규칙({best_rule["rule_id"]}) 기반 추천 → {chosen_style["name_ko"]}'

    res_variance = int(variance) if variance is not None else int(best_rule['default_variance'])
    res_density = int(density) if density is not None else int(best_rule['default_density'])
    res_variance = max(1, min(10, res_variance))
    res_density = max(1, min(10, res_density))
    return best_rule, chosen_style, res_variance, res_density, reason


# --- dials & section blueprint planner ------------------------------------------------------------

def spacing_for_density(density: int) -> dict:
    if density <= 3:
        return {'tier': '여백 중심 룩북 (Spacious)', 'sec_pad_y': '164px', 'sec_pad_x': '64px', 'card_pad': '40px', 'gap': '32px',
                'hero_size': '78px', 'h2_size': '52px', 'body_size': '28px', 'caption_size': '22px'}
    if density <= 7:
        return {'tier': '표준 한국 상세페이지 (Balanced)', 'sec_pad_y': '136px', 'sec_pad_x': '56px', 'card_pad': '32px', 'gap': '24px',
                'hero_size': '72px', 'h2_size': '48px', 'body_size': '27px', 'caption_size': '22px'}
    return {'tier': '정보 밀집 카탈로그 (Dense B2B)', 'sec_pad_y': '104px', 'sec_pad_x': '48px', 'card_pad': '24px', 'gap': '18px',
            'hero_size': '66px', 'h2_size': '44px', 'body_size': '26px', 'caption_size': '22px'}


def variance_note(variance: int) -> str:
    if variance <= 3:
        return '정돈·안정형 (대칭 그리드, 절제된 룰선, 차분한 대비)'
    if variance <= 7:
        return '균형 커머스형 (히어로·해결 2~3곳 강약 반전, 교차 배치, 포인트 프레임)'
    return '과감·비대칭 에디토리얼/포스터형 (오버랩 카드, 스태거드 2열, 사선/강한 프레임, 초대형 타이포)'


def _section_has_common_spec_column(section: dict) -> bool:
    table = section.get('spec_table')
    if not table or len(table.get('rows', [])) < 2:
        return False
    rows = table['rows']
    for i in range(len(table.get('columns', []))):
        if len({re.sub(r'\s+', '', str(r[i])) for r in rows}) == 1:
            return True
    return False


def _stats_values_are_long(section: dict) -> bool:
    items = section.get('items', [])
    if len(items) >= 4:
        return True
    return any(len(str(it.get('value', ''))) >= 6 for it in items)


def plan_sections(doc: dict | None, style: dict, palette: dict, variance: int, catalog: dict) -> list[dict]:
    layouts_by_type: dict[str, list[dict]] = {}
    for row in catalog['layouts']:
        layouts_by_type.setdefault(row['section_type'], []).append(row)

    style_id = style['style_id']
    if doc and doc.get('sections'):
        raw_sections = doc['sections']
    else:
        raw_sections = [
            {'id': 'hero-1', 'type': 'hero'},
            {'id': 'stats-1', 'type': 'stats'},
            {'id': 'pain-1', 'type': 'pain'},
            {'id': 'solution-1', 'type': 'solution'},
            {'id': 'features-1', 'type': 'features'},
            {'id': 'gallery-1', 'type': 'gallery'},
            {'id': 'spec-1', 'type': 'spec'},
            {'id': 'notice-1', 'type': 'notice'},
        ]

    # Preferred surface cycle so consecutive sections never share identical flat white backgrounds
    surface_cycle = ['base', 'tint', 'alt', 'base', 'tint', 'dark']
    prev_surface = None
    prev_pattern_family = None
    planned = []

    for idx, sec in enumerate(raw_sections):
        stype = sec.get('type', 'features')
        sid = sec.get('id', f'{stype}-{idx + 1}')
        candidates = layouts_by_type.get(stype, [])

        def score_layout(row: dict) -> float:
            sc = 0.0
            rec_styles = row['recommended_styles'].split('|')
            if style_id in rec_styles:
                sc += 6.0 - rec_styles.index(style_id) * 0.6
            vmin, vmax = int(row['variance_min']), int(row['variance_max'])
            if vmin <= variance <= vmax:
                sc += 3.0
            else:
                sc -= min(abs(variance - vmin), abs(variance - vmax)) * 1.2
            pid = row['pattern_id']
            # Domain-aware adjustments from input.json
            if stype == 'stats' and _stats_values_are_long(sec) and pid == 'S1':
                sc -= 5.0  # avoid cramped 4-col S1 when values are long
            if stype == 'spec' and _section_has_common_spec_column(sec) and pid == 'SP2':
                sc += 4.5
            if stype == 'features':
                has_imgs = any(it.get('image') for it in sec.get('items', []))
                if not has_imgs and pid in ('F1', 'F4'):
                    sc -= 4.0
                if not has_imgs and pid == 'F2':
                    sc += 3.0
                if has_imgs and pid in ('F1', 'F3', 'F4', 'F5'):
                    sc += 2.0
            if stype == 'how_to' and len(sec.get('steps', [])) > 3 and pid == 'HT1':
                sc -= 5.0
            if stype == 'targets' and sec.get('groups') and pid in ('T1', 'T2'):
                sc += 3.0
            # Penalize repeating the exact same visual card archetype back-to-back
            family = 'card-grid' if any(k in row['name_ko'] for k in ('타일', '카드', '벤토')) else row['pattern_id']
            if family == prev_pattern_family:
                sc -= 2.5
            return sc

        chosen = max(candidates, key=score_layout) if candidates else {
            'pattern_id': 'CUSTOM', 'name_ko': stype, 'rhythm': '밀', 'visual_recipe': '입력 구조에 맞춘 맞춤 배치'
        }
        prev_pattern_family = 'card-grid' if any(k in chosen['name_ko'] for k in ('타일', '카드', '벤토')) else chosen['pattern_id']

        # Surface selection with guaranteed alternation
        if stype == 'hero':
            surf = palette['hero_surface']
        elif stype == 'solution':
            surf = palette['solution_surface']
        elif stype == 'spec':
            surf = palette['spec_surface']
        elif stype == 'notice':
            surf = 'alt'
        elif stype == 'pain':
            surf = 'dark' if palette['solution_surface'] != 'dark' else 'alt'
        elif stype == 'stats' and chosen['pattern_id'] == 'S3':
            surf = 'dark'
        else:
            surf = surface_cycle[idx % len(surface_cycle)]

        # Normalize brand-deep -> dark for surface token mapping
        if surf == 'brand-deep':
            surf = 'dark'
        if surf == prev_surface and stype != 'notice':
            for alt_surf in ('tint', 'base', 'alt', 'dark'):
                if alt_surf != prev_surface and not (stype == 'spec' and alt_surf == 'dark'):
                    surf = alt_surf
                    break
        prev_surface = surf

        planned.append({
            'id': sid,
            'type': stype,
            'pattern_id': chosen['pattern_id'],
            'pattern_name': chosen['name_ko'],
            'rhythm': chosen['rhythm'],
            'surface': surf,
            'visual_recipe': chosen['visual_recipe'],
        })

    return planned


# --- token & brief formatters ---------------------------------------------------------------------

def build_design_system(query: str = '', input_path: Path | None = None, style_id: str | None = None,
                        brand_override: str | None = None, variance: int | None = None,
                        density: int | None = None) -> dict:
    catalog = load_catalog()
    doc = json.loads(input_path.read_text(encoding='utf-8')) if input_path else None
    brand_hex = brand_override or (doc.get('product', {}).get('brand_color') if doc else None)

    rule, style, res_var, res_den, reason = select_reasoning_and_style(
        query, doc, style_id, variance, density, catalog
    )
    palette = derive_palette(style['style_id'], brand_hex, catalog)
    spacing = spacing_for_density(res_den)
    sections = plan_sections(doc, style, palette, res_var, catalog)

    font_ids = []
    for key in ('heading_font', 'body_font', 'display_font'):
        fid = style[key]
        if fid not in font_ids:
            font_ids.append(fid)

    return {
        'product': doc.get('product', {}).get('name') if doc else (query or '상세페이지'),
        'category': doc.get('product', {}).get('category', '') if doc else '',
        'style': style,
        'reasoning_rule': rule['rule_id'],
        'selection_reason': reason,
        'alt_styles': [s for s in rule['alt_styles'].split('|') if s != style['style_id']],
        'dials': {
            'variance': res_var,
            'variance_note': variance_note(res_var),
            'density': res_den,
            'density_tier': spacing['tier'],
        },
        'fonts': [{'id': fid, **FONT_META[fid]} for fid in font_ids],
        'typography': {
            'heading_family': FONT_META[style['heading_font']]['family'],
            'body_family': FONT_META[style['body_font']]['family'],
            'display_family': FONT_META[style['display_font']]['family'],
            'hero_size': spacing['hero_size'],
            'h2_size': spacing['h2_size'],
            'body_size': spacing['body_size'],
            'caption_size': spacing['caption_size'],
        },
        'palette': palette,
        'spacing': spacing,
        'shape': {
            'radius_card': style['radius_card'],
            'radius_photo': style['radius_photo'],
            'border_style': style['border_style'],
            'shadow_style': style['shadow_style'],
            'surface_texture': style['surface_texture'],
        },
        'big_moments': rule['big_moments'],
        'anti_patterns': f"{style['anti_patterns']} | {rule['avoid_ai_slop']}",
        'sections': sections,
    }


def format_css_tokens(ds: dict) -> str:
    pal = ds['palette']
    sp = ds['spacing']
    ty = ds['typography']
    sh = ds['shape']
    links = '\n'.join(f'<link rel="stylesheet" href="{f["href"]}">' for f in ds['fonts'])
    return f"""<!-- 스타일: {ds['style']['style_id']} ({ds['style']['name_ko']}) | variance={ds['dials']['variance']} density={ds['dials']['density']} -->
{links}
<style>
:root {{
  /* Brand & Semantic Palette (WCAG AA verified) */
  --brand: {pal['brand']};
  --brand-surface: {pal['brand_surface']};
  --on-brand-surface: {pal['on_brand_surface']};
  --brand-text: {pal['brand_text']};
  --accent: {pal['accent']};
  --accent-on-dark: {pal['accent_on_dark']};

  /* Surfaces (3~4단계 배경 전환용) */
  --bg-base: {pal['bg_base']};
  --bg-alt: {pal['bg_alt']};
  --bg-tint: {pal['bg_tint']};
  --bg-dark: {pal['bg_dark']};

  /* Ink & Borders */
  --ink: {pal['ink']};
  --ink-muted: {pal['ink_muted']};
  --ink-on-dark: {pal['ink_on_dark']};
  --ink-muted-on-dark: {pal['ink_muted_on_dark']};
  --border: {pal['border']};
  --border-strong: {pal['border_strong']};
  --border-on-dark: {pal['border_on_dark']};

  /* Typography (local OFL library only) */
  --font-heading: {ty['heading_family']};
  --font-body: {ty['body_family']};
  --font-display: {ty['display_family']};
  --size-hero: {ty['hero_size']};
  --size-h2: {ty['h2_size']};
  --size-body: {ty['body_size']};
  --size-caption: {ty['caption_size']};

  /* Rhythm, Shape & Depth */
  --sec-pad-y: {sp['sec_pad_y']};
  --sec-pad-x: {sp['sec_pad_x']};
  --card-pad: {sp['card_pad']};
  --gap: {sp['gap']};
  --radius-card: {sh['radius_card']};
  --radius-photo: {sh['radius_photo']};
  --border-card: {sh['border_style']};
  --shadow-card: {sh['shadow_style']};
  --texture: {pal['texture_css']};
}}
</style>"""


def format_markdown(ds: dict) -> str:
    st = ds['style']
    pal = ds['palette']
    dials = ds['dials']
    cv = pal['contrast_verified']
    lines = [
        f"# 상세페이지 디자인 시스템 — {ds['product']}",
        '',
        f"- **선택 스타일**: `{st['style_id']}` — **{st['name_ko']}** ({st['archetype']})",
        f"- **선정 근거**: {ds['selection_reason']}",
        f"- **다른 스타일로 바꾸기**: `{'`, `'.join(ds['alt_styles'])}` (`--style <id>`로 즉시 전환)",
        f"- **디자인 다이얼**: `--variance {dials['variance']}/10` ({dials['variance_note']}) · `--density {dials['density']}/10` ({dials['density_tier']})",
        '',
        '## 1. 색상 팔레트 (WCAG AA 자동 검증 완료)',
        '| 토큰 | 값 | 용도 | 대비 확인 |',
        '|---|---|---|---|',
        f"| `--brand` | `{pal['brand']}` | 원본 브랜드 색(선·장식·도형) | — |",
        f"| `--brand-text` | `{pal['brand_text']}` | 밝은 바탕 위 브랜드 강조 글자 | 틴트 대비 **{cv['brand_text_on_tint']}:1** |",
        f"| `--bg-base` / `--bg-alt` / `--bg-tint` | `{pal['bg_base']}` / `{pal['bg_alt']}` / `{pal['bg_tint']}` | 밝은 섹션 3단 교차 바탕 | 본문 **{cv['ink_on_base']}:1** / 보조 **{cv['ink_muted_on_tint']}:1** |",
        f"| `--bg-dark` | `{pal['bg_dark']}` | 히어로·해결 반전 어두운 바탕 | 흰 글자 **{cv['white_on_dark']}:1** / 보조 **{cv['muted_on_dark']}:1** |",
        f"| `--accent` / `--accent-on-dark` | `{pal['accent']}` / `{pal['accent_on_dark']}` | 소량 포인트(번호·밑줄·아이콘) | 밝은 바탕 **{cv['accent_on_base']}:1** / 어두운 바탕 **{cv['accent_on_dark']}:1** |",
        '',
        '## 2. 글꼴 & 형태·그래픽 문법',
        f"- **로컬 글꼴 link**: {', '.join('`' + f['href'] + '`' for f in ds['fonts'])}",
        f"- **글자 크기(860px 기준)**: 히어로 `{ds['typography']['hero_size']}` · 섹션 제목 `{ds['typography']['h2_size']}` · 본문 `{ds['typography']['body_size']}` · 라벨/표 `{ds['typography']['caption_size']}` (최소 22px, `word-break: keep-all`)",
        f"- **모서리·테두리·그림자**: 카드 `{st['radius_card']}` / 사진 `{st['radius_photo']}` / 테두리 `{st['border_style']}` / 그림자 `{st['shadow_style']}`",
        f"- **표면 질감(`--texture`)**: `{st['surface_texture']}` (`{pal['texture_css']}`)",
        f"- **핵심 그래픽 모티프**: {st['graphic_motifs']}",
        f"- **큰 순간 3곳**: {ds['big_moments']}",
        '',
        '## 3. 섹션별 배치 설계도 (연속 중복·단조로움 방지)',
        '| 섹션 (`data-section`) | 패턴 | 리듬 | 바탕 토큰 | 상세페이지 연출 지침 |',
        '|---|---|---|---|---|',
    ]
    surf_token = {'base': '--bg-base', 'alt': '--bg-alt', 'tint': '--bg-tint', 'dark': '--bg-dark'}
    for s in ds['sections']:
        lines.append(
            f"| `{s['id']}` ({s['type']}) | **{s['pattern_id']}** {s['pattern_name']} | [{s['rhythm']}] | `{surf_token.get(s['surface'], '--bg-base')}` | {s['visual_recipe']} |"
        )
    lines += [
        '',
        '## 4. 피해야 할 AI-Slop 패턴 (AVOID)',
        f"- {ds['anti_patterns']}",
        '',
        '## 5. `render.py` 0-오류 호환 체크',
        '- 입력 JSON 문구는 한 글자도 바꾸지 않는다. 라벨(`POINT`, `HOW TO USE`)·순서 번호(`01`, `STEP 02`)는 원문과 별도 `<span>`에 둔다.',
        '- SVG 장식·아이콘·지시선은 인라인 `<svg>`로 자유롭게 쓰되 `<text>`, `<title>`, `<desc>`를 넣지 않는다.',
        '- 제품 사진에 색 필터(`filter`·`mix-blend-mode`·반투명 색 덮개)를 쓰지 않는다(`drop-shadow`·`box-shadow`만 허용).',
        '- CSS `content`로 글자를 넣지 않는다. 외부 URL·`@import`·`<script>`·이모지 금지.',
        '',
        '## 6. 바로 붙여넣는 CSS 토큰 (`--tokens css`)',
        '```html',
        format_css_tokens(ds),
        '```',
    ]
    return '\n'.join(lines)


def format_style_list(catalog: dict) -> str:
    lines = [
        '# 선택 가능한 상세페이지 디자인 스타일 (12종)',
        '',
        '| style_id | 스타일 이름 | 성격(Archetype) | 추천 상품 | 글꼴(제목/본문) |',
        '|---|---|---|---|---|',
    ]
    for sid, st in catalog['styles'].items():
        lines.append(
            f"| `{sid}` | **{st['name_ko']}** | {st['archetype']} | {st['best_for']} | `{st['heading_font']}` / `{st['body_font']}` |"
        )
    lines += [
        '',
        '사용 예: `python scripts/design_system.py --input input.json --style musinsa-lookbook --variance 8 --density 4`',
    ]
    return '\n'.join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('query', nargs='*', help='상품/분위기 키워드 (예: "화장품 핸드크림 감성")')
    parser.add_argument('--input', type=Path, dest='input_path', help='승인 입력 JSON(draft.json / input.json)')
    parser.add_argument('--style', dest='style_id', help='12종 스타일 중 직접 지정 (--list-styles로 확인)')
    parser.add_argument('--brand', help='브랜드 HEX 색상 직접 지정 (기본: input.json의 brand_color)')
    parser.add_argument('--variance', type=int, help='레이아웃 과감함 1~10 (1~3 정돈, 4~7 균형, 8~10 비대칭/포스터)')
    parser.add_argument('--density', type=int, help='정보 밀도 1~10 (1~3 여백 룩북, 4~7 표준, 8~10 밀집 카탈로그)')
    parser.add_argument('--tokens', choices=['css', 'json'], help='디자인 토큰만 출력 (css 또는 json)')
    parser.add_argument('--list-styles', action='store_true', help='선택 가능한 12종 디자인 스타일 목록 출력')
    parser.add_argument('--persist', type=Path, help='생성 결과를 파일로 저장 (이미 있으면 --force 필요)')
    parser.add_argument('--force', action='store_true', help='--persist 시 기존 파일 덮어쓰기 허용')
    args = parser.parse_args(argv)

    catalog = load_catalog()
    if args.list_styles:
        print(format_style_list(catalog))
        return 0

    query = ' '.join(args.query).strip()
    ds = build_design_system(
        query=query,
        input_path=args.input_path,
        style_id=args.style_id,
        brand_override=args.brand,
        variance=args.variance,
        density=args.density,
    )

    if args.tokens == 'css':
        output = format_css_tokens(ds)
    elif args.tokens == 'json':
        output = json.dumps(ds, ensure_ascii=False, indent=2)
    else:
        output = format_markdown(ds)

    if args.persist:
        if args.persist.exists() and not args.force:
            raise SystemExit(f'이미 파일이 있습니다(덮어쓰려면 --force): {args.persist}')
        args.persist.parent.mkdir(parents=True, exist_ok=True)
        args.persist.write_text(output + '\n', encoding='utf-8')
        print(f'저장 완료: {args.persist}')
    else:
        print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
