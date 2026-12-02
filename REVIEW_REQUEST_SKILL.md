# 검수 요청 (공용): 상세페이지 디자인 스킬과 서비스 비교 파일럿 도구

> Codex·Gemini 등 어느 검수자에게나 이 문서를 그대로 전달하세요. **코드 수정이 아니라 검수 보고서 작성**을 요청합니다.
> 전달 방법: Codex는 이 문서 전달, Gemini CLI는 저장소에서 `/review:skill <검수자 이름>`(`.gemini/commands/review/skill.toml`), 그 밖의 도구는 이 문서를 첫 메시지로 붙여넣기.

## 0. 검수자 공통 규칙
- **독립 검수**: 다른 검수자의 보고서(`SKILL_REVIEW_*.md`)를 읽지 않는다. 이미 있어도 열지 않는다.
- **검수자 이름**을 정해(예: `CODEX`, `GEMINI`) 보고서 파일 이름과 첫 줄에 쓴다. 보고서 첫 줄에 도구·모델명(화면·설정에 보이는 그대로)과 검수 날짜를 적는다.
- **실행하지 못한 것은 그렇게 적는다**: 테스트·렌더링·흐름 재현을 실행하지 못했다면(코드 실행이 없는 환경 등) 요약에 "실행 못함"과 이유를 쓰고, 해당 판정 근거를 "읽기만 함"으로 표시한다. 실행하지 않은 결과를 추정해 통과로 쓰지 않는다.
- **이해 상충 주의**: Claude·ChatGPT·Gemini는 이 비교 실험의 참가 서비스다. 코드 결함 지적은 그대로 하되, 지시문(`portable/instructions.md`)·평가 기준·패키지처럼 **실험 조건을 바꾸자는 제안**은 발견 사항과 분리해 "실험 조건 변경 제안" 절에 적는다. 채택은 사용자가 정한다. 고정된 패키지(`comparison/packages/`)는 고치지 않는다(바꾸려면 버전을 올린다).

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, **`claude/charming-hypatia-ahzpc7`** (M9 작업 브랜치 `ccr-f9c07036-vgvm5j`와 다름. 이 브랜치는 M9 커밋 `7e2ce7d` 위에서 시작)
- 범위: `7e2ce7d..HEAD` — `skills/detail-page-design/` 아래 새 파일, Gemini CLI 설정(`GEMINI.md`, `.gemini/commands/`), 이 문서. **`detail-page-auto/`(앱)는 바뀌지 않았다**(`git diff 7e2ce7d..HEAD -- detail-page-auto`가 비어 있어야 함).
- 기준 문서: `skills/detail-page-design/COMPARISON_PLAN.md`(최신판, 맨 위 버전 표기 확인), `skills/detail-page-design/SKILL.md`, `AGENTS.md`(적용 가능한 규칙)
- 산출물: `SKILL_REVIEW_<검수자>.md`(한국어, 예: `SKILL_REVIEW_CODEX.md`, `SKILL_REVIEW_GEMINI.md`) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다. 푸시 권한이 없으면 보고서 전문을 답변으로 낸다.

## 2. 배경 (사용자 결정)
- 앱의 7개 테마가 단조로워, 디자인은 AI(사용자가 구독 중인 채팅 서비스)가 상품마다 새로 짜고, 앱은 문구 검수·사실 확인을 맡는 방향을 검토 중이다(2026-12-01).
- 1단계로 Claude Skill `detail-page-design`을 만들었다: 승인된 문구(앱의 Document JSON)와 사진으로 860px HTML을 디자인하고, `scripts/render.py`로 JPG 렌더링과 규칙 검사를 한다. 같은 지시를 ChatGPT·Gemini에도 쓸 수 있게 `portable/instructions.md`를 둔다.
- 2단계로 Claude·ChatGPT·Gemini를 같은 입력으로 비교하는 **파일럿 도구**를 만들었다(트랙 A, 상품 2 × 반복 1 × 서비스 3 × 라운드 2 = 12개). 실제 채팅 생성과 사람 평가는 아직 하지 않았다. 도구는 채팅 사이트를 조작하지 않는다.
- 앱에 "외부 HTML 가져오기·대조 검사" 단계를 넣는 작업은 **아직 하지 않았다**(범위 밖).

