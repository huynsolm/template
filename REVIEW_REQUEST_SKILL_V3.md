# 재검수 요청 (공용): 검수 반영분과 파일럿 패키지 v3

> Codex·Gemini 등 어느 검수자에게나 이 문서를 그대로 전달하세요. **코드 수정이 아니라 재검수 보고서 작성**을 요청합니다.
> 전달 방법: Codex는 이 문서 전달, Gemini CLI는 저장소에서 `/review:skill-v3 <검수자 이름>`, 그 밖의 도구는 이 문서를 첫 메시지로 붙여넣기.

## 0. 검수자 공통 규칙
- **재검수다.** 자기 이전 보고서(`SKILL_REVIEW_<검수자>.md`, `SKILL_REVIEW_GEMINI_FIX.md`)와 반영 내역(`SKILL_REVIEW_RESPONSE.md`)은 읽어도 된다. **이번 회차의 다른 검수자 보고서(`SKILL_REVIEW_*_V3.md`)는 읽지 않는다.**
- 보고서 첫 줄에 도구·모델명(화면·설정에 보이는 그대로), 검수 날짜, 검수 커밋(`git rev-parse HEAD`)을 적는다.
- 실행하지 못한 것은 "실행 못함"과 이유를 적는다. 실행하지 않은 결과를 통과로 쓰지 않는다.
- 이해 상충: 세 서비스는 비교 실험 참가자다. 지시문·평가 기준·패키지 등 **실험 조건 변경 제안**은 발견 사항과 분리해 적는다. 채택은 사용자가 정한다. 고정 패키지는 고치지 않는다.

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, `claude/charming-hypatia-ahzpc7`, 검수 대상 커밋 **`ad30461`**
- 범위: `f510046..ad30461`(GEMINI가 마지막으로 본 커밋 이후. CODEX가 마지막으로 본 `4f29f2e` 이후는 `19a442a`, `ad30461`)
  | 커밋 | 내용 |
  |---|---|
  | `2320338`, `4f29f2e` | CODEX 1차: 127.0.0.1 임시 서버 렌더링(`file://` 미사용), 숫자 경계(`3개`→`13개`), 도구가 만든 피드백만 2라운드 허용 |
  | `19a442a` | GEMINI 재검수 R-1~R-4, CODEX 원문 #1~#6 반영 |
  | `ad30461` | 사용자 결정(2026-12-02) v3: 표현 검토 단어 12개 추가, 지시문 `portable-v1.1`, 패키지 v3, v2 폐기 |
- `detail-page-auto/`(앱)는 바뀌지 않았다(`git diff f510046..ad30461 -- detail-page-auto`가 비어 있어야 함).
- 기준 문서: `skills/detail-page-design/COMPARISON_PLAN.md` v0.5, `SKILL_REVIEW_RESPONSE.md`(지적별 반영표), `AGENTS.md`
- 산출물: `SKILL_REVIEW_<검수자>_V3.md`(한국어, 예: `SKILL_REVIEW_CODEX_V3.md`) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다. 푸시 권한이 없으면 보고서 전문을 답변으로 낸다.

## 2. 실행
```bash
git fetch origin && git checkout claude/charming-hypatia-ahzpc7 && git pull --ff-only
git rev-parse HEAD                                          # ad30461… 이상
git diff --stat f510046..HEAD -- detail-page-auto           # 비어 있어야 함
cd skills/detail-page-design
../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
git -C ../.. status --porcelain=v1                          # 테스트 후 깨끗해야 함
```
- `.venv`가 없으면 `REVIEW_REQUEST_SKILL.md` 3절의 준비 방법을 따른다. Windows는 `.venv\Scripts\python.exe`.
- 작성 환경 결과: `41 passed`(Linux, Chromium 158). 이 요청서로 받은 v3 재검수 반영 후 `48 passed`(반영 내역: `SKILL_REVIEW_RESPONSE.md` 마지막 절). 이전 검수에서 관리형 Chromium(`file://` 차단) 환경이 있었다면 그 환경에서 다시 실행해 달라.
- 흐름 재현: `comparison/README.md` 0~6단계를 **임시 폴더**(`--config`, `--runs`, `--packages` 지정)에서 v3 패키지와 가상 답변으로 실행한다. 커밋된 `pilot-config.json`·`packages/`는 바꾸지 않는다.
- 패키지 확인: v2는 삭제됐으므로 `git show 19a442a:skills/detail-page-design/comparison/packages/hand-cream-v2/PROMPT.md`와 현재 `packages/hand-cream-v3/PROMPT.md`를 비교한다(첫 줄 패키지 이름 외 차이는 사진 규칙 문장, SVG·alt 두 줄, 금지 표현 단어 목록, 참고 기준의 그림자·SVG·alt 문장뿐이어야 함). 두 패키지의 `MANIFEST.json` 해시가 파일과 일치하는지 확인한다.

