# 상세페이지 디자인 스킬·비교 파일럿 도구 재검수 보고서 — GEMINI
검수자 도구·모델: Antigravity (Google DeepMind, 환경 내 정확한 모델 버전 문자열 미표시) / 검수 날짜: 2026-12-01 / 검수 커밋: f510046251539dde27015284683b07cce6cdb6f6

## 요약
- **판정: 조건부 통과 (`#R-1` 1건 수정 후 파일럿 진행 가능)**
- 1차 검수(`SKILL_REVIEW_GEMINI.md`, 커밋 `f4f8505`)의 Critical 3건은 모두 정확히 수정됐고, 전체 19건 중 18건이 코드·회귀 테스트로 해소됐다.
- 다만 `#7` 수정 과정에서 도입된 `spec_table` 셀 횟수 검사가 실제 파일럿 패키지 `ventilation-box-v2`에서 `PROMPT.md`가 허용한 **SP2("공통 사양 + 차이 표") 패턴을 오류로 오탐하는 회귀(`#R-1`, Important)**가 확인됐다. `#R-1`만 보완하면 기술적 장애 없이 파일럿 진행 가능하다.
- **실행 결과**:
  - `git diff --stat 7e2ce7d..HEAD -- detail-page-auto`: 비어 있음(`detail-page-auto/` 미변경 유지).
  - 자동 테스트(`pytest tests -v -p no:cacheprovider`): **`28 passed` (102.44s)** — 기존 12개 + 회귀 테스트 16개 전원 통과, 실제 Chromium 159.0.8154.6 렌더링. 테스트 후 `git status --porcelain=v1` 깨끗함.
    - 참고(환경 차이): 이 VM에 `detail-page-auto/.venv`가 없어 시스템 Python 3.12 + 사전 설치된 Playwright 1.65.2·Pillow 13.0.0·Chromium 159.0.8154.6 및 `/opt/pipx/venvs/pytest`로 실행함.
  - v2 패키지 무결성·흐름 재현: `hand-cream-v2`·`ventilation-box-v2` `MANIFEST.json` 해시 전원 일치(`No. 1` 정상, `No.?s*1` 제거 확인). 임시 폴더에서 `hand-cream-v2` 기준 CRLF + 선행 CSS 블록 + `service_error` 재시도 포함 1·2라운드 → 검사 → 피드백 → 블라인드 시트 → 보고서 흐름 통과.
  - 브라우저 UI 검증: `blind_sheet.py`의 상품 내 순위 중복 차단 JS를 실제 Chromium에서 실행해 차단 동작 확인(`같은 상품 안에서 순위가 겹칩니다: hand-cream-v2 — 순위를 서로 다르게 고르세요.`).
  - **실행 못함**:
    - 실제 Gemini CLI 실행 확인: 이 VM에 `gemini` CLI 미설치.
    - 실제 Windows OS 실행: `nturl2path.url2pathname`으로 `file:///C:/%EC%9E%91%EC%97%85%20%ED%8F%B4%EB%8D%94/cream-hero.png` → `'C:\\작업 폴더\\cream-hero.png'` 변환을 검증함.

