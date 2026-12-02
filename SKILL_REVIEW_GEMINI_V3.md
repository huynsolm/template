# 상세페이지 디자인 스킬·비교 파일럿 도구 재검수 보고서(v3) — GEMINI
검수자 도구·모델: Antigravity (Google DeepMind, 환경 내 정확한 모델 버전 문자열 미표시) / 검수 날짜: 2026-12-01 / 검수 커밋: 83d9f78a5250a37996214968549db7f7bcee2f59 (검수 대상 코드 커밋 `ad30461`, 요청서 커밋 `83d9f78`)

## 요약
- **판정: 조건부** (Critical 0건, 이전 GEMINI 재검수 지적 R-1~R-4 전부 해소, v3 패키지·루프백 렌더링·41개 테스트·0~6단계 흐름 모두 정상 동작. 다만 실제 파일럿 디자인에서 오탐·누락을 일으킬 수 있는 검사기·피드백 Important 5건이 새로 확인됐으며, 모두 **고정 패키지 v3(`PROMPT.md`)를 바꾸지 않고 코드만 고쳐 해소 가능**하므로 수정 후 파일럿 착수를 권장)
- **실행 결과**:
  - `git diff --stat f510046..HEAD -- detail-page-auto`: 비어 있음(`detail-page-auto/` 미변경).
  - 자동 테스트(`pytest tests -v -p no:cacheprovider`): **`41 passed` (154.93s, Chromium 159.0.8154.6)**, 테스트 후 `git status --porcelain=v1` 깨끗함.
    - 참고(환경 차이): 이 VM에 `detail-page-auto/.venv`가 없어 시스템 Python 3.12 + 사전 설치된 Playwright 1.65.2·Pillow 13.0.0·Chromium 159.0.8154.6 및 `/opt/pipx/venvs/pytest`로 실행함.
  - v3 흐름 재현(`comparison/README.md` 0~6단계, 임시 폴더 `--config`·`--runs`·`--packages` 지정): **전 단계 통과** (2개 v3 패키지 × 3개 서비스 × 2라운드 = 12건, 4단계 블라인드 평가 선행 → 5단계 전 보고서 `판정 대기` 경고 확인 → 5단계 `claim-verdicts.json` 판정 → 6단계 최종 보고서 경고 해소·렌더링 조건 전체 출력 확인, 커밋 파일 무변경).
  - v2 vs v3 패키지 비교:
    - `hand-cream-v3`·`ventilation-box-v3` `MANIFEST.json` 파일·지시문(`portable-v1.1`)·참고 기준 해시 전원 일치.
    - `git show 19a442a:.../hand-cream-v2/PROMPT.md` vs `hand-cream-v3/PROMPT.md`: 첫 줄 패키지/지시문 버전, 사진 규칙(그림자), SVG·`alt` 두 줄, 금지 표현 12개 추가(`할인·판촉`), 참고 기준 3줄 외 차이 없음.
    - `ventilation-box-v2` vs `ventilation-box-v3`: 위 항목 외 `required_items()`의 SP2 공통 값 정렬에 따라 "반드시 페이지에 그대로 넣을 문구" 안에서 `- 가상 사양` 항목 위치만 이동(항목 집합 동일).
  - 추가 검증: `render.serve()` 경로 이탈(`../secret.txt`, `%2e%2e/secret.txt`, `/..%2fsecret.txt`) 3종 모두 404 차단 확인, `.gemini/commands/*.toml`(신규 `skill-v3.toml` 포함) `tomllib` 파싱 통과, SVG `<text>` 검출 및 `box-shadow`·`drop-shadow`·`alt` 캡션 유무 통과 확인.
  - **실행 못함**:
    - `file://`을 차단하는 관리형 Chromium 환경 재현: 이 VM의 Chromium은 일반 환경이라 `127.0.0.1` 루프백 제공·`file://` 차단 테스트로만 검증함.
    - 실제 Gemini CLI 실행(`/review:skill-v3 GEMINI`): 이 VM에 `gemini` CLI 미설치로 TOML 문법·내용 대조만 확인.

