# 확인 검수 5 보고서 — GEMINI
검수자 도구·모델: Antigravity (Google DeepMind, 환경 내 정확한 모델 버전 문자열 미표시) / 검수 날짜: 2026-12-02 / 검수 커밋: 15cd06115473c4e6a9685b0cbe702ce1bca5dd39

## 요약
- **판정: 조건부** (Critical 0건, Important 2건, Minor 1건)
  - 직전 지적 2건(CODEX #1 공백 위치 무관 분리, CODEX #2 화면 배치 순서 무관 숫자 이어짐)은 해결되었고, 기존 72개 자동 테스트·불변 확인·임시 폴더 0~6단계 흐름 재현도 모두 통과했다.
  - 다만 `link_neighbours`가 맞닿은 이웃 1개의 텍스트만 저장하도록 바뀌면서 **① 소수점(`.`)/쉼표(`,`)가 별도 텍스트 노드로 분리된 숫자 변조(`<span>1</span>.<span>3개</span>`, `<span>1</span><span>.</span><span>320 mm</span>` 등)가 직전 커밋 `34a56df` 대비 미검출로 회귀**했고, **② 큰 배경 장식 숫자(`120px`) 위에 일반 크기 원문 수치(`24px`)가 가장자리에서 겹치는 편집형 배치에서 DOM 순서와 무관하게 `ADDED_NUMBER` 오탐이 확대**되어 2라운드 피드백을 오염시킬 수 있다. 고정 패키지 v3·지시문은 수정할 필요가 없으며, `skills/detail-page-design/scripts/render.py`의 위 Important 2건만 보완하고 회귀 테스트를 추가하면 파일럿 진행에 무리가 없다.
- **실행 결과**
  - **대상 커밋 확인**: `git rev-parse HEAD` = `15cd06115473c4e6a9685b0cbe702ce1bca5dd39` (코드 변경 커밋 `660f939` 포함, `34a56df..660f939` 코드 변경은 `skills/detail-page-design/scripts/render.py` 1개 파일뿐).
  - **자동 테스트**: `72 passed in 308.56s` (`skills/detail-page-design/tests/test_comparison.py` + `tests/test_review_fixes.py`, Linux, 시스템 Python 3.12 + Playwright 1.65.2 + Chromium 159.0.8154.6, `-p no:cacheprovider`). `detail-page-auto/.venv`가 환경에 사전 생성되어 있지 않아 동일 버전의 시스템 Python 3.12와 pipx `pytest`로 실행함.
  - **테스트 후 `git status --porcelain=v1`**: 깨끗함(출력 없음).
  - **불변 확인**:
    - `git diff --stat 34a56df..HEAD -- detail-page-auto skills/detail-page-design/comparison skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md`: 비어 있음(변경 0).
    - `hand-cream-v3`(파일 6개)·`ventilation-box-v3`(파일 7개) `MANIFEST.json` 파일 해시, `instructions_sha256`, `references_sha256` 모두 현재 파일과 100% 일치.
    - `.gemini/commands/**/*.toml` 6개(`skill-v3-fix5.toml` 포함) 모두 `tomllib` 구문 검사 통과.
  - **흐름 재현**: 임시 폴더(`/tmp/...`)에서 `--config`·`--runs`·`--packages`로 `ventilation-box-v3` 기준 `comparison/README.md` 0~6단계 전체 재현 성공(`pilot lock/status` → R1 `submit`(row-reverse 변조) → `check_run` `ADDED_NUMBER` 검출 → `feedback.py` 생성 확인 → R2 `submit`(`<span>01 </span><strong>320 mm</strong>`) → `check_run` 오류 0건 → R1·R2 `blind_sheet.py` 및 외부 key 생성 → 가상 평점 JSON 작성 → `report.py` 생성).
  - **실행 못함 — 관리형 Chromium(`file://` 차단 환경)**: 현재 VM의 Chromium(`159.0.8154.6`)은 `file://` 탐색을 차단하는 관리형 브라우저가 아니므로 비관리형 환경에서만 실행함(단, 루프백 서버 사용 및 `file://` 차단 테스트 `test_pages_are_served_on_loopback_and_file_urls_are_blocked`는 통과).
  - **실행 못함 — 실제 `gemini` CLI 명령 인식(`/review:skill-v3-fix5 GEMINI`)**: VM에 `gemini` CLI가 설치되어 있지 않아 TOML 문법 검사만 수행함.

## 직전 지적 해소 확인
| 지적 | 판정(해결/부분/미해결) | 근거 |
|---|---|---|
| CODEX #1 (`<span>01</span> <strong>320 mm</strong>` 등 공백 위치 4종) | 해결 | `COLLECT_JS`(`render.py:255-256`)가 `raw.search(/\S/)` ~ `raw.length - raw.match(/\s*$/)[0].length`로 앞뒤 공백(nbsp 포함)을 제외한 글자 영역만 측정. `test_a_space_separates_wherever_it_sits` 4종(`space-between-tags`, `space-inside-first`, `space-inside-second`, `nbsp-inside-first`) 모두 `ADDED_NUMBER` 없이 통과. 추가 확인한 `<span>01 </span><strong> 320 mm</strong>`, `<span>01</span><strong>&nbsp;320 mm</strong>`, `<span>01\n</span><strong>320 mm</strong>` 3종도 모두 `ADDED_NUMBER` 없이 통과. |
| CODEX #2 (`row-reverse`·`order`로 화면에 `1`+`3개` 맞닿음) | 해결 | `link_neighbours`(`render.py:394-405`)와 `Seams.before/after`(`render.py:385-391`), `_joins_number`(`render.py:419-439`)가 DOM 순서가 아닌 화면 좌우 맞닿은 조각 기준으로 판단. `test_touching_digits_join_in_any_layout_order`(row-reverse, flex `order`, `position:absolute`) 3종 모두 `ADDED_NUMBER` 검출 통과. 추가 확인한 `direction:rtl` 및 `grid-column` 순서 변경 2종도 `ADDED_NUMBER` 정상 검출(단, 소수점/쉼표가 별도 텍스트 노드로 분리된 변형은 아래 새 발견 사항 #1 참고). |

## 이전 회차 사례 유지
| 사례 | 판정 | 근거 |
|---|---|---|
| 숫자 변조 7종 (`inline-block 2px`, 음수 여백, `letter-spacing`, 간격 0 flex, `display:contents`, 숨긴 `<br>`·공백, `font-size:0` 공백) | 유지 | `test_number_joins_follow_what_is_seen` 해당 7개 파라미터 모두 `PASSED`(모두 `ADDED_NUMBER` 검출). |
| 배지 오탐 방지 4종 (`flex 4px`·`16px(64px)`, `grid` 열 간격, `8px` 여백 인라인 배지, 패딩 표 칸) | 유지 | `test_number_joins_follow_what_is_seen` 3종, `test_order_badges_with_a_small_gap_are_separate` 2종(`4px/26px`, `16px/64px`), `test_separate_elements_do_not_join_numbers_but_glued_ones_do` 모두 `PASSED`. |
| 셀 분리·`<br>` 포함 원문/주석 유지 | 유지 | `test_separate_cells_are_not_taken_by_a_longer_value`, `test_br_inside_one_cell_keeps_the_value_whole`, `test_note_with_br_is_whole_and_does_not_supply_the_common_value` 모두 `PASSED`. |
| 소수점·쉼표가 별도 텍스트 노드로 분리된 숫자 변조(`<span>1</span>.<span>3개</span>` 등) | 회귀(미검출) | `34a56df`에서는 `ADDED_NUMBER`로 잡혔으나 `660f939`에서 `ok=True`(오류 0건)로 통과함. 새 발견 사항 #1로 상세 기록. |

## 새 동작의 부작용
| # | 판정 | 근거 |
|---|---|---|
| 1 | 문제 없음 | **줄바꿈된 긴 문장**: `width:160px`에서 줄바꿈 후 공백으로 이어진 `<span>설치 기준 확인 </span><span>01</span> <strong>320 mm</strong>` 및 `<span>01</span><br><strong>320 mm</strong>` 모두 `ok=True`(오탐 없음). |
| 2 | 문제 없음 | **여러 단(column) 배치**: 2단 flex(`gap:16px`, `gap:4px`)에서 좌측 열 `01`과 우측 열 `320 mm` 모두 `ok=True`(오탐 없음). `gap:0`으로 우측 정렬 `01`과 `320 mm`가 화면에서 완전히 맞닿는 경우만 의도대로 `ADDED_NUMBER` 검출. |
| 3 | 문제 없음 (알려진 한계 내) | **표의 이웃 칸**: `border-collapse:collapse; border:1px solid #ccc` 표에서 `padding:2px`(글자 간격 ~5px) 및 `padding:4px`는 `ok=True`. `padding:0`·`1px`(26px 글자 기준 글자 간격 1~3px)에서는 `ADDED_NUMBER`가 발생하나 요청서 4절 "알려진 한계(26px 기준 약 3px 이하)"와 일치. |
| 4 | 부작용 있음 | **겹쳐 놓은 장식 숫자(큰 배경 숫자 위 글자)**: `font-size:120px` 배경 번호 `01` 위에 `font-size:24px` 원문 `320 mm`가 오른쪽 가장자리 부근에서 ~10px 겹치면 `ADDED_NUMBER` 오탐 발생. 특히 `34a56df`에서는 배경 번호가 DOM 뒤에 있으면 오탐되지 않았으나(`[]`), `660f939`에서는 DOM 순서와 무관하게 오탐됨. 새 발견 사항 #2 참고. |
| 5 | 문제 없음 | **공백 제거 글자 영역의 `CLIPPED_TEXT`·`OFFSCREEN_TEXT`·`CONTRAST` 영향**: `white-space:pre` 뒤쪽 공백만 컨테이너를 넘기는 경우(`width:110px; overflow:hidden`) `CLIPPED_TEXT` 오탐 없음. 실제 글자가 잘리는 경우(`width:30px`)는 `CLIPPED_TEXT`, 860px 밖으로 나간 경우(`left:840px`)는 `WIDTH`+`OFFSCREEN_TEXT` 정상 검출. 앞쪽 공백이 있는 텍스트(`white-space:pre` `   320 mm`)도 저대비(`#ccc` on `#fff`)는 `CONTRAST 1.61:1` 정상 검출, 정상 대비(`#111`)는 정상 통과. |
| 6 | 경미한 지연 여지 | **O(n²) 이웃 계산 성능**: 순수 `link_neighbours` 실행 시간은 n=100 → 33.95ms, n=300 → 392.02ms, n=500 → 1095.47ms, n=1000 → 3477.95ms. 실제 `render.run()`에 텍스트 조각 300개 추가 시 전체 `5.08s`(기본 ~3.3s 대비 +~1.8s). 일반 상세페이지 규모에서는 실용적이나 텍스트 조각이 매우 많은 페이지에서는 체감 지연 가능(새 발견 사항 #3). |

## 새 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
|---|---|---|---|---|---|
| 1 | Important | `skills/detail-page-design/scripts/render.py` — `link_neighbours`, `Seams`, `_joins_number` | **회귀: 소수점(`.`)·쉼표(`,`)가 별도 텍스트 노드로 나뉜 숫자 변조 미검출.** `link_neighbours`가 각 조각의 바로 맞닿은 이웃 **1개**의 문자열만 `_left`/`_right`에 저장한다. `<span>1</span>.<span>3개</span>`처럼 구분자 `.` 또는 `,`가 단독 텍스트 노드이면 `3개`의 `_left`가 `'.'`(1글자)만 되어 `_joins_number`에서 `b1='.'`, `b2=''`가 되고 `b2.isdigit()`이 항상 `False`가 된다. 결과적으로 `1`은 순서 번호, `.`은 기호, `3개`는 원문 일치로 통과해 `1.3개`·`1.320 mm`·`1,320 mm`가 오류 0건(`ok=True`)으로 통과한다. 직전 커밋 `34a56df`에서는 모두 `ADDED_NUMBER`로 검출되던 동작의 회귀다. (같은 단일 이웃 덮어쓰기 구조 때문에 `3개`와 `1` 사이에 `position:absolute` 장식 기호 `·`가 `1`보다 오른쪽으로 살짝 더 겹쳐도 `max(lefts, key=last[2])`가 `·`만 선택해 `13개`가 통과하는 현상도 확인됨.) | `ventilation-box-v3`의 `<p>320 mm</p>`를 `<p><span>1</span><span>.</span><span>320 mm</span></p>` 또는 `<p><span>1</span><span>,</span><span>320 mm</span></p>`로, `<p>3개</p>`를 `<p><span>1</span>.<span>3개</span></p>` 또는 `<div style="display:flex;flex-direction:row-reverse;justify-content:flex-end;gap:0"><span>3개</span><span>.</span><span>1</span></div>`로 바꿔 `render.run()` 실행 → `34a56df`는 앞 3건 모두 `ADDED_NUMBER` 오류, `660f939`는 4건 모두 `ok=True`, `errors=[]`. | `link_neighbours`에서 맞닿은 이웃을 단일 문자열 1개로 축약하지 말고, ① 각 조각에 맞닿은 왼쪽·오른쪽 이웃 목록(또는 가장 가까운 이웃 참조)을 유지해 1글자 구분자(`.·,`)일 때 그 바깥쪽으로 맞닿은 이웃까지 1홉 더 이어 최소 2글자 문맥(예: `1.`)을 확보하고, ② 겹치는 장식 기호가 숫자 이웃을 가리지 않도록 맞닿은 이웃 중 하나라도 숫자 이어짐 조건을 만족하면 `True`를 반환하도록 보완한다. |
| 2 | Important | `skills/detail-page-design/scripts/render.py` — `touching`, `link_neighbours` | **큰 배경 장식 숫자(`120px`)와 일반 본문 수치(`24px`)가 가장자리에서 겹칠 때 `ADDED_NUMBER` 오탐(DOM 순서 무관 확대).** 상세페이지 카드에서 흔한 큰 배경 번호(`01`, `120px`) 위에 본문 수치(`320 mm`, `24px`)를 얹을 때 본문 왼쪽이 배경 번호 오른쪽 가장자리와 `[-min_size, +limit]` 구간에서 겹치면 `touching()`이 `height = min(a_h, b_h)`와 `size = min(120, 24)`만 사용해 "같은 줄에 이어진 하나의 숫자"로 판정한다. `34a56df`에서는 배경 번호가 DOM상 뒤에 있으면 오탐이 없었으나(`[]`), `660f939`에서는 `link_neighbours`가 DOM 순서와 무관하게 전체 쌍을 비교하면서 DOM 앞·뒤 모두 `ADDED_NUMBER` 오류가 발생해 2라운드 피드백에 잘못된 수정 지시가 들어갈 수 있다. | `ventilation-box-v3`의 `<p>320 mm</p>`를 `<div style="position:relative;height:140px"><p style="position:relative;margin:0;padding-top:40px;padding-left:120px;font-size:24px">320 mm</p><span style="position:absolute;left:0;top:0;font-size:120px;line-height:1;color:#767676">01</span></div>`로 바꿔 `render.run()` 실행 → `34a56df`는 `errors=[]`, `660f939`는 `ADDED_NUMBER: "320 mm"`. | `touching()`에서 두 조각의 글자 크기 비율이 현격히 다른 경우(예: `max(s1, s2) > 2.2 * min(s1, s2)` 또는 세로 줄 높이가 크게 다른 배경 장식 레이어)는 하나의 이어진 숫자로 보지 않도록 조건을 추가한다(단, 정상 범위의 크기 차이 예: `1` 24px + `3개` 26px나 소수점/단위 첨자 수준은 계속 잡히게 비율 상한 설정). |
| 3 | Minor | `skills/detail-page-design/scripts/render.py` — `link_neighbours` | 모든 텍스트 조각 쌍을 O(n²)로 순회해 조각이 매우 많은 페이지에서 렌더링 검사 시간이 길어질 수 있음(n=500 → 1.10s, n=1000 → 3.48s). 일반 상세페이지(100~300조각, 34~392ms)에서는 당장 문제되지 않으나 사양표·인라인 조각이 많은 긴 페이지에서 지연 요인이 된다. | `render.link_neighbours`에 가상 텍스트 조각 500·1000개 입력 후 시간 측정, 또는 `render.run()`에 `<span>·</span>` 300개 추가 후 시간 비교(+~1.8s). | 파일럿 차단 사유는 아니나, `y` 구간(`top`/`bottom`)이 겹치지 않는 쌍을 `top` 정렬 스윕으로 먼저 건너뛰면 동작 변화 없이 선형에 가깝게 단축할 수 있다. |

## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
|---|---|---|---|
| — | — | 이번 회차 추가 제안 없음 | 고정 패키지 v3(`hand-cream-v3`, `ventilation-box-v3`), 지시문(`portable-v1.1`), 평가 기준 변경 없이 `scripts/render.py` 보완만으로 충분함. |