## 3. 중점 확인 항목
1. **이전 지적 해소 여부** — 자기 이전 보고서의 지적이 `SKILL_REVIEW_RESPONSE.md` 표대로 해소됐는지 재현으로 확인한다(Critical·Important 우선).
2. **회귀 위험이 큰 새 동작**
   - 렌더링: 페이지 폴더만 `127.0.0.1` 임의 포트로 제공, 그 외 요청 차단, 페이지 JavaScript 끔(`render.py`의 `serve`, `run`). 경로 이탈(`../`), 포트 충돌, 서버 종료 누락, 프록시 설정 영향, JavaScript를 끈 상태에서 검사 수집(`COLLECT_JS`)이 정상인지.
   - 원문 대조: 숫자 경계(`occurrences`, `_joins_number`), 순서 번호는 단독 요소만, 공통 사양(SP2) 한 번 허용(`required_items`). SP2 예외로 **실제로 빠진 칸이 통과되는 경우**가 없는지.
   - 승인 문구 누락의 오류 승격(`MISSING_TEXT`), `data-section` 누락 오류(`NO_SECTION_MARKS`)가 정상 디자인에서 과도한 오류를 내지 않는지.
   - 경로 보정 범위(`common.py`의 `apply_allowed_fixes`): 태그 속성·CSS `url()`만. 본문 글자·주석·원격 주소 보존, `srcset` 처리.
   - 무결성: 검사 결과 해시 기록과 재사용 전·평가 시트 전 재대조(`check_run.py`의 `verify_attempt`, `blind_sheet.py`의 `collect`), 렌더링 실패의 사본별 기록(`render_errors`).
   - 2라운드 피드백 해시 기록·대조(`feedback.py`, `submit.py`의 `submit_round2`).
3. **v3 변경**
   - 추가 단어(누적, 재구매, 사은품, 증정, 이벤트, KC, FDA, 식약처, 촉촉, 수분, 탄력, 기능성)의 오탐·누락. 승인 원문 안의 단어는 후보에서 빠지는지.
   - `portable-v1.1`의 SVG·alt·그림자 규칙이 검사기 동작과 일치하는지: 글자 없는 인라인 SVG와 `xmlns`는 오류가 아니고, SVG 안 `<text>`는 덧붙인 글자로 잡히는지, `drop-shadow`·`box-shadow`는 허용되고 그 밖의 `filter`는 오류인지, `alt`를 캡션으로 보여도·안 보여도 통과하는지.
   - `SKILL.md`, `references/*`, `portable/instructions.md`, `PROMPT.md` 사이에 규칙이 서로 어긋나는 곳이 없는지.
4. **절차** — `comparison/README.md`: 표현 판정을 블라인드 평가 저장 뒤에 하는 순서(2026-12-02 결정)가 도구 흐름과 맞는지. 보고서가 판정 대기 상태를 경고하는지.
5. **AGENTS.md 규칙** — 유료 API·채팅 자동화·외부 다운로드 없음, 외부 명령 `shell=False`, 테스트가 커밋 파일을 바꾸지 않음, 가상 자료만. 렌더링 서버는 `127.0.0.1`에만 바인딩(AGENTS.md의 화면 바인딩 규칙과 같은 취지).

## 4. 알려진 한계와 보류 사항 (지적해도 되지만 "보류"로 구분)
- 원문의 짧은 값(`50 mL`)을 장식으로 반복하는 것, 사진 위 반투명 덮개·`transform`·`background-size`로 늘어난 사진, 사진·그라데이션 위 글자 대비는 자동 검사하지 않는다.
- 운영자 자기 신고 항목(모델명, 대화 연결, 메모리, 첨부, 실제로 보낸 피드백).
- 사용자 결정으로 보류: 피드백 30건 배분(`feedback-v1` 유지), 상품별 보고서 표, 한 답변에 완성 HTML이 여러 개일 때의 처리.

## 5. 보고서 형식 (`SKILL_REVIEW_<검수자>_V3.md`)
```markdown
# 상세페이지 디자인 스킬·비교 파일럿 도구 재검수 보고서(v3) — <검수자>
검수자 도구·모델: <화면에 보이는 그대로> / 검수 날짜: <YYYY-MM-DD> / 검수 커밋: <git rev-parse HEAD>
## 요약
- 판정: 파일럿 진행 가능 / 조건부 / 재작업 필요
- 실행 결과(테스트 수, git status, 흐름 재현, 패키지 비교 — 실행 못한 항목은 "실행 못함"과 이유)
## 이전 지적 해소 확인
| 이전 # | 판정(해결/부분/미해결) | 근거 |
## 중점 항목별 판정
| # | 판정 | 근거 |
## 새 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
```