## 이전 지적 해소 확인 (`SKILL_REVIEW_GEMINI_FIX.md` R-1~R-4)
| 이전 # | 판정 | 근거 |
|---|---|---|
| R-1 (Important) | **해결** (단 보완점 V3-3 확인) | `render.py:required_items`에서 모든 행 값이 같은 열(`common`)을 1회만 요구하도록 수정됐고 `test_common_spec_value_shown_once_is_accepted` 통과. 다만 `ventilation-box-v3`에서 주석 문장 안의 `"가상 사양"`이 공통 값 1회를 대신 만족시키는 경계 케이스(`V3-3`)가 남아 있음. |
| R-2 (Minor) | **해결** | `common.py:OPEN_FENCE`가 백틱 펜스의 정보 문자열에서 백틱을 금지해 `test_inline_triple_backticks_are_not_a_fence` 통과. |
| R-3 (Minor) | **해결** | `REVIEW_REQUEST_SKILL.md`·`submit.py` 예시 표기가 v3·함수명 참조로 정리됨(단 `README.md`·`COMPARISON_PLAN.md`에 경미한 드리프트 2건은 `V3-7` 참고). |
| R-4 (Minor) | **해결** | ① `render.py:COLLECT_JS` 배경 레이어에 `opacityOf(under)` 곱셈 반영, ② `classify_text` 후기 구간 밖 별 `ADDED_STARS` 오류, ③ `report.py:CONDITION_KEYS` 10개 항목(폭·배율·축소 폭·네트워크·제공 방식·페이지 스크립트·글꼴 해시 포함) 비교 모두 확인(`test_background_opacity_and_stars_outside_reviews` 통과). |

## 중점 항목별 판정
| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | 이전 지적 해소 여부 | 통과 | GEMINI 재검수 R-1~R-4 전부 반영·테스트 통과 확인(`SKILL_REVIEW_RESPONSE.md`와 일치). |
| 2 | 회귀 위험이 큰 새 동작 | 조건부 (결함 있음) | ① `127.0.0.1` 루프백 서버·경로 이탈 차단·`--no-proxy-server`·`finally` 종료·`java_script_enabled=False` + `COLLECT_JS` 수집은 안정적. ② 반면 `_joins_number`가 요소 경계 없이 `''.join(nodes)`에 적용돼 **정상 순서 번호 `01` 뒤에 `50 mL`가 오면 `ADDED_NUMBER` 오탐(`V3-1`)**, SP2 공통 값이 주석 부분 문자열로 충족돼 **값 완전 누락 통과(`V3-3`)**, `feedback.py`가 `verify_attempt`를 호출하지 않아 **사후 변조 `check-report.json` 수락 및 `render_errors` 시 `FileNotFoundError`(`V3-5`)**, `srcset` 0건 수정 시 공백 변경 및 원격 URL 콤마 깨짐(`V3-6`) 확인. `MISSING_TEXT`·`NO_SECTION_MARKS` 오류 승격은 정상 디자인에서 과도한 오탐 없음. |
| 3 | v3 변경 | 조건부 (결함 있음) | v2→v3 `PROMPT.md` 변경 범위·해시·승인 원문(`기능성 화장품이 아닙니다` 등) 후보 제외·`box-shadow`/`drop-shadow`/`alt`/SVG `<text>` 검출은 모두 정상. 다만 ① 신규 영문 단어 `KC`·`FDA`가 공백 제거 텍스트(`norm`)에서 단어 경계 없이 매칭돼 **`"QUICK CHECK"`→`KC`, `"OF DAILY"`→`FDA` 오탐(`V3-2`)**, ② `COLLECT_JS`가 `<svg><image href="...">`를 수집하지 않아 **`data:`·미등록 이미지가 `image_checks` 우회(`V3-4`)**, ③ 문서 미세 불일치(`V3-7`). |
| 4 | 절차 (표현 판정 후행) | 통과 | `comparison/README.md` 4단계 블라인드 평가 → 5단계 표현 판정 → 6단계 보고서 순서가 도구 흐름과 정확히 맞고, 5단계 전 보고서에 `판정 대기` 경고가 표시되고 5단계 후 사라짐을 실측 확인(`README.md:41`의 `6단계` 오기만 수정하면 됨). |
| 5 | AGENTS.md 규칙 준수 | 통과 | 유료 API/SDK·채팅 자동화·크롤링·외부 다운로드 없음. `render.serve()`는 `127.0.0.1`에만 바인딩하고 그 외 네트워크 요청 차단. 외부 명령 `render.py:git_commit`은 `shell=False`. 41개 테스트 실행 후 `git status` 깨끗함. 가상 상품·합성 이미지만 사용. `detail-page-auto/` 미변경. |

