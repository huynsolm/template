# 확인 검수 요청 (공용): v3 재검수 반영분

> Codex·Gemini 등 어느 검수자에게나 이 문서를 그대로 전달하세요. **코드 수정이 아니라 확인 보고서 작성**을 요청합니다.
> 전달 방법: Codex는 이 문서 전달, Gemini CLI는 저장소에서 `/review:skill-v3-fix <검수자 이름>`, 그 밖의 도구는 이 문서를 첫 메시지로 붙여넣기.

## 0. 검수자 공통 규칙
- **확인 검수다.** 자기 v3 보고서(`SKILL_REVIEW_<검수자>_V3.md`)와 반영 내역(`SKILL_REVIEW_RESPONSE.md` 마지막 절 "v3 재검수 반영")은 읽어도 된다. **이번 회차의 다른 검수자 보고서(`SKILL_REVIEW_*_V3_FIX.md`)는 읽지 않는다.** 다른 검수자의 v3 지적이 반영표에 있으면 그 항목도 함께 확인해 달라.
- 보고서 첫 줄에 도구·모델명(화면·설정에 보이는 그대로), 검수 날짜, 검수 커밋(`git rev-parse HEAD`)을 적는다.
- 실행하지 못한 것은 "실행 못함"과 이유를 적는다. 실행하지 않은 결과를 통과로 쓰지 않는다.
- 실험 조건(지시문·평가 기준·패키지) 변경 제안은 발견 사항과 분리해 적는다. 채택은 사용자가 정한다. 고정 패키지는 고치지 않는다.

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, `claude/charming-hypatia-ahzpc7`, 검수 대상 커밋 **`2542b0d`**
- 범위: `ad30461..2542b0d` — 코드는 `2542b0d` 한 커밋(그 앞 두 커밋은 v3 보고서). 바뀐 파일은 `skills/detail-page-design/`의 `scripts/render.py`, `comparison/{common,feedback,report}.py`, 테스트 2개, `COMPARISON_PLAN.md`(v0.6), `comparison/README.md`, 그리고 `SKILL_REVIEW_RESPONSE.md`, `REVIEW_REQUEST_SKILL_V3.md`.
- **바뀌지 않아야 하는 것**: 고정 패키지 v3(`comparison/packages/*-v3/`), `portable/instructions.md`(portable-v1.1), `references/*`, `SKILL.md`, `detail-page-auto/`(앱).
- 산출물: `SKILL_REVIEW_<검수자>_V3_FIX.md`(한국어) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다. 푸시 권한이 없으면 보고서 전문을 답변으로 낸다.

## 2. 실행
```bash
git fetch origin && git checkout claude/charming-hypatia-ahzpc7 && git pull --ff-only
git rev-parse HEAD                                                        # 2542b0d… 이상
git diff --stat ad30461..HEAD -- detail-page-auto skills/detail-page-design/comparison/packages \
  skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md   # 비어 있어야 함
cd skills/detail-page-design
../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
git -C ../.. status --porcelain=v1                                        # 테스트 후 깨끗해야 함
```
- `.venv` 준비는 `REVIEW_REQUEST_SKILL.md` 3절. Windows는 `.venv\Scripts\python.exe`.
- 작성 환경 결과: `48 passed`(Linux, Chromium 158). 이 요청서로 받은 확인 검수 반영 후 `52 passed`(반영 내역: `SKILL_REVIEW_RESPONSE.md` 마지막 절). 관리형 Chromium 환경이 있으면 그 환경에서도 실행해 달라.
- 흐름 재현(가능하면): `comparison/README.md` 0~6단계를 **임시 폴더**(`--config`, `--runs`, `--packages`)에서 v3 패키지와 가상 답변으로. 커밋된 `pilot-config.json`·`packages/`는 바꾸지 않는다.

