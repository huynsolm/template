# 확인 검수 요청 5 (공용): 글자 영역 측정과 화면 이웃 기준

> Codex·Gemini 등 어느 검수자에게나 이 문서를 그대로 전달하세요. **코드 수정이 아니라 확인 보고서 작성**을 요청합니다. 범위가 작아 한 검수자만으로도 충분합니다.
> 전달 방법: Codex는 이 문서 전달, Gemini CLI는 저장소에서 `/review:skill-v3-fix5 <검수자 이름>`, 그 밖의 도구는 이 문서를 첫 메시지로 붙여넣기.

## 0. 검수자 공통 규칙
- 확인 검수다. 자기 이전 보고서와 `SKILL_REVIEW_RESPONSE.md` 마지막 절("확인 검수 4 반영")은 읽어도 된다. **이번 회차의 다른 검수자 보고서(`SKILL_REVIEW_*_V3_FIX5.md`)는 읽지 않는다.**
- 보고서 첫 줄에 도구·모델명(화면·설정에 보이는 그대로), 검수 날짜, 검수 커밋(`git rev-parse HEAD`)을 적는다.
- 실행하지 못한 것은 "실행 못함"과 이유를 적는다. 실행하지 않은 결과를 통과로 쓰지 않는다.
- 실험 조건(지시문·평가 기준·패키지) 변경 제안은 발견 사항과 분리한다. 고정 패키지는 고치지 않는다.

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, `claude/charming-hypatia-ahzpc7`, 검수 대상 커밋 **`660f939`**
- 범위: `34a56df..660f939` — 코드는 `660f939` 한 커밋. **바뀐 코드는 `skills/detail-page-design/scripts/render.py`뿐**:
  - 수집 코드(`COLLECT_JS`): 텍스트 노드의 글자 영역을 앞뒤 공백(nbsp 포함)을 뺀 범위로 잰다.
  - `Seams`, `link_neighbours`, `joined`, `_joins_number`: 숫자가 이어졌는지를 문서 순서의 앞뒤 글자가 아니라 **화면에서 왼쪽·오른쪽에 맞닿은 글자**로 판단한다(맞닿음 기준 `touching`은 이전과 같음: 같은 줄, 간격 ≤ max(1.5px, 작은 글자 크기 × 0.12) + letter-spacing, 겹침 포함).
  - 그 밖에 테스트 1개, `COMPARISON_PLAN.md` v1.0, `SKILL_REVIEW_RESPONSE.md`.
- **바뀌지 않아야 하는 것**: `comparison/`(도구·고정 패키지 v3), `portable/`, `references/`, `SKILL.md`, `detail-page-auto/`.
- 산출물: `SKILL_REVIEW_<검수자>_V3_FIX5.md`(한국어) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다. 푸시 권한이 없으면 보고서 전문을 답변으로 낸다.

## 2. 실행
```bash
git fetch origin && git checkout claude/charming-hypatia-ahzpc7 && git pull --ff-only
git rev-parse HEAD                                                        # 660f939… 이상
git diff --stat 34a56df..HEAD -- detail-page-auto skills/detail-page-design/comparison \
  skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md   # 비어 있어야 함
cd skills/detail-page-design
../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
git -C ../.. status --porcelain=v1                                        # 테스트 후 깨끗해야 함
```
- `.venv` 준비는 `REVIEW_REQUEST_SKILL.md` 3절. Windows는 `.venv\Scripts\python.exe`.
- 작성 환경 결과: `72 passed`(Linux, Chromium 158). 이 요청서로 받은 확인 검수 5 반영 후 `77 passed`(반영 내역: `SKILL_REVIEW_RESPONSE.md` 마지막 절). 관리형 Chromium 환경이 있으면 그 환경에서도 실행해 달라.
- 흐름 재현(가능하면): `comparison/README.md` 0~6단계를 임시 폴더(`--config`, `--runs`, `--packages`)에서 v3 패키지와 가상 답변으로.

