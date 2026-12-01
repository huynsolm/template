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

## 3. 사용자 결정 대기 (GEMINI "실험 조건 변경 제안")
| # | 제안 | 상태 |
|---|---|---|
| 1 | 표현 검토 단어 추가(촉촉, 수분, 탄력, 기능성, KC, 식약처, 사은품, 증정 등) | 대기. 바꾸면 PROMPT.md가 바뀌므로 패키지 v3 |
| 2 | 단일 평가자 절차: 표현 판정(claim-verdicts)을 블라인드 평가 뒤로, 생성과 평가 사이 간격 | 대기. README 절차 변경 |
| 3 | 지시문에 인라인 SVG·`alt` 표시 방식·`drop-shadow` 허용 명시 | 대기. 지시문 변경 → `portable-v1.1`, 패키지 v3 |
| 4 | 피드백 30건 상한 배분(코드별), 오류 0건일 때 끝 문장 완화 | 대기. `feedback-v2` |
| 5 | 보고서에 상품별 분리 표 | 대기(본 실험 확대 시) |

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
