# v3 반영 확인 검수 2 보고서 — GEMINI
검수자 도구·모델: Antigravity (Google DeepMind, 환경 내 정확한 모델 버전 문자열 미표시) / 검수 날짜: 2026-12-01 / 검수 커밋: 68a93609e0cd4dffb067155daef827232a5f9b8b (코드 커밋 `18499ed`, 요청서 커밋 `68a9360`)

## 요약
- **판정: 조건부** (Critical 0건, 직전 지적 3건 전부 해소, 52개 테스트·불변 확인·0~6단계 흐름 통과. 다만 요청서 3.2절이 점검을 요청한 `<br>` 분할 긴 원문에서 `ventilation-box-v3` 사양표 주석이 `MISSING_REQUIRED` 오탐되는 회귀(`VF2-1`, Important)가 실측 재현됨. `render.py` 소규모 수정만으로 v3 패키지 변경 없이 해소 가능하므로 반영 후 파일럿 착수 권장)
- **실행 결과**:
  - 불변 확인(`git diff --stat 2542b0d..HEAD -- detail-page-auto skills/detail-page-design/comparison skills/detail-page-design/portable skills/detail-page-design/references skills/detail-page-design/SKILL.md`): **완전히 비어 있음(0 변경)**.
  - 패키지 해시 확인: `hand-cream-v3`·`ventilation-box-v3`의 `MANIFEST.json` 파일 해시, `instructions_sha256`, `references_sha256` 모두 현재 파일과 일치.
  - 자동 테스트(`pytest tests -v -p no:cacheprovider`): **`52 passed` (217.26s, Chromium 159.0.8154.6)**, 테스트 후 `git status --porcelain=v1` 깨끗함.
    - 참고(환경 차이): 이 VM에 `detail-page-auto/.venv`가 없어 시스템 Python 3.12 + 사전 설치된 Playwright 1.65.2·Pillow 13.0.0·Chromium 159.0.8154.6 및 `/opt/pipx/venvs/pytest`로 실행함.
  - 흐름 재현(`comparison/README.md` 0~6단계, 임시 폴더 `--config`·`--runs`·`--packages` 지정): **`ventilation-box-v3` 기준 전 단계 통과 (`FLOW_V3_FIX2_OK: True`)**, 커밋 파일 무변경.
  - TOML 확인: `.gemini/commands/review/skill-v3-fix2.toml` 포함 5개 TOML 파일 모두 `tomllib` 파싱 통과.
  - **실행 못함**:
    - `file://` 차단 관리형 Chromium 환경 실행: 이 VM은 일반 Chromium 환경이라 루프백 서버 테스트로만 확인.
    - 실제 Gemini CLI 실행(`/review:skill-v3-fix2 GEMINI`): 이 VM에 `gemini` CLI 미설치로 TOML 문법만 확인.

## 직전 지적 해소 확인
| 지적 | 판정 | 근거 |
|---|---|---|
| CODEX #1 | **해결** (단 `<br>` 부작용 `VF2-1` 확인) | `render.py` `consume_counts`·`crosses_gap` 도입으로 별도 셀(`<td>상품</td><td>구성</td>`)과 인라인 분할(`<td>상품 <em>구성</em></td>`) 모두 `MISSING_REQUIRED` 0건 확인(`test_separate_cells_are_not_taken_by_a_longer_value` 통과). 다만 `<br>`로 나뉜 긴 필수 문구가 앞줄의 짧은 필수 키와 겹치면 1차 패스에서 빼앗기는 회귀 발생(`VF2-1`). |
| GEMINI VF-1, CODEX #2 | **해결** | `render.py` `claim_candidates`가 요소당 1회 NFC 정규화 위치 사상으로 검사해 승인 원문 누출 0건, 미승인 구간 중복 0건, 점 없는 `No 1` 검출 모두 확인(`test_claim_candidates_come_only_from_added_characters` 및 NFD·줄바꿈·대소문자·`%` 추가 실측 통과). |
| GEMINI VF-2, CODEX #3 | **해결** | `render.py` `glued`가 `max(1.5, 0.06 * min(size))` 기준을 적용해 `4px·26px`, `16px·64px` 배지 모두 `ADDED_NUMBER` 0건, 맞닿은 `<span>1</span><span>3개</span>`는 `ADDED_NUMBER` 검출 확인(`test_order_badges_with_a_small_gap_are_separate` 등 통과). |

