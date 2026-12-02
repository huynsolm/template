# v3 재검수 반영 확인 보고서 — GEMINI
검수자 도구·모델: Antigravity (Google DeepMind, 환경 내 정확한 모델 버전 문자열 미표시) / 검수 날짜: 2026-12-01 / 검수 커밋: 49ac9971cd8e542f1b554ba4d2e17ac27397e786 (코드 커밋 `2542b0d`, 요청서 커밋 `49ac997`)

## 요약
- **판정: 조건부** (Critical 0건, v3 지적 8행 전부 해소 확인, 48개 테스트·불변 확인·0~6단계 흐름 통과. 다만 요청서 3.2절의 부작용 점검에서 실측 재현된 `render.py`의 소규모 결함 2건(`VF-1` `claim_candidates`, `VF-2` `glued`)이 확인됨. 두 건 모두 v3 패키지를 건드리지 않고 `render.py` ~15줄 수정으로 해소 가능하므로 반영 후 파일럿 착수를 권장)
- **실행 결과**:
  - 불변 확인(`git diff --stat ad30461..HEAD -- detail-page-auto skills/detail-page-design/comparison/packages skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md`): **완전히 비어 있음(0 변경)**.
  - 패키지 해시 확인: `hand-cream-v3`·`ventilation-box-v3`의 `MANIFEST.json` 파일 해시, `instructions_sha256`, `references_sha256` 모두 현재 파일과 일치.
  - 자동 테스트(`pytest tests -v -p no:cacheprovider`): **`48 passed` (194.67s, Chromium 159.0.8154.6)**, 테스트 후 `git status --porcelain=v1` 깨끗함.
    - 참고(환경 차이): 이 VM에 `detail-page-auto/.venv`가 없어 시스템 Python 3.12 + 사전 설치된 Playwright 1.65.2·Pillow 13.0.0·Chromium 159.0.8154.6 및 `/opt/pipx/venvs/pytest`로 실행함.
  - 흐름 재현(`comparison/README.md` 0~6단계, 임시 폴더 `--config`·`--runs`·`--packages` 지정): **`hand-cream-v3` 기준 전 단계 통과** (따옴표 없는 `src=/mnt/data/...` 포함 → 1·2라운드 → `check_run` → `feedback --packages` → `blind_sheet --packages` → `report`, `FLOW_OK: True`, 커밋 파일 무변경).
  - TOML 확인: `.gemini/commands/review/skill-v3-fix.toml` 포함 4개 TOML 파일 모두 `tomllib` 파싱 통과.
  - **실행 못함**:
    - `file://` 차단 관리형 Chromium 환경 실행: 이 VM은 일반 Chromium 환경이라 `127.0.0.1` 루프백 서버 테스트로만 확인.
    - 실제 Gemini CLI 실행(`/review:skill-v3-fix GEMINI`): 이 VM에 `gemini` CLI 미설치로 TOML 문법만 확인.

