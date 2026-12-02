# 확인 검수 요청 2 (공용): v3 반영 확인 검수의 반영분

> Codex·Gemini 등 어느 검수자에게나 이 문서를 그대로 전달하세요. **코드 수정이 아니라 확인 보고서 작성**을 요청합니다. 범위가 작아 한 검수자만으로도 충분합니다.
> 전달 방법: Codex는 이 문서 전달, Gemini CLI는 저장소에서 `/review:skill-v3-fix2 <검수자 이름>`, 그 밖의 도구는 이 문서를 첫 메시지로 붙여넣기.

## 0. 검수자 공통 규칙
- 확인 검수다. 자기 이전 보고서(`SKILL_REVIEW_<검수자>_V3_FIX.md`)와 `SKILL_REVIEW_RESPONSE.md` 마지막 절("v3 반영 확인 검수 반영")은 읽어도 된다. **이번 회차의 다른 검수자 보고서(`SKILL_REVIEW_*_V3_FIX2.md`)는 읽지 않는다.** 반영표에 있는 다른 검수자의 지적도 함께 확인해 달라.
- 보고서 첫 줄에 도구·모델명(화면·설정에 보이는 그대로), 검수 날짜, 검수 커밋(`git rev-parse HEAD`)을 적는다.
- 실행하지 못한 것은 "실행 못함"과 이유를 적는다. 실행하지 않은 결과를 통과로 쓰지 않는다.
- 실험 조건(지시문·평가 기준·패키지) 변경 제안은 발견 사항과 분리한다. 고정 패키지는 고치지 않는다.

## 1. 요청
- 저장소·브랜치: `huynsolm/template`, `claude/charming-hypatia-ahzpc7`, 검수 대상 커밋 **`18499ed`**
- 범위: `2542b0d..18499ed` — 코드는 `18499ed` 한 커밋, **바뀐 코드는 `skills/detail-page-design/scripts/render.py`뿐**(`glued`, `crosses_gap`, `consume_counts`, `claim_candidates`, `classify_text`). 그 밖에 테스트 1개, `COMPARISON_PLAN.md` v0.7, 반영 내역·요청서 문서.
- **바뀌지 않아야 하는 것**: `comparison/`(도구·고정 패키지 v3), `portable/`, `references/`, `SKILL.md`, `detail-page-auto/`.
- 산출물: `SKILL_REVIEW_<검수자>_V3_FIX2.md`(한국어) **한 파일만** 커밋·푸시. 코드·테스트·다른 문서는 수정하지 않는다. 푸시 권한이 없으면 보고서 전문을 답변으로 낸다.

## 2. 실행
```bash
git fetch origin && git checkout claude/charming-hypatia-ahzpc7 && git pull --ff-only
git rev-parse HEAD                                                        # 18499ed… 이상
git diff --stat 2542b0d..HEAD -- detail-page-auto skills/detail-page-design/comparison \
  skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md   # 비어 있어야 함
cd skills/detail-page-design
../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
git -C ../.. status --porcelain=v1                                        # 테스트 후 깨끗해야 함
```
- `.venv` 준비는 `REVIEW_REQUEST_SKILL.md` 3절. Windows는 `.venv\Scripts\python.exe`.
- 작성 환경 결과: `52 passed`(Linux, Chromium 158). 이 요청서로 받은 확인 검수 2 반영 후 `59 passed`(반영 내역: `SKILL_REVIEW_RESPONSE.md` 마지막 절). 관리형 Chromium 환경이 있으면 그 환경에서도 실행해 달라.
- 흐름 재현(가능하면): `comparison/README.md` 0~6단계를 임시 폴더(`--config`, `--runs`, `--packages`)에서 v3 패키지와 가상 답변으로.

## 3. 확인 항목
1. **직전 지적 해소** — `SKILL_REVIEW_RESPONSE.md` 마지막 절 표의 각 행을 재현으로 확인한다.
   | 지적 | 확인할 동작 |
   |---|---|
   | CODEX #1 | 승인 행 `상품 / 구성`, `분류 / 상품 구성`을 별도 칸(`td` 4개)으로 표시하면 `MISSING_REQUIRED` 없음. `<td>상품 <em>구성</em></td>`처럼 한 칸을 인라인으로 나눠도 없음 |
   | GEMINI VF-1, CODEX #2 | 한 요소의 승인 문구 속 단어는 후보 아님, 같은 단어가 추가 구간에 있으면 그 위치만 후보. 미승인 구간 둘이면 중복 없음. `No 1`(점 없음) 후보 |
   | GEMINI VF-2, CODEX #3 | `01` 배지와 숫자 사이 간격 4px(26px)·16px(64px)에서 `ADDED_NUMBER` 없음. 맞닿은 `<span>1</span><span>3개</span>`은 여전히 `ADDED_NUMBER` |
2. **좁힌 기준의 부작용** — 이번 수정이 이전에 막은 결함을 다시 열지 않았는지가 핵심이다.
   - "맞닿음" 기준(간격 ≤ max(1.5px, 작은 글자 크기 × 0.06), 같은 줄)이 너무 좁아져 **숫자 변조가 다시 통과**하는 배치가 있는지: 예) `letter-spacing`, 음수 여백, `display:inline-block` 조각, 줄바꿈 직후 이어지는 숫자, 서로 다른 글꼴 크기의 인라인 조각(`<span>1</span><span style="font-size:40px">3개</span>`).
   - 두 단계 계산(`consume_counts`: 한 요소 안 일치 먼저, 요소에 걸친 일치 나중)이 **주석 속 공통 값(이전 GEMINI V3-3)** 을 다시 세지 않는지, 줄바꿈(`<br>`)·인라인 태그로 나뉜 긴 원문을 놓치지 않는지.
   - 표현 후보 위치 대조(`claim_candidates`의 정규화 위치 사상)가 공백·줄바꿈·NFC 정규화가 섞인 문장, 영문 대소문자, 기호(`%`)에서 위치를 잘못 맞추지 않는지.
3. **불변 확인** — v3 두 패키지의 `MANIFEST.json` 해시, `instructions_sha256`, `references_sha256`가 현재 파일과 일치하는지.

## 4. 알려진 한계와 보류 (지적해도 되지만 "보류"로 구분)
- 음수 기호(`-3개`), 짧은 원문 값 장식 반복, 사진 위 덮개·변형, 사진·그라데이션 위 대비, 운영자 자기 신고 항목, `SPEC_ROW_LINK`는 경고(사람 확인).
- 사용자 결정으로 보류: 피드백 30건 배분, 상품별 보고서 표, 한 답변에 완성 HTML이 여러 개일 때의 처리.

## 5. 보고서 형식 (`SKILL_REVIEW_<검수자>_V3_FIX2.md`)
```markdown
# v3 반영 확인 검수 2 보고서 — <검수자>
검수자 도구·모델: <화면에 보이는 그대로> / 검수 날짜: <YYYY-MM-DD> / 검수 커밋: <git rev-parse HEAD>
## 요약
- 판정: 파일럿 진행 가능 / 조건부 / 재작업 필요
- 실행 결과(테스트 수, git status, 불변 확인, 흐름 재현 — 실행 못한 항목은 "실행 못함"과 이유)
## 직전 지적 해소 확인
| 지적 | 판정(해결/부분/미해결) | 근거 |
## 좁힌 기준의 부작용
| # | 판정 | 근거 |
## 새 발견 사항
| # | 심각도(Critical/Important/Minor) | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
```
