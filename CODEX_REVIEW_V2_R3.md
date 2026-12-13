# Codex 요청: 디자인 v2 고도화(`v2-r3` · `palette-2`) 검수

> 이 문서를 Codex에 그대로 전달하세요. **코드 수정이 아니라 검수 보고서 작성**을 요청합니다.

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, `ccr-f9c07036-vgvm5j`
- 범위: `7e2ce7d..HEAD` (v2 7종 디자인·색감 고도화 커밋 `65aeaaf` 및 이 문서)
- 기준: `CODEX_TASK_M9.md`, `AGENTS.md`, `CLAUDE_HANDOFF.md`의 "M9 현재 상태", 사용자 결정(상세페이지 v2 7종 개성 강화·`ui-ux-pro-max-skill` 스타일 매핑·절제된 인접 톤 그라데이션·v1 보존)
- 산출물: `V2_R3_REVIEW.md`(한국어) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다.

## 2. 실행
```bash
git fetch origin && git checkout ccr-f9c07036-vgvm5j && git pull --ff-only
cd detail-page-auto
.venv/bin/python -m pytest -q tests/test_m9.py
.venv/bin/python -m pytest -q tests/test_m9_colors.py
.venv/bin/python -m pytest -q tests/test_m9_review.py
.venv/bin/python -m pytest -q tests/test_themes.py
.venv/bin/python -m pytest -q
git status --porcelain=v1
.venv/bin/python tools/make_screenshots.py --m9-only --images /tmp/v2r3-shots --output /tmp/v2r3-out
```
Chromium 경합 방지를 위해 테스트와 캡처 명령은 순서대로 실행한다.

## 3. 변경 요약
- **`core/palette.py` (`VERSION = 'palette-2'`)**
  - `secondary_colors`: 보색성 급변(`hue=0.15`) 대신 인접 톤(`hue=0.055`, 명도·채도 절제)과 스튜디오 소프트 배경(`mix(brand, '#ffffff', 0.88)`)으로 조정. 수동 `secondary_color` 우선 규칙 유지.
  - `bold`·`impact` 상단 띠 그라데이션 톤 완화.
  - 단색 표면 보조 변수 `--brand-soft`, `--brand-line`, `--surface-tint` 추가(그라데이션 아님).
- **`core/render.py`**
  - `V2_RENDER_REVISION`: `'v2-r2'` → `'v2-r3'` 상향(옛 `v2-r2` 스냅샷·승인·갤러리 썸네일 재사용 방지, 보존 유지).
  - `V2_LABELS`에 `'gallery': 'GALLERY'`, `'review': 'REVIEWS'` 추가.
- **`templates/v2/catalog.css` 및 `templates/v2/themes/*.css` (7종)**
  - `ui-ux-pro-max-skill` 스타일 분류를 7개 테마 전체 구간(히어로~구매 안내)에 적용: `modern`(벤토·소프트 카드), `natural`(에디토리얼 매거진·아치·헤어라인), `industrial`(스위스 그리드 기술 카탈로그), `bold`(고대비 에디토리얼), `impact`(포스터·오프셋 섀도), `minimal`(모노크롬 갤러리·넓은 여백), `classic`(정통 카탈로그).
  - 둥근 카드(`cases`, `notes`, `notice-box`, 사진 없는 `feature`)의 굵은 단변 테두리 모서리 왜곡을 내부 포인트 바(`::before`)로 교체.
  - `.hero .price` 와이어프레임 박스 개선, `.section-label` 좌우 장식선에 `currentColor` 상속 적용.
- **테스트·문서·캡처**
  - `tests/test_m9_review.py`: `test_v2_r3_palette_harmony_and_surface_tokens`, `test_v2_r3_gallery_and_review_labels_render_cleanly` 추가.
  - `docs/images/v2-*.png` 8종 갱신, `detail-page-auto/README.md`·`CLAUDE_HANDOFF.md` 갱신.