## v3 지적 해소 확인
| 지적 | 판정 | 근거 |
|---|---|---|
| GEMINI V3-1 | **부분 해결** (부작용 `VF-2`) | `render.py` `glued`·`joined`·`_joins_number` 도입 및 `'' in '.,'` 버그 수정으로 `gap: 24px` 배지 + `320 mm` 통과, 붙은 `<span>1</span><span>3개</span>` `ADDED_NUMBER` 검출 확인(`test_separate_elements_do_not_join_numbers_but_glued_ones_do` 통과). 다만 `max(prev.size, cur.size)` 기준이라 `64px` 대형 수치 옆 `gap: 16px` 배지는 여전히 `ADDED_NUMBER` 오탐(`VF-2`). |
| GEMINI V3-2 / CODEX #5 | **부분 해결** (부작용 `VF-1`) | `word_pattern`·`negated` 도입으로 `QUICK CHECK`·`OF DAILY`·`BACKCASE` 오탐 해소, `KC 인증` 검출, 문장 단위 부정 표시 확인(`test_latin_claim_words_need_word_boundaries_and_negation_is_per_match` 통과). 다만 `claim_candidates`가 `item['text']` 전체를 스캔하고 `norm(word)` 사전 필터를 써서 승인 원문 누출·중복·`No 1` 누락 발생(`VF-1`). |
| GEMINI V3-3 | **해결** | `consume_counts`·`coverage`가 구간 내 긴 필수 문구(주석 `가상 사양이며…`)를 먼저 소비하므로 공통 값 `가상 사양` 누락 시 `MISSING_REQUIRED` 검출, 정상 SP2 통과 확인(`test_common_value_inside_the_note_does_not_count` 통과). |
| CODEX V3 #2 | **해결** | `in_order`·`spec_rows_linked`로 행 값 맞바꿈 시 `SPEC_ROW_LINK` 경고 + `visual_checks` 기록, 정상 표·2단 카드 그리드 + SP2 상자는 경고 없음 확인(`test_swapped_spec_values_are_flagged_for_a_person` + 추가 배치 실측). |
| GEMINI V3-4 / CODEX V3 #4 | **해결** | `COLLECT_JS`·`classify_text`에서 SVG `<image href="data:…">`는 `DATA_IMAGE`, SVG `<text>`·`<title>`·`<desc>`는 `SVG_TEXT` 오류로 검출되고 글자 없는 SVG 아이콘·`xmlns`는 오류 없음 확인(`test_svg_images_and_svg_text` + `<desc>`·아이콘 단독 실측). |
| GEMINI V3-5 / CODEX V3 #1 | **해결** | `feedback.py:build_feedback`이 `verify_attempt`로 검사 해시를 대조해 변조된 `check-report.json`을 거부하고, `fixed` 렌더링 실패 시 고정 한 줄(`HTML을 브라우저에서 열 수 없었습니다.`) 출력, `report.py`에 `렌더링 실패`와 라운드 경고 표시 확인(`test_feedback_requires_the_recorded_check_and_handles_render_failure` 통과). |
| GEMINI V3-6 / CODEX V3 #3 | **해결** | `common.py:apply_allowed_fixes`에서 바꿀 것이 없는 `srcset`·`data:`·원격 후보·`<style>` 내 `/* ... */` 주석이 바이트 그대로 보존되고 따옴표 없는 `src=` 정상 보정 확인(`test_path_fixes_keep_srcset_text_and_handle_unquoted_attributes` + 추가 5종 실측). |
| GEMINI V3-7 / CODEX V3 #6 | **해결** | `comparison/README.md:41`이 `5단계`로, `COMPARISON_PLAN.md:141`이 `할인·판촉`으로 정정됐고, `<title>` 규칙도 `SVG_TEXT` 오류로 지시문과 일치함. |

## 새 동작의 부작용
| # | 점검 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | `glued` 화면 위치 기반 숫자 이어짐 판정 | **부작용 확인 (`VF-2`)** | `0.35 * max(prev.size, cur.size)`가 `max`를 사용해 `design-principles.md` 권장 대형 수치(`64~96px`) 옆의 `01` 배지(`26px`)에서 **16~33px의 정상적인 시각 간격**까지 이어진 것으로 오판 → `ADDED_NUMBER: "50 mL"` 오탐 실측(`gap: 16px`, `font-size: 64px`). |
| 2 | `consume_counts` 긴 필수 문구 우선 계산 | **통과 (부작용 없음)** | `spec-1` 내부 필수 항목(`required_items`의 `sid` 범위)끼리만 문자를 소비하므로 FAQ 등 다른 구간의 문장과 간섭하지 않고, `hand-cream-v3`의 `무향`/`향`과 `ventilation-box-v3`의 주석/`가상 사양`에서도 정상 페이지를 덜 세지 않음. |
| 3 | `SPEC_ROW_LINK` 흔한 표 배치 오탐 여부 | **통과 (허용 범위)** | 일반 `<table>`, 2단 카드 그리드(`<dt>`/`<dd>`), SP2 공통 사양 별도 상자 모두 경고 0건 실측. 카드 안에서 값을 라벨보다 먼저 둔 배치(`<strong>AC 220V</strong><span>사용 전압</span>`)에서는 경고가 뜨나, 오류가 아닌 사람 확인(`visual_checks`)이므로 설계 의도에 부합. |
| 4 | 화면 글자 기반 표현 후보 탐색 시 승인 원문 누출 여부 | **부작용 확인 (`VF-1`)** | `claim_candidates`가 `word_pattern(word).finditer(text)`를 미커버 구간이 아닌 `item['text']` 전체에 돌려 ① 같은 텍스트 노드의 승인 원문 단어 누출, ② 미커버 구간 2개 이상일 때 후보 중복, ③ `norm('No. 1')` 사전 필터 때문에 점 없는 `No 1` 후보 누락을 모두 실측 확인. |
| 5 | `SVG_TEXT` 글자 없는 아이콘·`xmlns` 오탐 여부 | **통과 (부작용 없음)** | `<svg xmlns="http://www.w3.org/2000/svg"><circle .../></svg>` 및 `<path .../>` 단독 아이콘에서 `SVG_TEXT`·`EXTERNAL_URL` 모두 0건, `<text>`·`<title>`·`<desc>`는 각각 정확히 1건씩 `SVG_TEXT` 오류 발생 확인. |

