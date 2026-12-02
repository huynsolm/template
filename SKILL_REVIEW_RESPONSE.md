# 검수 반영 내역 — SKILL_REVIEW_GEMINI.md, SKILL_REVIEW_CODEX.md

- 대상 보고서: `SKILL_REVIEW_GEMINI.md`(검수 커밋 `f4f8505`, 판정 "조건부", Critical 3 / Important 9 / Minor 7)
- 반영 방식: 각 지적을 코드와 대조하고 재현한 뒤 수정했다. 지적마다 회귀 테스트를 `skills/detail-page-design/tests/test_review_fixes.py`에 두었다. **새 테스트 16개는 수정 전 코드에서 모두 실패**하고(scripts/·comparison/을 되돌린 상태에서 16 failed), 수정 후 전체 `28 passed`(기존 12 + 새 16, Linux·Chromium 158)다. `detail-page-auto/`(앱)는 여전히 바뀌지 않았다.
- "실험 조건 변경 제안" 5건은 사용자 결정 사항이라 반영하지 않았다(아래 3절).

## 1. 발견 사항별 반영
| # | 심각도 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| 1 | Critical | 맞음 | `render.local_path`: `file://` URL을 `urlparse`+`url2pathname`으로 변환(퍼센트 인코딩·Windows 드라이브), 상대 경로는 `unquote` | `test_images_in_a_korean_folder_with_spaces_are_found` |
| 2 | Critical | 맞음 | `common.code_blocks`: 줄 단위로 펜스를 짝지어 읽음(CRLF, 다른 언어 블록, ``` ``` ```·`~~~`) | `test_extraction_handles_crlf_other_languages_and_example_snippets` |
| 3 | Critical | 맞음 | `store_attempt`: 디코딩·추출·결과 검증을 모두 마친 뒤 임시 폴더에 쓰고 이름 변경. 거절된 제출은 흔적 없음. UTF-8 아닌 파일은 안내 후 거절 | `test_a_rejected_submission_can_be_sent_again` |
| 4 | Important | 맞음 | 정적 검사 전에 HTML·CSS 주석과 `xmlns="http(s)://www.w3.org/..."`를 제외. 실제 요청 차단은 그대로 | `test_svg_namespace_and_comments_are_not_external_urls` |
| 5 | Important | 맞음 | 순서 번호를 01~20·`STEP/POINT/CASE/PART/#`로 한정(`No.` 제거). 표현 검토 후보 검사를 순서 번호·기호 건너뛰기보다 먼저 실행(`%` 단독 포함) | `test_standalone_numbers_and_rank_words_are_caught` |
| 6 | Important | 맞음 | 색을 1×1 canvas로 sRGB 변환(oklch·lab·color() 등). 요소·조상 opacity를 글자색 알파에 곱함 | `test_opacity_and_oklch_low_contrast_are_errors` |
| 7 | Important | ①② 맞음, ③ 일부 | ① 승인 문구가 페이지에 없으면 `MISSING_TEXT` **오류**(범주·대상 그룹 이름은 경고, alt는 선택). ② 사양표·구매 안내·후기는 자기 `data-section` 안에 원문 개수만큼 있어야 함. ③ 짧은 원문 값(`50 mL`)을 장식으로 반복하는 것은 여전히 허용(아래 4절 한계) | `test_rewritten_headline_and_dropped_spec_row_are_errors` |
| 8 | Important | 맞음 | 무결성 문제가 하나라도 있으면 raw·수정본 모두 렌더링하지 않고 이전 검사 결과도 지움. 평가 시트는 무결성 문제가 있는 실행을 제외하고 알림. 패키지 MANIFEST·파일 해시도 다시 확인 | `test_tampered_raw_is_not_rendered_or_put_on_the_sheet` |
| 9 | Important | 맞음 | 원격(`http`, `https`, `//`)·`data:`·`blob:` 값과 HTML 주석 안은 고치지 않음 | `test_allowed_fixes_leave_remote_urls_and_comments_alone` |
| 10 | Important | 맞음 | ① 2라운드 `--extra-messages` 0 강제. ② 완전한 HTML이면 어떤 실패 결과도 지정 불가. ③ `iter_runs`/`slot_runs`/`pilot status`/보고서/2라운드 제출에 `pilot_id` 필터 | `test_a_rejected_submission_can_be_sent_again`, `test_other_pilots_in_the_same_runs_folder_are_ignored` |
| 11 | Important | 맞음 | ① 보고서에 재시도 포함 모든 서비스 측 실패 횟수 열 추가. ② 판정 대기·잘못된 판정값·무결성 문제를 라운드 상단 경고로 표시, 서비스별 무결성 문제 수 열. ③ `pilot status`가 2라운드 3회 실패를 "중단"으로 표시 | `test_report_counts_retried_failures_and_pending_claims` |
| 12 | Important | ①②③ 맞음, ④ 미반영 | ① 사진과 감싼 요소 전체의 filter·mix-blend-mode 검사(`drop-shadow`만 있는 filter는 허용). ② `@media`·`@supports`·`@layer` 안 규칙과 `attr()`까지 검사, `PSEUDO_CONTENT`를 오류로 올림. ③ SVG 소문자 태그 처리. ④ `background-size`·`transform`에 의한 늘어남, 사진 위 반투명 덮개는 미반영(4절) | `test_wrapper_filters_and_nested_css_content`, `test_svg_namespace_and_comments_are_not_external_urls` |
| 13 | Minor | 맞음 | `alt`는 선택 문구(보여도 되고 안 보여도 됨). 연출 사진이 있으면 "연출 이미지입니다"는 덧붙인 글자로 세지 않음 | `test_alt_text_is_optional_and_staged_label_is_not_designer_text` |
| 14 | Minor | 맞음 | `CLAIM_WORDS`(사람이 읽는 단어 목록) 하나에서 검사 정규식과 PROMPT.md 목록을 만듦. 파일럿 시작 전이므로 규칙대로 **v1 패키지를 고치지 않고 v2를 새로 만들고 v1은 폐기**(PROMPT.md 차이는 그 한 줄뿐). `pilot-config.json`은 v2를 가리킴 | `test_package_prompt_lists_plain_claim_words` |
| 15 | Minor | 맞음 | 완전한 문서 블록이 하나뿐이면 그것만 사용, 설명용 조각은 버림(`extraction.used`에 기록) | `test_extraction_handles_crlf_other_languages_and_example_snippets` |
| 16 | Minor | ①③ 맞음, ② 보류 | ① 잘림·HTML 없음·거부는 정해진 한 줄만(계획 §4 문구대로). ③ 2라운드 제출 후 피드백 재생성 거부. ② 30건 배분 방식은 실험 조건이라 보류(3절) | `test_feedback_for_truncated_answers_is_the_fixed_line`, `test_a_rejected_submission_can_be_sent_again` |
| 17 | Minor | 맞음 | 평가 시트 이미지를 `copyfile`로 복사(파일 시각 미보존). 같은 상품 안 순위가 겹치면 저장을 막음(브라우저 동작은 자동 테스트 없음) | — |
| 18 | Minor | 맞음 | `stage_fonts` `re.I`, 별 개수가 후기 rating과 맞아야 함, `response.md`/`page.raw.html`이 없으면 무결성 문제로 보고(중단 없음), 판정값 `claim`/`not_claim`만 인정, 같은 평가자의 중복 평가 파일은 마지막 것만, 설정 딕셔너리 변경 제거 | `test_stars_verdicts_and_duplicate_ratings`, `test_tampered_raw_is_not_rendered_or_put_on_the_sheet` |
| 19 | Minor | 맞음 | 채점 문서 3개의 `BANNED_WORD` 문구를 현재 규칙(ADDED_NUMBER·ADDED_TEXT·MISSING_TEXT, 표현 검토 후보)으로 갱신 | — |

계획 대비 표의 지적 중 바로 강제할 수 있는 것도 반영했다: `--memory on`이면 `--memory-note` 필수, `--attachments` 빈 값 거부.

## 2. 문서
- `COMPARISON_PLAN.md` v0.3: 위 규칙 변경(추출, 허용 수정 범위, 무결성 처리, 필수 정보 구간 기준, 승인 문구 누락 오류, 피드백 한 줄 규칙, 보고서 열, 평가 시트) 반영, 파일럿 패키지 v2.
- `comparison/README.md`, `REVIEW_REQUEST_SKILL.md`: 패키지 이름·테스트 수 갱신.

## 3. GEMINI "실험 조건 변경 제안" (최종 결정은 맨 아래 "실험 조건 결정 현황")
| # | 제안 | 상태 |
|---|---|---|
| 1 | 표현 검토 단어 추가(촉촉, 수분, 탄력, 기능성, KC, 식약처, 사은품, 증정 등) | 채택(2026-12-02) → 패키지 v3 |
| 2 | 단일 평가자 절차: 표현 판정(claim-verdicts)을 블라인드 평가 뒤로, 생성과 평가 사이 간격 | 채택(2026-12-02) → README 절차 변경 |
| 3 | 지시문에 인라인 SVG·`alt` 표시 방식·`drop-shadow` 허용 명시 | 채택(2026-12-02) → `portable-v1.1`, 패키지 v3 |
| 4 | 피드백 30건 상한 배분(코드별), 오류 0건일 때 끝 문장 완화 | 보류(파일럿 후 결정) |
| 5 | 보고서에 상품별 분리 표 | 보류(본 실험 확대 시) |

## 4. 남은 한계 (알고 있음)
- 원문의 짧은 값(`50 mL`, `3개`)을 장식으로 반복하는 것은 오류가 아니다. 그 주변에 지어낸 말은 덧붙인 글자·표현 검토 후보로 잡힌다.
- 사진 위 반투명 색 덮개, `background-size`·`transform`으로 늘린 사진은 자동 검사하지 않는다(디자인 평가에서 눈으로 확인).
- 대비는 글자 한 점의 배경으로 계산한다. 사진·그라데이션 위 글자는 "눈으로 확인" 목록으로 넘긴다.
- 모델명·대화 연결·메모리 설정·첨부는 운영자 자기 신고다.
- 평가 시트의 순위 중복 차단은 브라우저 스크립트이며 자동 테스트하지 않았다.

---

# CODEX 검수 반영 (검수 커밋 `f510046`, 판정 "파일럿 진행 전 재작업 필요")

> CODEX 보고서 원문은 검수자 로컬(`SKILL_REVIEW_CODEX.md`)에만 있어 이 저장소에서는 열람하지 못했다. 사용자가 전달한 요약 3건을 이 환경에서 재현하고 반영했다. 보고서의 나머지 지적은 원문을 받은 뒤 같은 방식으로 반영한다.

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| C-1 | 관리형 Chromium이 `file://` 탐색을 막아 테스트 17개 실패, 첫 렌더링에서 흐름 중단 | 맞음(환경 의존). 이 환경은 `file://`를 허용해 드러나지 않았음 | `render.py`가 페이지 폴더만 `127.0.0.1` 임시 HTTP 서버(임의 포트, 페이지 폴더 밖 접근 불가)로 열고, 그 주소와 `data:` 외 모든 요청을 차단. `--no-proxy-server`. `file://` 자원은 쓰지 않음(브라우저가 막거나 차단 목록으로 오류). 렌더링 조건에 `served_from` 기록 | `test_pages_are_served_on_loopback_and_file_urls_are_blocked` |
| C-2 | 승인 사양 `3개`를 `13개`로 바꿔도 오류 없음 | 맞음. `3개`가 `13개` 안의 문자열로 원문 인정되고 남은 `1`이 순서 번호로 통과 | 원문 일치가 더 긴 숫자의 일부이면(앞뒤 숫자, `12.4`의 `2.4`) 원문으로 인정하지 않음. 필수 정보 개수·문구 누락 검사도 같은 규칙. 순서 번호·Q/A는 그 글자만 있는 요소일 때만 인정 | `test_numbers_changed_around_a_source_value_are_errors` (`3개→13개`, `2.4 kg→12.4 kg`, 대조군 `320 mm→3200 mm`) |
| C-3 | 자동 검사 없이 손으로 만든 `feedback.md`로 2라운드 제출 수락 | 맞음 | `feedback.py`가 만든 피드백의 버전·해시·검사 보고서 해시를 실행 카드에 기록. 2라운드는 기록이 있고 `feedback.md`가 그 해시와 같을 때만 수락(손으로 쓰거나 고친 피드백 거부) | `test_round2_rejects_hand_written_or_edited_feedback` |

- 새 테스트 5개 중 4개(대조군 제외)는 수정 전 코드(`f510046`)에서 실패하고 수정 후 통과한다. 전체 `33 passed`(Linux·Chromium 158).
- `file://`를 막는 관리형 브라우저 환경 자체는 이 환경에서 재현할 수 없어, 렌더링이 `file://`에 의존하지 않는다는 점(로드 주소·차단)으로 검증했다. CODEX 환경에서 다시 확인이 필요하다.

---

# 재검수 반영 — SKILL_REVIEW_GEMINI_FIX.md(`552b4d6`), SKILL_REVIEW_CODEX.md 원문(`aff14a0`)

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| GEMINI R-1 | SP2 "공통 사양"을 한 번만 보이면 `MISSING_REQUIRED` 오탐(환기함 v2에서 재현) | 맞음(직전 #7 수정의 회귀) | 행이 둘 이상이고 모든 행 값이 같은 열은 그 값을 한 번만 요구. 달라지는 칸은 행마다 그대로 요구 | `test_common_spec_value_shown_once_is_accepted`(달라지는 칸을 빼면 여전히 오류인 것도 확인) |
| GEMINI R-2 | 줄 맨 앞 인라인 ```` ```html``` ````를 여는 펜스로 오인 | 맞음 | CommonMark대로 백틱 펜스의 정보 문자열에 백틱 금지 | `test_inline_triple_backticks_are_not_a_fence` |
| GEMINI R-3 | 요청서·`submit.py` 예시 표기 드리프트 | 맞음 | 요청서의 계획 버전·`content` 규칙·줄 번호를 함수 이름 참조로 교체, `submit.py` 예시를 v2로 | — |
| GEMINI R-4 | ① 배경 요소 opacity ② 후기 구간 밖 별 ③ 렌더링 조건 비교 항목 | 맞음 | ① 배경 레이어에도 조상 opacity 곱함 ② data-section이 있으면 후기 구간 밖 별은 오류 ③ 폭·배율·축소 폭·네트워크·제공 방식·페이지 스크립트·글꼴 라이브러리 해시까지 비교 | `test_background_opacity_and_stars_outside_reviews` |
| CODEX #1 | `file://` 차단(직전 커밋에서 해소) + 렌더링 실패가 흐름 전체를 멈춤 | 맞음 | 렌더링 실패를 시도·사본별 `render_errors`로 기록하고 다른 사본·시도는 계속 | `test_render_failures_are_recorded_and_changed_results_are_not_rated` |
| CODEX #2 | `3개`→`13개`(직전 해소) + 구간 표시를 모두 빼면 위치 검사가 경고뿐 | 맞음 | `data-section` 표시가 없으면 `NO_SECTION_MARKS` 오류 | `test_negation_sentence_offscreen_and_section_marks` |
| CODEX #3 | 수기 피드백(직전 해소) | — | 재시도마다 해시 재검증도 이미 수행(2라운드 제출 시마다 확인) | `test_round2_rejects_hand_written_or_edited_feedback` |
| CODEX #4 | 본문 예문의 `src="…"`까지 경로 보정, `srcset` 미처리 | 맞음 | 경로 보정을 태그 속성(`src`, `srcset`, SVG `<image href>`, 글꼴 `<link href>`)과 `<style>`·`style` 속성의 `url()`로 한정. 페이지 글자는 바이트 그대로 | `test_path_fixes_touch_attributes_not_page_text` |
| CODEX #5 | 검사 후 바뀐 입력·JPG가 재검사·평가에 반영될 수 있음 | 맞음 | 검사 결과 파일(JPG·축소본·보고서) 해시를 기록. `check`는 기록된 검사를 재사용하기 전에 전체 대조하고 다르면 다시 검사. 평가 시트는 올리기 직전에 대조해 다르면 제외 | 같은 테스트 |
| CODEX #6 | `<script>`를 오류로 적고도 페이지 스크립트가 실행됨 | 맞음 | 렌더링 브라우저 컨텍스트에서 JavaScript를 끔(인라인 `<script>`, `onload` 등 실행 안 됨). 검사용 수집 코드만 실행. 렌더링 조건에 `page_javascript: disabled` | `test_page_scripts_do_not_run` |
| CODEX 항목 2 | 부정 표시가 같은 요소의 다른 문장 부정어에 붙음 | 맞음 | 후보 단어가 있는 문장 안에서만 부정어를 봄 | `test_negation_sentence_offscreen_and_section_marks` |
| CODEX 항목 3 | 세로로 페이지 밖에 놓인 글자 미검출 | 맞음 | 위·아래로 페이지 밖에 나간 글자도 `OFFSCREEN_TEXT` | 같은 테스트 |
| CODEX #7 | 완성 문서 두 개를 이어 붙여 `ok` | 계획 규칙대로 동작 | 실험 조건 변경 제안으로 분리, 파일럿 후 결정(보류) | — |

- 이번 회차 새 테스트 7개는 직전 코드(`4f29f2e`)에서 모두 실패하고 수정 후 통과한다. 전체 `40 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v0.4, `comparison/README.md` 절차(표현 판정을 블라인드 평가 뒤로) 반영.

## 실험 조건 결정 현황 (2026-12-02)
| 제안 | Antigravity(GEMINI) 의견 | CODEX 의견 | 반영 |
|---|---|---|---|
| G#1 표현 검토 단어 추가 | 채택, v3 | 보류(파일럿 결과 보고 결정), v2 유지 | **채택**(사용자 결정 2026-12-02) — 누적, 재구매, 사은품, 증정, 이벤트, KC, FDA, 식약처, 촉촉, 수분, 탄력, 기능성 |
| G#2 표현 판정을 블라인드 평가 뒤로 | 채택 | 채택 | **반영**(README·계획 §8-2) |
| G#3 SVG·alt·그림자 지시 명시 | 채택(portable-v1.1), v3 | 보류, v2 유지 | **채택**(사용자 결정 2026-12-02) — portable-v1.1 |
| G#4 피드백 30건 배분 | 보류 | `feedback-v1` 유지 | 보류 |
| G#5 상품별 보고서 표 | 보류 | 본 실험 확대 시 | 보류 |
| C#1 완성 문서가 여러 개인 답변의 처리 | — | 다음 버전에서 검토 | 보류(파일럿 후) |

## v3 적용 (2026-12-02, 사용자 결정 "v3으로 진행")
- `render.py` `CLAIM_WORDS`에 12개 단어 추가, 분류 이름 "할인·가격" → "할인·판촉".
- `portable/instructions.md` → `portable-v1.1`: 인라인 SVG(글자·외부 참조 없이) 허용, `alt`는 `<img alt>`(화면 캡션 선택), 그림자는 `drop-shadow`·`box-shadow`만. 같은 내용을 `SKILL.md`, `references/design-principles.md`, `references/input-format.md`에도 반영.
- 패키지 `ventilation-box-v3`, `hand-cream-v3` 생성, 사용 전인 v2 폐기, `pilot-config.json` 갱신. v2 대비 PROMPT.md 차이는 위 지시·단어·참고 기준 문장뿐.
- 회귀 테스트 `test_v3_claim_words_and_instruction_rules`. 전체 `41 passed`.

---

# v3 재검수 반영 — SKILL_REVIEW_GEMINI_V3.md(`5f20bc8`), SKILL_REVIEW_CODEX_V3.md(`d643afd`)

두 보고서 모두 판정 "조건부", Critical 0건. 지적은 모두 검사기·도구 코드로 해소했고 **고정 패키지 v3(`PROMPT.md`, 지시문, 참고 기준)는 바뀌지 않았다**(MANIFEST 해시 일치 확인).

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| GEMINI V3-1 | `<span>01</span><strong>50 mL</strong>`이 `0150mL`로 붙어 `ADDED_NUMBER` 오탐 | 맞음 | 텍스트 노드의 화면 위치를 수집해, 서로 다른 요소의 글자는 **같은 줄에 붙어 있을 때만**(간격 ≤ 글자 크기의 0.35배) 이어진 것으로 본다. 함께 찾은 결함: 이웃 글자가 없을 때 `'' in '.,'`가 참이 되어 숫자 경계를 잘못 판정하던 조건을 고침 | `test_separate_elements_do_not_join_numbers_but_glued_ones_do`(붙어 있는 `1`+`3개`는 여전히 오류) |
| GEMINI V3-2, CODEX #5 | `QUICK CHECK`→`KC`, `OF DAILY`→`FDA`, `BACKCASE`→`KC`; 부정 표시가 다른 문장의 부정어에 붙음 | 맞음 | 표현 후보를 화면 글자(공백 포함)에서 찾고 영문 단어는 단어 경계에서만. 부정 표시는 각 일치 위치가 속한 문장 기준. 후보 단어는 화면 표기 그대로 기록(`No. 1`) | `test_latin_claim_words_need_word_boundaries_and_negation_is_per_match` |
| GEMINI V3-3 | SP2 공통 값 `가상 사양`이 주석 `가상 사양이며…` 안의 글자로 채워져 누락 통과 | 맞음 | 구간 안에서 긴 필수 문구가 먼저 자기 글자를 차지한 뒤 짧은 칸을 센다 | `test_common_value_inside_the_note_does_not_count` |
| CODEX V3 #2 | 행끼리 값을 맞바꿔도 칸 개수가 같아 통과 | 맞음(자동 판정 한계) | 행마다 다른 칸이 원래 행 순서(또는 열 순서)로 나오는지 확인. 어느 쪽도 아니면 `SPEC_ROW_LINK` 경고 + 사람 확인 항목(창의적 배치와 구분할 수 없어 오류가 아닌 사람 판정) | `test_swapped_spec_values_are_flagged_for_a_person` |
| GEMINI V3-4 | SVG `<image href>`가 사진 검사에서 빠짐 | 맞음 | SVG `<image>`를 사진으로 수집(`data:` 오류, 입력 외 사진 오류) | `test_svg_images_and_svg_text` |
| CODEX V3 #4 | SVG 안 글자가 라벨로만 기록되고 오류가 아님 | 맞음(지시문 v1.1과 불일치) | SVG 안 `<text>`, `<title>`, `<desc>` 글자는 `SVG_TEXT` 오류 | 같은 테스트 |
| GEMINI V3-5, CODEX V3 #1 | `feedback.py`가 검사 후 바뀐 `check-report.json`을 그대로 사용, 수정본 렌더링 실패 시 중단, 보고서에 렌더링 실패 미표시 | 맞음 | 피드백 전에 `verify_attempt`로 검사 때 기록한 해시와 대조(다르면 재검사 요구). 수정본을 렌더링하지 못한 시도는 정해진 한 줄. 보고서 표에 "렌더링 실패"와 라운드 경고 | `test_feedback_requires_the_recorded_check_and_handles_render_failure` |
| GEMINI V3-6, CODEX V3 #3 | `srcset` 공백 변경·쉼표 포함 원격 URL 손상, data URL, 따옴표 없는 속성, `<style>` 안 CSS 주석 | 맞음 | `srcset`은 URL 글자만 바꾸고 원격·data 후보가 있으면 통째로 그대로. 따옴표 없는 속성 지원. CSS 주석 보존 | `test_path_fixes_keep_srcset_text_and_handle_unquoted_attributes` |
| GEMINI V3-7, CODEX V3 #6 | README "6단계" 오기, 계획서 "할인·가격", SVG `<title>` 규칙 불일치 | 맞음 | README 5단계로, 계획서 "할인·판촉", `<title>`은 `SVG_TEXT` 오류로 검사와 지시문 일치 | — |
| GEMINI V3-8 | `-3개` 음수 기호 미구분 | 한계로 둠 | 공백을 지운 비교라 `- 3개`(목록 기호)와 구분할 수 없음. 계획서에 한계로 명시 | — |

- 새 테스트 7개는 직전 코드(`ad30461`)에서 모두 실패하고 수정 후 통과한다. 전체 `48 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v0.6에 규칙 반영(요소 경계, 긴 문구 우선, 행 연결 경고, SVG 규칙, 피드백 조건).

---

# v3 반영 확인 검수 반영 — SKILL_REVIEW_GEMINI_V3_FIX.md(`a8bb501`), SKILL_REVIEW_CODEX_V3_FIX.md(`0b2113b`)

두 보고서 모두 "조건부", Critical 0건, v3 지적 8건 해소 확인. 새 지적은 `scripts/render.py`만 고쳐 해소했고 고정 패키지 v3는 바뀌지 않았다(MANIFEST 해시 일치).

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| CODEX #1 | 별도 셀 `상품`·`구성`이 긴 값 `상품 구성`에 먹혀 정상 사양표가 `MISSING_REQUIRED`(피드백에 들어갈 수 있음) | 맞음(v3 반영의 부작용) | `consume_counts`가 한 요소 안(또는 맞닿은 인라인 조각)의 일치를 모든 키에 대해 먼저 세고, 떨어진 요소에 걸친 일치는 그다음에만 센다. 한 셀 안을 `<em>`으로 나눈 원문은 계속 하나로 읽힘 | `test_separate_cells_are_not_taken_by_a_longer_value` |
| GEMINI VF-1 ①②, CODEX #2 | 같은 요소의 승인 문구 속 단어가 후보로 새고, 미승인 구간이 둘이면 후보 중복 | 맞음 | 후보 검사를 요소마다 한 번 하고, 일치한 글자 중 하나라도 승인 문구에 속하면(정규화 위치로 대조) 후보에서 뺌 | `test_claim_candidates_come_only_from_added_characters` |
| GEMINI VF-1 ③ | 점 없는 `No 1`이 후보에서 빠짐 | 맞음 | 사전 필터를 없애고 화면 글자에서 `No\.?\s*1`로 찾음 | 같은 테스트 |
| GEMINI VF-2, CODEX #3 | 큰 숫자(64px) 옆 16px 간격 배지, 26px 옆 4px 간격 배지가 숫자와 이어진 것으로 오탐 | 맞음 | "붙어 있음"을 같은 줄에서 맞닿은 경우(간격 ≤ max(1.5px, 작은 글자 크기의 0.06배))로 좁힘. 맞닿은 `<span>1</span><span>3개</span>`는 계속 잡힘 | `test_order_badges_with_a_small_gap_are_separate`(4px·26px, 16px·64px), 기존 `test_separate_elements_do_not_join_numbers_but_glued_ones_do` |

- 새 테스트 4건은 직전 코드(`2542b0d`)에서 모두 실패하고 수정 후 통과한다. 전체 `52 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v0.7에 규칙 반영.

---

# 확인 검수 2 반영 — SKILL_REVIEW_GEMINI_V3_FIX2.md(`5db203b`), SKILL_REVIEW_CODEX_V3_FIX2.md(`daddcb1`)

GEMINI "조건부", CODEX "재작업 필요", Critical 0건. 직전 지적 3건 해소는 두 검수자 모두 확인. 새 지적은 화면 간격(픽셀)으로 "붙어 있음"을 판단한 방식에서 나왔다. 기준을 넓히면 배지 오탐, 좁히면 숫자 분할 우회가 생기므로 **판단 기준을 문서 구조로 바꿨다**. 바뀐 코드는 `scripts/render.py`뿐이고 고정 패키지 v3는 그대로다(MANIFEST 해시 일치).

- 같은 칸: 두 글자가 같은 블록 컨테이너(문단·표 칸·목록 항목 등, 인라인 조각·`inline-block`·`<br>` 포함) 안에 있으면 같은 칸. 원문이 여러 조각에 걸쳐도 한 칸 안이면 하나로 읽는다.
- 숫자 이어짐: 같은 칸 안에서 두 조각 사이에 공백도 `<br>`도 없으면 이어진 숫자. 글자 간격·여백·음수 여백으로 바뀌지 않는다.
- flex·grid 항목과 표 칸은 각각 별도 칸이므로 그 안의 순서 배지는 옆 값과 이어지지 않는다.

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| CODEX #1 | `inline-block` 사이 2px로 `1`+`3개` 변조가 통과(`2542b0d`에서는 잡혔던 회귀) | 맞음 | 위 "숫자 이어짐" 규칙 | `test_number_joins_follow_the_text_flow_not_pixels`(inline-block 2px·음수 여백·글자 간격은 오류, flex 4px·grid 배지는 통과) |
| GEMINI VF2-2 | 음수 여백(`margin-right:-4px`)으로 붙인 변조 미검출 | 맞음 | 같음 | 같은 테스트 |
| CODEX #2 | 한 칸 안 `상품<br>구성`이 `MISSING_REQUIRED` | 맞음 | 위 "같은 칸" 규칙: 한 칸 안의 일치는 1단계에서 셈 | `test_br_inside_one_cell_keeps_the_value_whole` |
| GEMINI VF2-1 | `<br>`로 나눈 사양표 주석이 `MISSING_REQUIRED`, 공통 값 누락이 가려짐 | 맞음 | 같음(주석이 1단계에서 자기 글자를 먼저 차지) | `test_note_with_br_is_whole_and_does_not_supply_the_common_value` |

- 보고된 4건은 직전 코드(`18499ed`)에서 실패하고 수정 후 통과한다(대조군 3건은 양쪽 모두 통과). 전체 `59 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v0.8에 규칙 반영.
- 남는 한계: 같은 칸 안에서 공백을 둔 `1 3개`는 순서 번호 `1`과 값 `3개`로 읽는다(공백으로 떨어진 숫자는 하나의 수량으로 보지 않음).

---

# 확인 검수 3 반영 — SKILL_REVIEW_CODEX_V3_FIX3.md(`6c78375`), GEMINI 대화 보고(파일 없음)

CODEX "재작업 필요", GEMINI(대화로 보고, 기록 파일 없음) "파일럿 진행 가능". 두 검수자가 본 현상은 같다: 구조만으로 숫자 이어짐을 판단하자 (1) 간격 0인 flex 항목·숨긴 `<br>`/공백·`font-size:0` 공백으로 나눈 `1`+`3개`가 통과하고 (2) HTML 공백 없이 8px 여백만 둔 인라인 배지가 오탐됐다. GEMINI는 (1)의 flex·`font-size:0`을 "알려진 트레이드오프", (2)를 "의도적 트레이드오프", 숨긴 공백을 Minor로 분류했다.

숫자가 "이어져 보이는가"는 화면 문제이므로 판단을 나눴다. 바뀐 코드는 `scripts/render.py`(`touching`, `seam`, 수집 코드)뿐이고 고정 패키지 v3는 그대로다(MANIFEST 해시 일치).
- 같은 칸(원문을 조각에 걸쳐 하나로 읽기, 긴 문구 우선 계산의 단계 구분): 문서 구조 그대로(7eb8048, 두 검수자 모두 문제 없음 확인).
- 숫자 이어짐: 렌더링된 위치. 같은 줄, 간격 ≤ max(1.5px, 작은 글자 크기 × 0.12) + letter-spacing, 겹침(음수 간격) 포함. 이전 픽셀 방식(18499ed)의 실패 원인 — 큰 글자 기준, 겹침 제외, letter-spacing 미반영 — 을 모두 고침.

| 사례 | 18499ed(픽셀) | 7eb8048(구조) | 지금 | 
|---|---|---|---|
| inline-block 2px `1`+`3개` | 놓침 | 잡음 | 잡음 |
| 음수 여백 | 놓침 | 잡음 | 잡음 |
| letter-spacing 4px | 잡음 | 잡음 | 잡음 |
| flex 간격 0, `display:contents` 래퍼 (CODEX) | 잡음 | 놓침 | 잡음 |
| 숨긴 `<br>`, 숨긴 공백 span (CODEX, GEMINI Minor) | 잡음 | 놓침 | 잡음 |
| `font-size:0` 공백 (GEMINI) | 잡음 | 놓침 | 잡음 |
| 인라인 배지 8px 여백, HTML 공백 없음 (CODEX, GEMINI 트레이드오프) | 통과 | 오탐 | 통과 |
| flex 4px·16px(64px 숫자) 배지, grid 열 간격 배지 | 오탐 | 통과 | 통과 |

- 회귀 테스트 `test_number_joins_follow_what_is_seen`(11가지 배치)과 기존 배지 테스트. 새 사례 6건은 `7eb8048`에서 실패하고 수정 후 통과. 전체 `65 passed`(Linux·Chromium 158).
- 남는 한계: 간격이 약 3px(26px 글자 기준) 이하인 배지는 이어진 숫자로 본다. 그만큼 붙인 배지는 화면에서도 숫자와 붙어 읽힌다.
- `COMPARISON_PLAN.md` v0.9.

---

# 확인 검수 4 반영 — SKILL_REVIEW_CODEX_V3_FIX4.md(`810f133`), SKILL_REVIEW_GEMINI_V3_FIX3.md(`5fe08a4`)

GEMINI "파일럿 진행 가능"(지적 0건, 추가 배치 10종 확인). CODEX "조건부"(Important 2건). 바뀐 코드는 `scripts/render.py`뿐, 고정 패키지 v3 그대로(MANIFEST 해시 일치).

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| CODEX #1 | 화면 간격이 같은 7.2px인데 공백이 태그 안(`<span>01 </span>`, `<strong> 320 mm</strong>`, `&nbsp;`)이면 `ADDED_NUMBER`(2라운드 피드백에 들어갈 수 있음) | 맞음 | 글자 영역을 잴 때 텍스트 노드 앞뒤 공백(nbsp 포함)을 빼고 실제 글자 범위만 잼 | `test_a_space_separates_wherever_it_sits`(4가지 위치 모두 통과) |
| CODEX #2 | `row-reverse`로 화면에 `13개`가 보이면 통과(기존 누락) | 맞음 | 숫자 이어짐을 문서 순서의 앞뒤가 아니라 **화면에서 왼쪽·오른쪽에 맞닿은 글자**로 판단(`link_neighbours`, `Seams.before/after`) | `test_touching_digits_join_in_any_layout_order`(row-reverse, `order`, 위치 지정 대조군) |

- CODEX가 보고한 5가지 배치는 직전 코드(`34a56df`)에서 실패하고 수정 후 통과(위치 지정은 양쪽 모두 잡히는 대조군). 전체 `72 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v1.0.

---

# 확인 검수 5 반영 — SKILL_REVIEW_CODEX_V3_FIX5.md(`67ca940`)

CODEX "조건부 통과". 직전 지적(공백 위치, `row-reverse`·`order`) 해소 확인. 바뀐 코드는 `scripts/render.py`의 `link_neighbours`뿐, 고정 패키지 v3 그대로(MANIFEST 해시 일치).

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| CODEX #1 | `<span>1</span><span>.</span><span>3개</span>`(화면 `1.3개`)이 통과(`34a56df`에서는 잡혔던 회귀) | 맞음 | 맞닿은 이웃이 소수점·쉼표만으로 된 조각이면 그 너머 맞닿은 조각까지 이어 읽음 | `test_separator_pieces_are_followed_to_the_next_touching_digit`(마침표·쉼표 단독 조각은 오류, 12px 떨어진 마침표는 통과) |
| CODEX #2 | 이웃 찾기가 모든 조각 쌍을 비교해 조각 수의 제곱으로 느려짐 | 맞음 | 세로 위치로 정렬해 같은 줄의 조각만 후보로 비교 | `test_neighbour_search_is_line_limited`(조각 1,000개: 이전 약 0.6초 → 약 0.03초, 줄 끝은 다음 줄과 잇지 않음) |

- 보고된 두 배치와 속도 테스트는 직전 코드(`660f939`)에서 실패하고 수정 후 통과. 전체 `77 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v1.1.

## 같은 회차 GEMINI 보고 — SKILL_REVIEW_GEMINI_V3_FIX5.md(`417aa08`, 검수 커밋 `15cd061`)

GEMINI "조건부"(Important 2, Minor 1). `26965b3`(위 CODEX 반영)보다 앞선 커밋을 검수했으므로 일부는 이미 해소됐다.

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| GEMINI #1 | 소수점·쉼표가 별도 조각(맨 텍스트 노드 포함, `row-reverse` 포함)인 숫자 변조 미검출 | 맞음 | `26965b3`의 구분자 이어 읽기로 해소 | `test_split_numbers_are_caught_through_separators_and_overlaps`(bare-dot-node, dot-span-value, reversed-with-dot) |
| GEMINI #1 부가 | 더 가까이 겹친 장식 기호 `·`가 맞닿은 숫자 `1`을 가려 `13개` 통과 | 맞음 | 가장 가까운 이웃 하나가 아니라 **맞닿은 이웃 모두**를 보고, 하나라도 숫자로 이어지면 이어진 것으로 판정 | 같은 테스트(decorative-overlap) |
| GEMINI #2 | 120px 배경 장식 번호 위 24px 본문 수치가 `ADDED_NUMBER` 오탐(DOM 순서와 무관) | 맞음 | 글자 크기가 2.2배 넘게 다른 두 조각은 이어진 숫자로 보지 않음(26px 옆 24px 같은 변조는 계속 잡힘) | `test_large_background_number_does_not_join_the_value`(DOM 앞·뒤) |
| GEMINI #3 | 이웃 찾기 제곱 시간(Minor) | 맞음 | `26965b3`의 같은 줄 한정 탐색으로 해소 | `test_neighbour_search_is_line_limited` |

- 새로 고친 3건(장식 겹침, 배경 번호 2가지)은 `26965b3`에서 실패하고 수정 후 통과. 전체 `83 passed`(Linux·Chromium 158). 고정 패키지 v3 해시 일치.
- `COMPARISON_PLAN.md` v1.2.

---

# 확인 검수 6 반영 — fa98f37에 대한 CODEX 결과(대화 보고), GEMINI 결과(대화 보고)

두 검수자 모두 파일 없이 대화로 보고했다. CODEX "조건부 통과", GEMINI "파일럿 진행 가능"(Minor 1건). 직전 지적(구분자 조각, 장식 겹침, 배경 번호, 이웃 탐색 속도) 해소는 두 검수자 모두 확인. 바뀐 코드는 `scripts/render.py`의 `touching`, `link_neighbours`뿐, 고정 패키지 v3 해시 일치.

| # | 지적 | 판단 | 반영 | 회귀 테스트 |
|---|---|---|---|---|
| CODEX | 54px `1` + 24px `3개`를 간격 없이 붙인 `13개`가 크기 비율 2.25 > 2.2로 통과(`660f939`에서는 잡힘) | 맞음 | 크기 비율로 떼어 보는 예외를 **겹친 경우(간격 < 0)**로 한정. 옆에 맞닿으면 크기 차이와 상관없이 이어진 숫자 | `test_size_difference_alone_does_not_separate_a_number`(54/24 인라인, 70/24 flex는 오류; 48/24 대조군; 120px 배경 번호는 통과) |
| GEMINI Minor | 크기 1.9~2.2배 + `vertical-align:top`이면 큰 조각의 세로 중심이 후보 범위 밖이라 이웃에서 빠짐 | 맞음 | 같은 줄 후보 범위를 조각 높이 × 2.2만큼 넓힘(판정은 그대로 `touching`) | 같은 테스트(44/22 top) |
| CODEX 참고 | 한 줄에 조각 1,000개를 몰면 이웃 탐색이 1.59 → 1.98초 | 참고 | 실제 상세페이지(한 줄 조각 수십 개)에서는 문제 없음. 같은 줄 안에서 가로 정렬로 더 줄이는 것은 보류 | — |

- 보고된 3건(54/24, 44/22 top, 70/24 flex)은 `fa98f37`에서 실패하고 수정 후 통과(대조군 2건은 양쪽 모두 기대대로). 전체 `88 passed`(Linux·Chromium 158).
- `COMPARISON_PLAN.md` v1.3.