## 3. 확인 항목
1. **v3 지적 해소** — `SKILL_REVIEW_RESPONSE.md` "v3 재검수 반영" 표의 각 행을 재현으로 확인한다.
   | 지적 | 확인할 동작 | 관련 함수 |
   |---|---|---|
   | GEMINI V3-1 | 떨어진 `01` 배지 + `50 mL`은 오류 없음, 같은 줄에 붙은 `<span>1</span><span>3개</span>`은 `ADDED_NUMBER` | `render.py` `glued`, `joined`, `_joins_number` |
   | GEMINI V3-2 / CODEX #5 | `QUICK CHECK`·`OF DAILY`·`BACKCASE`는 후보 아님, `KC 인증`은 후보. 부정 표시는 일치 위치의 문장 기준 | `word_pattern`, `negated`, `claim_candidates` |
   | GEMINI V3-3 | 주석 `가상 사양이며…`만 있고 공통 값 `가상 사양`이 없으면 `MISSING_REQUIRED` | `consume_counts`, `coverage` |
   | CODEX V3 #2 | 행끼리 값을 맞바꾸면 `SPEC_ROW_LINK` 경고 + 사람 확인 항목, 정상 표는 경고 없음 | `in_order`, `spec_rows_linked` |
   | GEMINI V3-4 / CODEX V3 #4 | SVG `<image href="data:…">`는 `DATA_IMAGE`, SVG 안 `<text>`·`<title>`·`<desc>`는 `SVG_TEXT` | `COLLECT_JS`, `classify_text` |
   | GEMINI V3-5 / CODEX V3 #1 | 검사 후 `check-report.json`을 고치면 피드백 생성 거부, 수정본 렌더링 실패 시도는 정해진 한 줄, 보고서에 "렌더링 실패" | `feedback.py` `build_feedback`, `report.py` |
   | GEMINI V3-6 / CODEX V3 #3 | 바꿀 것이 없는 `srcset`·data·원격 후보·CSS 주석은 바이트 그대로, 따옴표 없는 `src=` 보정 | `common.py` `apply_allowed_fixes` |
   | GEMINI V3-7 / CODEX V3 #6 | README 5단계 표기, 계획서 "할인·판촉" | 문서 |
2. **새 동작의 부작용**
   - 화면 위치 기반 이어짐 판정(`glued`: 같은 줄, 간격 ≤ 글자 크기 0.35배)이 정상 디자인에서 숫자 경계를 놓치거나(예: 좁은 간격의 배지) 과하게 잡는 경우.
   - 긴 문구 우선 계산(`consume_counts`)이 정상 페이지에서 필수 칸을 덜 세는 경우(예: 사양 칸이 FAQ·주석 문장 안에도 들어 있는 상품).
   - `SPEC_ROW_LINK`가 흔한 표 배치(행마다 카드, 2단 그리드, 공통 사양 별도 상자)에서 과하게 뜨는지.
   - 표현 후보를 화면 글자에서 찾도록 바꾼 뒤 승인 원문 속 단어가 후보로 새어 나오지 않는지.
   - `SVG_TEXT` 오류가 글자 없는 SVG 아이콘·`xmlns`에는 나오지 않는지.
3. **패키지·지시문 불변** — v3 두 패키지의 `MANIFEST.json` 해시, `instructions_sha256`, `references_sha256`가 현재 파일과 일치하는지.

## 4. 알려진 한계와 보류 (지적해도 되지만 "보류"로 구분)
- 음수 기호(`-3개`) 미구분, 짧은 원문 값 장식 반복, 사진 위 덮개·변형, 사진·그라데이션 위 대비, 운영자 자기 신고 항목.
- `SPEC_ROW_LINK`는 창의적 배치와 구분할 수 없어 오류가 아닌 사람 확인으로 둠.
- 사용자 결정으로 보류: 피드백 30건 배분, 상품별 보고서 표, 한 답변에 완성 HTML이 여러 개일 때의 처리.

## 5. 보고서 형식 (`SKILL_REVIEW_<검수자>_V3_FIX.md`)
```markdown
# v3 재검수 반영 확인 보고서 — <검수자>
검수자 도구·모델: <화면에 보이는 그대로> / 검수 날짜: <YYYY-MM-DD> / 검수 커밋: <git rev-parse HEAD>
## 요약
- 판정: 파일럿 진행 가능 / 조건부 / 재작업 필요
- 실행 결과(테스트 수, git status, 불변 확인, 흐름 재현 — 실행 못한 항목은 "실행 못함"과 이유)
## v3 지적 해소 확인
| 지적 | 판정(해결/부분/미해결) | 근거 |
## 새 동작의 부작용
| # | 판정 | 근거 |
## 새 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
```