## 새 발견 사항
| # | 심각도 | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
|---|---|---|---|---|---|
| VF-1 | Important | `scripts/render.py` (`claim_candidates`) | ① 한 텍스트 노드에 승인 원문과 추가 문구가 함께 있고 같은 단어가 겹치면 `word_pattern(word).finditer(text)`가 `item['text']` 전체를 스캔해 **승인 원문 안의 단어까지 후보로 누출**됨. ② 한 노드에 미커버 구간이 2개 이상이면 구간마다 `text` 전체를 다시 훑어 **후보가 중복 집계**됨. ③ 473줄 `if norm(word).lower() not in folded`가 `'No. 1'`을 점 포함 `'no.1'`로 비교해, `word_pattern`이 원래 잡으려던 점 없는 **`No 1`·`No1`이 후보에서 누락**됨(`ADDED_NUMBER`는 잡히나 `claim_candidates` 0건). | `hand-cream-v3`에 `<p>미백·주름 개선 기능성 화장품이 아닙니다. 미백 강조</p><p>최고! 가상 데일리 핸드크림 최고!</p><span>No 1</span>` 삽입 후 `render.run()` 실행 → ① 승인 문장 속 `미백`(`negated_context: true`)이 후보로 누출, ② `최고`가 2건이 아닌 4건으로 중복, ③ `No 1`은 후보 0건. | `mask[start:start+len(node)]`를 공백 포함 원문 `item['text']`의 문자 인덱스로 사상해, 미커버 문자만 남긴 문자열(또는 미커버 오프셋 범위 목록)에서 `word_pattern(word).finditer(...)`를 노드당 1회만 실행하고 `norm(word)` 사전 필터를 제거. 각 일치 위치가 미커버 오프셋과 겹칠 때만 후보에 추가하고 `negated(item['text'], match.start())` 호출. |
| VF-2 | Important | `scripts/render.py` (`glued`) | `gap <= 0.35 * max(prev.get('size', 0), cur.get('size', 0))`가 큰 쪽 글자 크기(`max`)를 기준으로 삼아, `design-principles.md` 권장 대형 수치(`64~96px`) 옆에 `01` 배지(`26px`)를 같은 줄에 `gap: 16~33px`로 둔 정상 디자인에서 `glued == True`가 되어 **`ADDED_NUMBER` 오류 오탐**이 발생함. | `hand-cream-v3` `stats-1`을 `<div style="display:flex;align-items:center;gap:16px"><span>01</span><strong style="font-size:64px">50 mL</strong><span>용량</span></div>`으로 작성해 `render.run()` 실행 → `ADDED_NUMBER: 원문에 없는 숫자가 들어간 글자: "50 mL"` 오류 발생. | `max` 대신 `min(prev.get('size', 0), cur.get('size', 0))`과 더 좁은 계수(예: `<= 0.15 * min(...)` 또는 `<= 4`px)를 사용. 실제로 붙어 읽히는 `<span>1</span><span>3개</span>`의 `gap`은 `~0px`이므로 잡힘을 유지하면서 `gap: 16px` 배지 오탐을 막을 수 있음. |

> **알려진 한계·보류 사항 확인**: `REVIEW_REQUEST_SKILL_V3_FIX.md` 4절의 한계(`-3개` 음수 기호 미구분, 짧은 원문 값 장식 반복, 사진 위 덮개·변형, 사진·그라데이션 위 대비, 운영자 자기 신고, `SPEC_ROW_LINK` 경고 수준)와 보류 항목(피드백 30건 배분, 상품별 보고서 표, 다중 완성 HTML 처리)은 위 새 발견 사항에 포함하지 않았습니다.

## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
|---|---|---|---|
| — | (없음) | 추가 실험 조건 변경 제안 없음 | `VF-1`·`VF-2` 모두 고정 패키지 v3·지시문·평가 기준을 건드리지 않고 `scripts/render.py`만 수정해 해소 가능. |