## 1차 발견 사항(#1~#19) 해결 확인
| 1차 # | 원래 심각도 | 재검수 판정 | 확인 근거 |
|---|---|---|---|
| 1 | Critical | **해결** | `render.py:472-476` `local_path()`가 `urlparse`+`url2pathname`·`unquote` 적용. 한글·공백 폴더 테스트 통과 + `nturl2path` 변환 확인. |
| 2 | Critical | **해결** | `common.py:71-95` 줄 단위 펜스 파서(`code_blocks`)로 CRLF·선행 CSS 블록 정상 처리 확인(단 인라인 백틱 엣지 케이스는 `#R-2` 참고). |
| 3 | Critical | **해결** | `submit.py:35-66` 선검증 후 staging 폴더 작성 → `rename`으로 거절 시 잔여 폴더 없음 및 재제출 성공 확인. |
| 4 | Important | **해결** | `render.py:155-161` HTML/CSS 주석 및 `xmlns="http(s)://www.w3.org/..."` 제외, 실제 외부 URL은 계속 차단 확인. |
| 5 | Important | **해결** | `render.py:52, 380-382` `ORDINAL`을 01~20으로 한정(`No.` 제거)하고 `claim_candidates`를 선행 실행해 `No. 1`·`50`·`99`·`%` 모두 검출 확인. |
| 6 | Important | **해결** | `render.py:206-212, 248` 1×1 canvas sRGB 정규화(`oklch` 등) 및 `opacityOf(el)` 전경 알파 반영 확인. |
| 7 | Important | **부분 해결 (신규 회귀 `#R-1`)** | 승인 문구 누락 오류 승격(`MISSING_TEXT`)과 섹션 범위 검사는 정상 동작하나, `ventilation-box-v2`의 SP2("공통 사양") 패턴에서 `MISSING_REQUIRED` 오탐 회귀 발생(`#R-1`). |
| 8 | Important | **해결** | `check_run.py:32-41, 80-89` 패키지 MANIFEST·파일 해시 검증 추가, 무결성 문제 시 `raw`/`fixed` 모두 미렌더링 및 `check/` 삭제, `blind_sheet.py:41-43` 시트 제외 확인. |
| 9 | Important | **해결** | `common.py:132-172` 원격(`http`/`https`/`//`/`data:`/`blob:`) 및 `<!-- ... -->` 주석 제외 확인. |
| 10 | Important | **해결** | `submit.py:47-48, 82-83, 96-97, 123-128`, `common.py:193-216`, `pilot.py:28`, `report.py:42, 141` — 2라운드 추가 요청 0회, 완전 HTML의 `service_error` 차단, `pilot_id` 분리, `--memory on` 노트 필수, 빈 `--attachments` 거부 모두 확인. |
| 11 | Important | **해결** | `report.py:52-69, 156-192` 재시도 포함 서비스 측 실패 열·판정 대기/오타/무결성 경고 추가, `pilot.py:38-40` 2라운드 중단 표기 확인. |
| 12 | Important | **해결 (일부 한계 문서화)** | `render.py:221, 255-265, 365` 조상 `filter`/`mix-blend-mode`(단독 `drop-shadow` 허용), 중첩 CSS `content`/`attr()` 오류 승격, SVG 소문자 태그 처리 확인. 사진 위 덮개·`transform`/`background-size` 늘어남은 한계로 문서화됨. |
| 13 | Minor | **해결** | `render.py:56-57, 324-326` `alt` 선택화, `staged_count > 0` 시 `"연출 이미지입니다"`를 `added_text`에서 제외 확인. |
| 14 | Minor | **해결** | `render.py:41-49`, `build_package.py:52` 평문 `CLAIM_WORDS` 분리, v1 폐기 후 v2 생성·`pilot-config.json` 갱신 확인. |
| 15 | Minor | **해결** | `common.py:113-116` 완전한 HTML 문서가 1개면 설명용 조각 블록 제외(`used: single_document`) 확인. |
| 16 | Minor | **해결 (30건 배분은 결정 대기)** | `feedback.py:32-37` `truncated` 고정 한 줄만 출력 및 2라운드 제출 후 재생성 차단 확인. |
| 17 | Minor | **해결** | `blind_sheet.py:96-97, 122-123` `copyfile` 적용 및 브라우저 중복 순위 차단 확인(Chromium 실측). |
| 18 | Minor | **해결** | `stage_fonts re.I`, `STARS` `rating` 대조, 파일 누락 무결성 보고, 판정값 검증, 중복 평가 파일 최신본만 집계, `config` 비변이 모두 확인. |
| 19 | Minor | **해결** | `evals/*/graders/01-copy-unchanged.md` 3개 파일의 `BANNED_WORD` 문구 갱신 확인. |