## 새 발견 사항
| # | 심각도 | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
|---|---|---|---|---|---|
| V3-1 | Important | `scripts/render.py` (`covered_mask`, `occurrences`, `_joins_number`) | `page = ''.join(nodes)`로 서로 다른 DOM 텍스트 노드를 구분자 없이 붙인 뒤 `_joins_number`를 검사해, 합법적인 순서 번호(`01`) 바로 뒤에 숫자로 시작하는 원문 값(`50 mL`, `320 mm`, `2.4 kg`, `3개`)을 배치하거나 숫자 사양 칸 두 개가 이어지면(`<td>100</td><td>200</td>`) 앞뒤 숫자가 붙은 것으로 오판해 **정상 디자인에 `ADDED_NUMBER`(및 단독 출현 시 `MISSING_TEXT`/`MISSING_REQUIRED`) 오탐**이 발생함. | `hand-cream-v3`의 `stats-1`을 `<div><span>01</span><strong>50 mL</strong><span>용량</span></div>`으로 작성해 `render.run()` 실행 → `ADDED_NUMBER: 원문에 없는 숫자가 들어간 글자: "50 mL"` 오류 발생. | `covered_mask`와 `occurrences`에서 `before`/`after` 문자가 **같은 텍스트 노드(또는 공백 없는 인라인 형제)**에 속할 때만 `_joins_number`로 판정하거나, 단독 `ORDINAL` 노드 뒤·블록/별도 요소 경계에서는 숫자 결합으로 보지 않도록 노드 경계 정보를 함께 전달. |
| V3-2 | Important | `scripts/render.py` (`CLAIM_WORDS`, `CLAIM_KINDS`, `claim_candidates`) | v3에 추가된 `KC`·`FDA`(및 기존 `BEST`·`SALE`)가 공백을 모두 제거한 `segment`(`norm`) 위에서 영문 경계 없이 대소문자 무시(`re.I`)로 매칭됨. 디자인에 흔한 영문 섹션 라벨에서 앞 단어 끝과 뒷 단어 시작이 우연히 만나면(`QUICK CHECK`→`QUICKCHECK`, `OF DAILY`→`OFDAILY`, `BLACK COLOR`→`BLACKCOLOR`) **`인증·보장`(`KC`/`FDA`) 후보로 오탐**됨. | 페이지에 `<span>QUICK CHECK</span><span>OF DAILY</span>` 삽입 후 `render.run()` 실행 → `claim_candidates`에 `KC`("QUICK CHECK"), `FDA`("OF DAILY") 2건 오탐. | 영문 전용 단어(`KC`, `FDA`, `BEST`, `SALE`)는 공백이 보존된 원문 텍스트(미커버 구간)에서 ASCII 영문자 경계 `(?<![A-Za-z])...(?![A-Za-z])`로 매칭(`KC인증`처럼 한글이 바로 붙는 경우는 여전히 검출되고 `QUICK CHECK`·`OF DAILY`는 제외됨). |
| V3-3 | Important | `scripts/render.py` (`required_items`, `coverage`) | SP2 공통 사양 예외(`common`)가 1회 출현만 요구하는 반면 `coverage`는 `spec-1` 전체 결합 문자열의 부분 문자열 개수를 셈. `ventilation-box-v3`에서는 주석 `notes[0]`(`"가상 사양이며 실제 제품의 전기·설치 지침으로 사용할 수 없습니다."`) 자체가 `"가상 사양"`을 포함하므로, 모델이 사양표와 공통 사양 어디에도 `"가상 사양"`을 적지 않고 통째로 빼버려도 **0건 오류로 통과**함. | `ventilation-box-v3`의 `spec-1`에서 `"가상 사양"` 셀과 공통 사양을 모두 지우고 `notes[0]`만 남긴 채 `render.run()` 실행 → `MISSING_REQUIRED` 오류 0건. | `spec_table`의 공통 값(또는 셀 값)이 같은 섹션의 `notes` 문자열 안에 부분 문자열로 들어 있는 경우, `notes` 안에 포함된 횟수만큼 요구 횟수에 더하거나(`1 + sum(count_occurrences(norm(n), key) for n in notes)`), 주석 문자열을 제외한 텍스트에서 표 값을 검사. |
| V3-4 | Important | `scripts/render.py` (`COLLECT_JS`, `image_checks`) | `portable-v1.1`은 인라인 `<svg>`에서 외부 참조를 금지하고, `common.py:apply_allowed_fixes`도 SVG `<image href>`/`xlink:href`를 처리하지만, `COLLECT_JS`의 `images` 수집은 `el.tagName === 'IMG'`와 CSS `backgroundImage`만 확인하고 **SVG `<image>` 요소를 누락**함. `<svg><image href="data:image/png;base64,..."/></svg>` 또는 미등록 로컬 파일이 `DATA_IMAGE`·`IMAGE_NOT_IN_SOURCE` 검사 없이 통과함. | 본문에 `<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><image href="data:image/png;base64,..." width="40" height="40"/></svg>` 추가 후 `render.run()` 실행 → `DATA_IMAGE`·`IMAGE_NOT_IN_SOURCE` 오류 0건. | `COLLECT_JS`에서 `el.tagName.toUpperCase() === 'IMAGE'`(SVG `<image>`)의 `href.baseVal` / `getAttribute('href')` / `getAttribute('xlink:href')`도 `images` 목록에 수집해 `image_checks` 적용. |
| V3-5 | Important | `comparison/feedback.py` (`build_feedback`), `comparison/report.py` (`build_report`) | ① `feedback.py`가 `verify_attempt()`를 호출하지 않아 검사 이후 `check/fixed/check-report.json`을 손으로 고쳐도 변조된 오류가 `feedback.md`와 `run-card.json`에 그대로 반영됨. ② `check_run.py`에서 `fixed` 사본이 렌더링 실패(`render_errors['fixed']`)해 `check-report.json`이 없을 때 `feedback.py`가 안내 대신 `FileNotFoundError`로 비정상 종료함. ③ `report.py`가 `render_errors`를 표·경고에 표시하지 않아 양 사본 렌더링 실패 실행이 단순 `—`로 보임. | `check_run` 후 `check/fixed/check-report.json`에 임의 오류 추가 → `feedback.build_feedback()`이 그대로 수락. 해당 파일 삭제 시 `FileNotFoundError` 발생. | ① `feedback.py` 시작 시 `verify_attempt()` 실행(불일치 시 거부, `--packages` 인자 지원). ② `check['fixed']`가 없거나 `render_errors.get('fixed')`가 있으면 명확한 `SystemExit` 안내. ③ `report.py`에서 `render_errors`가 있는 실행을 경고 또는 무결성/오류 열에 표시. |
| V3-6 | Minor | `comparison/common.py` (`apply_allowed_fixes`) | ① `srcset()`이 경로 수정이 0건이어도 무조건 `', '.join(parts)`로 공백을 정규화해 `changes == []`인데도 `page.html != page.raw.html`이 됨. ② 원격 URL에 콤마가 포함된 경우(`https://cdn.example.com/w_400,q_80/a.png 1x`) `value.split(',')`가 URL 중간을 잘라 공백을 삽입, 원격 URL을 손상시킴. ③ `<style>` 블록 안 CSS 주석(`/* url(...) */`)도 `css_urls()`가 치환함. | `apply_allowed_fixes('<img srcset="cream-hero.png 1x,cream-detail.png 2x"><img srcset="https://cdn.example.com/w_400,q_80/a.png 1x">', [...])` → `changes == []`인데 `raw != fixed`이고 원격 URL이 `w_400, q_80`으로 깨짐. | `srcset`에서 실제 치환이 일어난 경우에만 문자열을 갱신하고, `REMOTE` URL이나 콤마 뒤 공백 규칙(HTML srcset 문법: URL 끝 공백/디스크립터 뒤 콤마)을 고려해 파싱. `<style>` 안 `/* ... */` 주석은 `css_urls`에서 건너뜀. |
| V3-7 | Minor | `comparison/README.md:41`, `COMPARISON_PLAN.md:141`, `portable/instructions.md:21` | 문서 미세 불일치 3건: ① `README.md:41`에 "표현 검토 후보 판정은 블라인드 평가가 끝난 뒤(**6단계**)에 한다"고 적혀 있으나 실제 섹션은 **5단계**(6단계는 보고서). ② `COMPARISON_PLAN.md:141`에 `할인·가격`이 남아 있음(v3에서 `할인·판촉`으로 변경). ③ `instructions.md:21`은 SVG `<title>` 금지를 적었으나 `render.py:244`는 `<title>`을 무시함(해롭진 않으나 규칙과 검사 불일치). | 각 파일 해당 줄 확인. | `README.md:41`을 `5단계`로, `COMPARISON_PLAN.md:141`을 `할인·판촉`으로 정정. SVG `<title>`은 무시 의도를 주석/문서에 맞추거나 검사 정책 통일. |
| V3-8 | Minor | `scripts/render.py` (`_joins_number`, `classify_text`) | 숫자로 시작하는 원문 앞에 음수 기호 `-`를 붙여 변조(`3개` → `-3개`)하면 `_joins_number`가 `-`를 숫자 경계로 보지 않아 `3개`를 원문으로 인정하고, 남은 `'-'`는 `not re.search(r'[\w가-힣]', '-')`로 건너뛰어 오류 0건으로 통과함. | `3개`를 `-3개`로 치환 시 `_joins_number('-3개', 1, 3)`이 `False`이고 남은 `'-'` 스킵. | `_joins_number`에서 `text[start].isdigit()`이고 `before in '+-−'`인 경우(숫자 부호 결합)도 경계 위반으로 처리. |

> **알려진 한계·보류 사항 확인**: `REVIEW_REQUEST_SKILL_V3.md` 4절에 명시된 한계(짧은 원문 값 반복, 사진 위 반투명 덮개·`transform`/`background-size` 늘어남, 사진·그라데이션 위 대비, 운영자 자기 신고)와 보류 항목(피드백 30건 배분, 상품별 보고서 표, 다중 완성 HTML 처리)은 위 새 발견 사항에 중복 계상하지 않았습니다.

## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
|---|---|---|---|
| — | (없음) | 추가 실험 조건 변경 제안 없음 | v3에서 사용자 결정(#1·#2·#3)이 이미 확정됐고, 위 `V3-1`~`V3-8`은 모두 고정 패키지 `v3`(`PROMPT.md`)나 실험 조건을 바꾸지 않고 검사·도구 코드와 문서 오기만 고쳐 해결할 수 있음. |