## 3. 확인 항목
1. **직전 지적 해소** (`SKILL_REVIEW_CODEX_V3_FIX4.md`)
   | 지적 | 확인할 동작 |
   |---|---|
   | CODEX #1 | `<span>01</span> <strong>320 mm</strong>`, `<span>01 </span><strong>320 mm</strong>`, `<span>01</span><strong> 320 mm</strong>`, `<span>01&nbsp;</span><strong>320 mm</strong>` 모두 `ADDED_NUMBER` 없음 |
   | CODEX #2 | `row-reverse`·`order`로 화면에 `1`+`3개`가 맞닿아 보이면 `ADDED_NUMBER` |
2. **이전 회차 사례 유지** — `tests/test_review_fixes.py`의 `test_number_joins_follow_what_is_seen`(11가지 배치), 배지 테스트, `test_separate_cells_*`, `test_br_inside_one_cell_*`, `test_note_with_br_*`가 계속 통과하는지. 특히 다음이 다시 열리지 않았는지:
   - 숫자 변조: 간격 0 flex, `display:contents`, 숨긴 `<br>`·공백, `font-size:0`, 음수 여백, inline-block 2px, letter-spacing.
   - 배지 오탐: flex 4px·16px, grid 열 간격, 8px 여백 인라인 배지, 패딩 표 칸.
3. **새 동작의 부작용**
   - 화면 이웃 기준이 **줄바꿈된 긴 문장**(마지막 줄 끝 숫자와 다음 요소 첫 숫자), **여러 단(column) 배치**, **표의 이웃 칸**(패딩이 거의 없는 표), **겹쳐 놓은 장식 숫자**(큰 배경 숫자 위 글자)에서 엉뚱한 글자를 이웃으로 잡지 않는지.
   - 공백을 뺀 글자 영역이 **잘림(`CLIPPED_TEXT`)·페이지 밖(`OFFSCREEN_TEXT`)·대비 계산**에 영향을 주지 않는지(공백만 잘리는 경우 등).
   - 한 줄에 여러 텍스트 조각이 많은 페이지에서 이웃 계산(조각 수의 제곱)이 렌더링 시간에 문제를 주지 않는지.
4. **불변 확인** — v3 두 패키지의 `MANIFEST.json` 해시, `instructions_sha256`, `references_sha256`가 현재 파일과 일치하는지.

## 4. 알려진 한계와 보류 (지적해도 되지만 "보류"로 구분)
- 26px 글자 기준 약 3px보다 가깝게 붙인 배지는 이어진 숫자로 본다(화면에서도 붙어 읽힘). 같은 칸 안 공백으로 떨어진 `1 3개`는 순서 번호와 값으로 읽는다.
- 음수 기호(`-3개`), 짧은 원문 값 장식 반복, 사진 위 덮개·변형, 사진·그라데이션 위 대비, 운영자 자기 신고 항목, `SPEC_ROW_LINK`는 경고(사람 확인).
- 사용자 결정으로 보류: 피드백 30건 배분, 상품별 보고서 표, 한 답변에 완성 HTML이 여러 개일 때의 처리.

## 5. 보고서 형식 (`SKILL_REVIEW_<검수자>_V3_FIX5.md`)
```markdown
# 확인 검수 5 보고서 — <검수자>
검수자 도구·모델: <화면에 보이는 그대로> / 검수 날짜: <YYYY-MM-DD> / 검수 커밋: <git rev-parse HEAD>
## 요약
- 판정: 파일럿 진행 가능 / 조건부 / 재작업 필요
- 실행 결과(테스트 수, git status, 불변 확인, 흐름 재현 — 실행 못한 항목은 "실행 못함"과 이유)
## 직전 지적 해소 확인
| 지적 | 판정(해결/부분/미해결) | 근거 |
## 이전 회차 사례 유지
| 사례 | 판정 | 근거 |
## 새 동작의 부작용
| # | 판정 | 근거 |
## 새 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
```