## 신규 발견 사항 (재검수)
| # | 심각도 | 파일:줄 | 내용 | 재현 방법 | 수정 방향 |
|---|---|---|---|---|---|
| R-1 | Important | `skills/detail-page-design/scripts/render.py:107-111, 399-406` | `required_items()`가 `spec_table`의 모든 셀을 행 수만큼 요구하면서, **`PROMPT.md`가 명시적으로 허용한 SP2("공통 사양 + 차이 표") 패턴과 충돌함**. `ventilation-box-v2`의 `"구분"` 열은 4개 행이 모두 `"가상 사양"`인데, 모델이 `input-format.md:29`·`section-patterns.md:74`("모든 행이 같은 값인 열은 '공통 사양'으로 한 번만 보여 줘도 된다")에 따라 `"구분: 가상 사양"`을 한 번만 적으면 `MISSING_REQUIRED` 오류로 오탐됨. | `ventilation-box-v2`에서 `spec-1`을 `<p>공통 사양</p><p>구분</p><p>가상 사양</p>` + 4행(`[항목, 예시 사양]`) + 주석으로 구성해 `render.run()` 실행 → `MISSING_REQUIRED: 사양표이(가) 구간 spec-1에 4번 있어야 하는데 2번입니다: "가상 사양"` 발생. | `required_items()`에서 `spec_table`의 `len(rows) > 1`이고 특정 열의 모든 행 값이 동일한 경우(`len({norm(r[i]) for r in rows}) == 1`), 해당 열 값은 행 수만큼이 아니라 1번만 요구하도록 예외 처리(달라지는 열과 행 값 누락은 기존대로 전수 검사 유지). |
| R-2 | Minor | `skills/detail-page-design/comparison/common.py:71` | `OPEN_FENCE` 정규식(`[^\n]*$`)이 줄 맨 앞에 나온 한 줄 인라인 코드(예: ```` ```html``` 형식으로 작성했습니다. ````)를 여는 코드 펜스로 오인해 뒤따르는 실제 ```` ```html ```` 줄을 `page.raw.html` 본문에 포함시킴. | `common.extract_html('```html``` 형식으로 작성했습니다.\n\n```html\n<!doctype html><html><body>ok</body></html>\n```\n')` → 반환 HTML 첫 줄에 ```` ```html ````가 섞임. | CommonMark 규칙대로 백틱(`` ` ``) 펜스의 info string에서는 백틱 문자를 금지(`(?:(`{3,})[ \t]*([\w+-]*)[^`\n]*\|(~{3,})[ \t]*([\w+-]*)[^\n]*)`). |
| R-3 | Minor | `REVIEW_REQUEST_SKILL.md:15, 59-73`, `skills/detail-page-design/comparison/submit.py:4` | 문서 표기 드리프트: `REVIEW_REQUEST_SKILL.md`에 `COMPARISON_PLAN.md(v0.2)`(현재 `v0.3`), `::before(경고만)`(현재 오류), 수정 전 줄 번호가 남아 있고 `submit.py:4` 사용 예시에 `hand-cream-v1`이 남아 있음. | 파일 내용 확인(`REVIEW_REQUEST_SKILL.md:15, 61`, `submit.py:4`). | Codex 검수 전 `REVIEW_REQUEST_SKILL.md`의 버전·규칙·줄 번호와 `submit.py` 예시 패키지명을 현재 코드에 맞게 정리. |
| R-4 | Minor | `skills/detail-page-design/scripts/render.py:245, 376-379`, `comparison/report.py:140-146` | 잔여 경계 케이스: ① `COLLECT_JS:245`가 배경 레이어 요소 자체의 `opacity`는 합성하지 않음(글자 `opacity`는 수정됨). ② `STARS` 검사가 별 개수는 `rating`과 대조하지만 `review` 섹션 외부에 붙인 별은 차단하지 않음. ③ `report.py:140-146`의 `render_conditions` 비교에 `viewport_width`/`device_scale_factor`/`fonts_dir`/`network`가 포함되지 않음. | 코드 확인. | 필요 시 후속 정리 항목으로 보완(파일럿 진행을 막는 수준은 아님). |

## 실험 조건 변경 제안 5건(사용자 결정 사항) 참고 의견
1차 보고서의 5건 제안은 `SKILL_REVIEW_RESPONSE.md`에 정상적으로 분리·보류되어 있습니다. 파일럿 전 의사결정 시 아래 순서로 판단하시면 비용이 가장 적습니다.
- **즉시 채택 권장 (#2)**: 단일 평가자(=운영자) 파일럿에서 `claim-verdicts.json` 판정을 블라인드 평가 뒤로 미루는 절차 변경은 패키지 재빌드 없이 `README.md`만 조정하면 되며 블라인드 신뢰도를 크게 높입니다.
- **패키지 v3 여부와 묶어 결정 (#1, #3)**: #1(표현 검토 단어 추가)과 #3(지시문에 인라인 SVG·`alt`·`drop-shadow` 명시)은 `PROMPT.md`가 바뀌므로, 둘 중 하나라도 채택할 경우 `#R-1` 수정과 함께 한 번에 v3을 확정하는 것이 깔끔합니다.
- **파일럿 결과 본 뒤 결정 가능 (#4, #5)**: 피드백 30건 코드별 배분(#4)과 보고서 상품별 분리 표(#5)는 파일럿 12건을 돌려 본 뒤 실제 오류 분포를 보고 본 실험 전 반영해도 늦지 않습니다.