## 3. 실행
```bash
git fetch origin && git checkout claude/charming-hypatia-ahzpc7 && git pull --ff-only
git diff --stat 7e2ce7d..HEAD -- detail-page-auto          # 비어 있어야 함
cd detail-page-auto
# .venv가 없으면: python3.12 -m venv .venv && .venv/bin/python -m pip install --require-hashes -r requirements.lock
#                 (Chromium이 없으면 .venv/bin/python -m playwright install chromium)
cd ../skills/detail-page-design
../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
git -C ../.. status --porcelain=v1                          # 테스트 후 깨끗해야 함
```
Windows는 `.venv\Scripts\python.exe`를 쓴다.
- 작성 환경 결과: `41 passed`(Linux, Chromium 158). GEMINI 검수(`SKILL_REVIEW_GEMINI.md`) 과 CODEX 검수 반영 내역은 `SKILL_REVIEW_RESPONSE.md`에 있다. 독립 검수 원칙에 따라 **처음 검수하는 검수자는 두 파일을 읽지 않고** 검수한 뒤, 끝에 "이전 지적 재확인" 절을 덧붙여도 된다. 테스트는 실제 Chromium으로 렌더링하며, 실제 AI 서비스·네트워크는 호출하지 않는다(가상 답변 텍스트 사용).
- 가능하면 흐름 재현: `comparison/README.md`의 0~5단계를 **임시 폴더**(`--config`, `--runs`로 지정)에서 가상 답변으로 실행해 제출 → 검사 → 피드백 → 2라운드 → 평가 시트 → 보고서가 이어지는지 확인한다. 커밋된 `pilot-config.json`·`packages/`는 바꾸지 않는다.

## 4. 변경 파일
| 파일 | 역할 |
|---|---|
| `skills/detail-page-design/SKILL.md`, `references/*.md` | 스킬 지시(문구 불변 원칙, 무드·섹션 패턴·디자인 원칙·입력 형식) |
| `portable/instructions.md`(`portable-v1.1`), `portable/portable-prompt.md` | 서비스 공통 지시문과 사용 안내 |
| `scripts/render.py` | 렌더링(860px JPG, 390px 축소본)과 검사. 오류/경고/덧붙인 라벨/표현 검토 후보/눈으로 확인 목록, 렌더링 조건 기록 |
| `comparison/common.py` | 결과 분류(`OUTCOMES`), 재시도 규칙, HTML 추출, 허용 경로 수정 |
| `comparison/build_package.py` | 고정 입력 패키지(PROMPT.md 한 덩어리, 사진, MANIFEST 해시) |
| `comparison/pilot.py` | 모델 고정(lock)·진행 현황 |
| `comparison/submit.py` | 답변 원문 저장, 추출, 경로 수정, 모델 일치·대화 연결·재시도 규칙 강제 |
| `comparison/check_run.py` | 무결성 확인, raw/수정본 둘 다 검사 |
| `comparison/feedback.py` | 2라운드 피드백(`feedback-v1`) |
| `comparison/blind_sheet.py` | 블라인드 평가 시트(정적 HTML)와 시트 밖 대응표 |
| `comparison/report.py` | 라운드별 보고서(합산 점수 없음) |
| `comparison/packages/{ventilation-box-v3,hand-cream-v3}/` | 고정 패키지(생성물, 수정 금지 대상). v1·v2는 사용 전 폐기 |
| `evals/*` | 가상 상품 3개(환기함·보틀·핸드크림) 입력과 스킬 테스트 케이스. 핸드크림 사진은 `make_images.py`(Pillow)로 그림 |
| `tests/test_comparison.py`, `tests/test_review_fixes.py` | 자동 테스트 41개(후자는 GEMINI·CODEX 검수 회귀 테스트) |
| `GEMINI.md`, `.gemini/commands/` | Gemini CLI에서 스킬·검수 요청을 쓰기 위한 설정(사용자 명령 `/detail-page:design`, `/review:skill`) |

## 5. 중점 확인 항목
1. **문구 불변 검사의 정확성** (`render.py`의 `covered_mask`, `classify_text`, `coverage`)
   - 원문 문자열 전체가 나타난 위치만 원문으로 인정하고, 나머지 글자를 덧붙인 글자로 분류하는가. 원문을 바꾸거나 줄인 경우가 빠짐없이 오류(`ADDED_TEXT`/`ADDED_NUMBER`) 또는 `MISSING_REQUIRED`/`MISSING_TEXT`로 잡히는가.
   - 놓칠 수 있는 경우를 찾아 달라: 예) 원문 짧은 값(`3개`)을 장식으로 반복, 원문 순서를 바꿔 의미가 달라지는 배치, CSS `text-transform`, CSS `content`(현재 오류), 사진 속 글자(검사 불가).
2. **표현 검토 후보** (`render.py`의 `claim_candidates`, `negated`) — 오류가 아니라 후보로만 표시, 부정 문맥 표시, 승인 원문은 제외. 오탐·누락 사례, 단어 목록의 적절성.
3. **레이아웃 검사** (`render.py`의 `layout_checks`, `image_checks`, `COLLECT_JS`) — 잘림·페이지 밖·사진 늘어남·입력 외 사진·필터 판정의 오탐/누락. 대비는 글자 한 점의 배경으로 계산하고 사진·그라데이션 위는 "눈으로 확인"으로 넘기는 방식의 한계.
4. **추출과 허용 수정** (`common.py`의 `code_blocks`, `extract_html`, `apply_allowed_fixes`)
   - 여러 코드 블록 이어 붙이기, html 표시 없는 블록 포함 조건, 잘림 판정이 계획 6절·5절과 맞는가. 설명용 짧은 코드 조각이 섞여 들어갈 위험.
   - 허용 수정이 사진·글꼴 경로 두 가지로만 한정되는가(`srcset` 등 미처리 경로 포함 확인). 같은 입력이면 같은 결과인가.