## 좁힌 기준의 부작용
| # | 점검 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | `glued` 맞닿음 기준(≤ max(1.5px, min×0.06)) 우회 여부 | **부분 통과 (경미한 우회 `VF2-2`)** | `letter-spacing: 4px`, `display: inline-block`, 크기 혼합(`26px`+`40px`), `<br>` 직후 `1`+`3개` 모두 `ADDED_NUMBER`로 정상 차단됨. 반면 음수 여백(`<span style="margin-right:-4px">1</span><span>3개</span>`)은 `-2 <= gap` 하한 때문에 `glued == False`로 빠져 미검출(`VF2-2`). (`margin-right: 2px`도 미검출이나 4px 배지 오탐 방지와의 경계 트레이드오프.) |
| 2 | `consume_counts` 두 단계 계산의 `<br>`·주석 부작용 | **부작용 확인 (`VF2-1`)** | `<em>` 인라인 분할(같은 줄 및 자동 줄바꿈 포함)과 `hand-cream-v3`의 `튜브형,<br>똑딱 뚜껑`은 정상 통과함. 그러나 `ventilation-box-v3` 사양표 주석 안에 `<br>`을 넣으면(`<p>가상 사양이며<br>실제 제품의 전기·설치 지침으로 사용할 수 없습니다.</p>`) 1차 패스(`across=False`)에서 짧은 키 `가상 사양`이 주석 앞 4글자를 선점해 **정상 페이지에서 주석이 `MISSING_REQUIRED` 오탐**되고, 공통 값 `가상 사양`을 뺀 페이지에서도 `가상 사양` 누락이 가려짐. |
| 3 | `claim_candidates` 정규화 위치 사상(공백·줄바꿈·NFC·대소문자·`%`) | **통과 (부작용 없음)** | NFD 분해 한글 + 줄바꿈 + 다중 공백 + 소문자(`no 1`, `kc`) + `100%` 혼합 문장(`가상 모듈형 환기함\n  최고  no 1  kc  100%  `) 실측 시 승인 원문은 완전히 제외되고 `최고`, `no 1`, `%`, `kc` 4건이 정확한 위치·분류·부정 여부로 검출됨. |

## 새 발견 사항
| # | 심각도 | 파일·함수 | 내용 | 재현 방법 | 수정 방향 |
|---|---|---|---|---|---|
| VF2-1 | Important | `scripts/render.py` (`COLLECT_JS`, `consume_counts`, `crosses_gap`) | `consume_counts`가 1차 패스(`crosses_gap == False`)에서 `glued` 기반 틈만 검사해, 같은 `<p>`/`<td>` 안의 `<br>` 줄바꿈을 "서로 다른 셀 틈(`across=True`)"으로 취급함. `ventilation-box-v3`에서 `portable-v1.1`이 허용한 `<br>`을 사양표 주석에 쓰면(`<p>가상 사양이며<br>실제 제품의 전기·설치 지침으로 사용할 수 없습니다.</p>`) 1차 패스에서 짧은 필수 키 `가상 사양`이 주석 앞부분 4글자를 먼저 소비해 버려, ① 정상 페이지에서도 주석이 `MISSING_REQUIRED`(0번)로 오탐되고 ② 공통 값 `가상 사양`이 빠진 경우 `가상 사양` 누락을 놓침. | `ventilation-box-v3` `spec-1`에 정상 공통 값(`가상 사양`)과 `<p>가상 사양이며<br>실제 제품의 전기·설치 지침으로 사용할 수 없습니다.</p>`를 넣어 `render.run()` 실행 → `MISSING_REQUIRED: 사양표 주석이(가) 구간 spec-1에 1번 있어야 하는데 0번입니다` 발생. | `COLLECT_JS`에서 각 텍스트 노드가 속한 블록/셀 컨테이너(예: 가장 가까운 `td,th,li,p,dt,dd,blockquote,h1~h6,div,section`의 일련번호 `block`)를 함께 수집하고, `consume_counts`의 1차/2차 패스는 시각적 `glued` 대신 **같은 블록/셀 안 여부(`prev.block == cur.block`)**로 구분(`<td>상품</td><td>구성</td>`은 다른 블록이라 2차, `<p>가상 사양이며<br>...</p>`는 같은 블록이라 1차에서 주석이 먼저 소비). |
| VF2-2 | Minor | `scripts/render.py` (`glued`) | `glued`의 `-2 <= gap` 하한 때문에 음수 여백(`<span style="margin-right:-4px">1</span><span>3개</span>`)으로 숫자를 바짝 붙이거나 겹쳐 쓴 변조가 `glued == False`로 판정돼 `ADDED_NUMBER`를 우회함. | `ventilation-box-v3` `stats-1`의 `<p>3개</p>`를 `<p><span style="margin-right:-4px">1</span><span>3개</span></p>`로 치환 후 `render.run()` 실행 → `stats-1` 오류 0건. | `glued`의 음수 하한을 `-2` 대신 글자 크기 비례(예: `-0.5 * min(size)`)로 완화해 같은 줄에서 겹치거나 음수 여백으로 붙은 조각도 `glued == True`로 판정. |

> **알려진 한계·보류 사항 확인**: `REVIEW_REQUEST_SKILL_V3_FIX2.md` 4절의 한계(`-3개` 음수 기호, 짧은 원문 값 장식 반복, 사진 위 덮개·변형, 사진·그라데이션 위 대비, 운영자 자기 신고, `SPEC_ROW_LINK` 경고)와 보류 항목(피드백 30건 배분, 상품별 보고서 표, 다중 완성 HTML 처리)은 위 새 발견 사항에 포함하지 않았습니다.

## 실험 조건 변경 제안 (사용자 결정 사항, 발견 사항과 분리)
| # | 대상 | 제안 | 이유 |
|---|---|---|---|
| — | (없음) | 추가 실험 조건 변경 제안 없음 | `VF2-1`·`VF2-2` 모두 고정 패키지 v3·지시문·비교 도구를 바꾸지 않고 `scripts/render.py`만 수정해 해소 가능. |