## 4. 중점 검수 항목
1. **v1·classic v1 불변**: 기존 v1 작업·`classic` v1 픽셀 동일성(`test_classic_pixel_identical_to_original`)·v1 썸네일 캐시 키가 전혀 바뀌지 않았는가.
2. **리비전·팔레트 무효화**: 이전 `v2-r2` / `palette-1`로 만든 미리보기·승인·일괄 승인·갤러리 썸네일이 현재 결과로 재사용되지 않고 새 미리보기/재승인을 요구하는가(옛 결과 폴더는 보존).
3. **색·대비 실측(특히 신규 표면 토큰)**:
   - 그라데이션 21곳 표본 최저 대비 ≥ 4.5 및 실제 DOM 글자색 대조(`#6e6e6e`, `#305b46`, `#ffd400`, `#111111`, `#9ad1ff` 등 극단 브랜드 색 포함).
   - 신규 단색 토큰(`--brand-soft`, `--surface-tint`) 위 글자(`.hero .price`, `.pain-list li::before`, `.parts>div::before`, `.qa h3::before`, `modern`의 `.eyebrow`·`.feature .num`·`.steps li`·`.faq-list .qa` 등)가 모든 브랜드 색에서 실제 AA 4.5:1 이상인지 확인.
   - 그라데이션이 첫 화면·해결 구간에만 쓰이고 표·본문·주석·안내는 단색인지, 사진 필터·블렌드·투명도가 없는지.
4. **7종 레이아웃·여백·규칙**:
   - 글자 하한 22px(라벨 15px), 허용 글꼴(로컬 OFL·Noto CJK만), `validate_css`(외부 URL·주석·`@import` 금지), 가로 넘침 없음(≤ 860px), 텍스트 좌우 안전 여백(40~820px).
   - `impact` 오프셋 그림자(`5px 5px 0`/`6px 6px 0`)와 `minimal` 여백(`104px 64px`)이 가로 넘침·줄바꿈 초과를 일으키지 않는지.
   - `SOLUTION` 그라데이션 위 `.section-label` 좌우 장식선이 7개 테마 모두에서 배경과 충분한 대비를 갖는지.
   - `use_cases`, `target_industries`/`target_uses`, `reviews`가 모두 채워진 상태에서도 M8-A 측정·선택자(`MEASURE_SPEC`)가 정상 동작하는지.
5. **PDF 글자 보존 & 내보내기**:
   - `box-shadow`·신규 스타일·`GALLERY`/`REVIEWS` 라벨이 Chromium PDF 출력 및 `pypdf` 위치 기반 글자 검증(`missing == 0`)을 깨지 않는지(7종 × 샘플 2개 + 후기·적용 사례 포함).
   - 기본 ZIP·플랫폼 프로필 ZIP 정상 여부.
6. **전체 테스트 회귀**: 구현 시에는 4개 묶음(`test_m9.py` 28 + `test_m9_colors.py` 42 + `test_m9_review.py` 34 + `test_themes.py` 65 = 169 passed)만 실행했으므로, 전체 `pytest -q`에서 다른 마일스톤(M1~M8-C, 일괄 작업, 내보내기, UI 등) 회귀가 없는지 확인.

## 5. 구현 측 결정 (동의/반대)
1. HTML 마크업(`templates/v2/sections/*.html`)은 변경하지 않고 CSS(`catalog.css`, `themes/*.css`)와 `V2_LABELS`·`palette.py`만 수정해 기존 `MEASURE_SPEC`·테스트·PDF 텍스트 노드를 보존함.
2. `V2_RENDER_REVISION`을 `v2-r3`로, `palette.VERSION`을 `palette-2`로 올려 이전 v2 렌더와 구분함(`MEASURE_VERSION`은 v1 호환을 위해 유지).
3. `ui-ux-pro-max-skill`의 외부 Google Fonts·애니메이션·호버 규칙은 이 프로젝트 규칙(로컬 OFL 폰트·정적 860px JPG/PDF)에 맞지 않아 제외하고 레이아웃·타이포·표면·색 조화 원칙만 적용함.

## 6. 보고서 형식 (`V2_R3_REVIEW.md`)
```markdown
# v2-r3 디자인 고도화 검수 보고서
## 요약
- 판정: 완료 / 조건부 / 재작업 필요
- 실행 결과
## 검수 항목별 대조표
| 항목 | 판정 | 근거 |
## 발견 사항
| # | 심각도 | 파일:줄 | 내용 | 재현 방법 | 수정 방향 |
## 구현 측 결정에 대한 의견
## 확인 질문
```