5. **실험 규칙 강제** (`submit.py`의 `store_attempt`·`submit_round1`·`submit_round2`, `check_run.py`의 `verify_attempt`·`check_attempt`, `pilot.py`의 `lock`)
   - 모델 고정·불일치 거부, 1라운드 새 대화/추가 요청 0회, 2라운드 같은 대화·피드백 선행, 재시도는 사용량 한도·서비스 오류만, 시도 최대 3회 후 "중단", 완전한 HTML이 있는데 "거부"로 적으면 거부.
   - 운영자 입력(모델명·대화 연결·메모리)은 자기 신고라는 한계 외에 우회 경로가 있는가.
   - 수작업 변경 탐지: raw에 허용 수정을 다시 적용한 결과와 page.html 비교. response.md·raw 해시 확인.
6. **피드백 공정성** (`feedback.py`의 `build_feedback`) — 모든 결과에 같은 규칙·양식인가. 경고·후보·사람 의견이 섞이지 않는가. 30건 상한의 영향.
7. **블라인드성** (`blind_sheet.py`의 `collect`, `make_sheet`) — 시트 폴더(파일 이름·HTML)에 서비스·모델·run_id가 드러나지 않는가. 대응표가 시트 폴더 밖에 있는가. 렌더링 이미지 자체에 서비스를 짐작할 단서가 남을 수 있는가(예: 페이지 글자).
8. **보고서** (`report.py`의 `build_report`) — 라운드 분리, 합산 점수 없음, 단일 평가자 표시, 실패·중단·경로 수정 집계, 렌더링 조건·설정 해시 불일치 경고, 판정 대기 후보 표시.
9. **AGENTS.md 규칙 준수** — 유료 API·SDK 미사용, 채팅 사이트 자동 조작·크롤링 없음, 외부 이미지·폰트 다운로드 없음(폰트는 저장소 font-library만, 테마 CSS 외부 URL 금지와 같은 취지로 HTML 외부 주소 차단), AI가 후기·별점·가격을 만들지 않게 하는 지시와 검사, 외부 명령 `shell=False`(`render.py`의 `git_commit`), 테스트가 커밋된 파일을 바꾸지 않음, 실제 상품·거래처 자료 없음(가상 상품만).
10. **계획과 구현의 차이** — `COMPARISON_PLAN.md` 각 절이 도구로 실제 강제되는지, 문서로만 남은 규칙은 무엇인지 구분해 달라.

## 6. 작성자가 알고 있는 한계
- `render.py`는 검사할 HTML 옆에 `fonts/` 폴더를 복사한다(사용자 폴더에 쓰기 발생). 비교 도구는 사본 폴더(`render/`)에서만 렌더링한다.
- 1차 스킬 테스트(스킬 사용/미사용, 가상 상품 2개)의 산출물은 세션 임시 폴더에 있었고 저장소에 커밋하지 않았다. 그 결과에서 나온 보완점은 `references/`와 검사에 반영했다.
- 평가 시트의 표시 순서는 브라우저 난수이며 시드를 고정하지 않는다(대신 `order_shown`을 평가 파일에 기록).
- 보고서의 서비스별 중앙값은 상품·반복을 합쳐 계산한다(파일럿은 상품 2 × 반복 1).
- 모델명·대화 연결·메모리 설정은 운영자가 화면을 보고 입력하는 값이다.

## 7. 보고서 형식 (`SKILL_REVIEW_<검수자>.md`)
```markdown
# 상세페이지 디자인 스킬·비교 파일럿 도구 검수 보고서 — <검수자>
검수자 도구·모델: <화면에 보이는 그대로> / 검수 날짜: <YYYY-MM-DD> / 검수 커밋: <git rev-parse HEAD>
## 요약
- 판정: 파일럿 진행 가능 / 조건부 / 재작업 필요
- 실행 결과(테스트 수, git status, 흐름 재현 여부 — 실행 못한 항목은 "실행 못함"과 이유)
## 중점 항목별 판정
| # | 판정 | 근거 |
## 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일:줄 | 내용 | 재현 방법 | 수정 방향 |
## 계획 대비 강제 여부
| 계획 절 | 도구로 강제 / 문서 규칙만 | 비고 |
## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상(지시문·평가 기준·패키지 등) | 제안 | 이유 |
```
