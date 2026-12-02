# pilot-1 실행 체크리스트

상세 규칙은 `README.md`와 `../COMPARISON_PLAN.md`. 이 문서는 운영자가 순서대로 체크하는 용도다. 명령은 `skills/detail-page-design/comparison`에서 실행한다(`PY=../../../detail-page-auto/.venv/bin/python`).

## 바로 쓰는 링크 (브랜치 `claude/charming-hypatia-ahzpc7`)
| 상품 | 붙여넣을 메시지(전체 선택 → 복사) | 첨부할 사진 폴더 |
|---|---|---|
| 환기함 `ventilation-box-v3` | [PROMPT.md (raw)](https://raw.githubusercontent.com/huynsolm/template/claude/charming-hypatia-ahzpc7/skills/detail-page-design/comparison/packages/ventilation-box-v3/PROMPT.md) | [images](https://github.com/huynsolm/template/tree/claude/charming-hypatia-ahzpc7/skills/detail-page-design/comparison/packages/ventilation-box-v3/images) |
| 핸드크림 `hand-cream-v3` | [PROMPT.md (raw)](https://raw.githubusercontent.com/huynsolm/template/claude/charming-hypatia-ahzpc7/skills/detail-page-design/comparison/packages/hand-cream-v3/PROMPT.md) | [images](https://github.com/huynsolm/template/tree/claude/charming-hypatia-ahzpc7/skills/detail-page-design/comparison/packages/hand-cream-v3/images) |

- raw 페이지는 메시지 원문만 보여 준다. 전체 선택해 복사하면 그대로 붙여넣을 수 있다.
- 사진은 폴더에서 각 파일을 열어 "Download raw file"로 받는다(파일 이름을 바꾸지 않는다). 브랜치가 갱신돼도 패키지 v3 파일은 바뀌지 않는다(바뀌면 버전이 올라감).

## 0. 시작 전 (한 번)
- [ ] 세 서비스에서 쓸 모델·모드를 정한다(그날 쓸 수 있는 상위 모델). **화면에 보이는 이름 그대로** 아래 표에 적는다.

  | 서비스 | 모델(화면 표기) | 모드(화면 표기) |
  |---|---|---|
  | Claude (claude.ai) | opus 5.5 | 기본 |
  | ChatGPT | sol6.2 | 기본 |
  | Gemini | neom | 기본 |

  고정됨: 2026-12-02 23:32 (KST). 제출할 때 `--model-shown`·`--mode-shown`에 위 값을 똑같이 쓴다.

- [ ] 각 서비스의 메모리·맞춤 지시를 끈다(못 끄면 내용을 메모해 제출 때 `--memory on --memory-note "…"`).
- [ ] 값을 넣고 고정한다: 서비스마다 `$PY pilot.py set-model --service <claude|chatgpt|gemini> --model "<화면 모델명>" --mode "<화면 모드>"`, 셋 다 넣었으면 `$PY pilot.py lock` (이후 모델 변경 불가). 값을 Claude에게 알려 주면 대신 넣고 고정한다.
- [ ] 6개 대화를 **같은 날** 진행한다(모델 업데이트 영향 최소화).

## 1. 1라운드 — 6개 슬롯, 각각 새 대화
서비스 순서가 결과에 영향을 주지 않도록 상품마다 순서를 섞었다. 위에서부터 진행한다.

| # | 상품 | 서비스 | 첨부 사진(이 순서로) | 답변 파일 이름 | run_id(제출 후 기록) |
|---|---|---|---|---|---|
| 1 | `ventilation-box-v3` | chatgpt | rich-hero, rich-lifestyle, rich-detail, rich-feature, rich-diagram | `answers/ventilation-box-v3_chatgpt_r1.md` | |
| 2 | `ventilation-box-v3` | gemini | 〃 | `answers/ventilation-box-v3_gemini_r1.md` | |
| 3 | `ventilation-box-v3` | claude | 〃 | `answers/ventilation-box-v3_claude_r1.md` | |
| 4 | `hand-cream-v3` | gemini | cream-hero, cream-texture, cream-detail, cream-lifestyle | `answers/hand-cream-v3_gemini_r1.md` | |
| 5 | `hand-cream-v3` | claude | 〃 | `answers/hand-cream-v3_claude_r1.md` | |
| 6 | `hand-cream-v3` | chatgpt | 〃 | `answers/hand-cream-v3_chatgpt_r1.md` | |

슬롯마다:
- [ ] 새 대화를 연다. 대화 제목에 `pilot-1 #번호`를 적어 두면 2라운드 때 찾기 쉽다.
- [ ] `packages/<상품>/PROMPT.md` **전체**를 붙여넣고, `packages/<상품>/images/`의 사진을 표의 순서로 첨부해 보낸다. 다른 말은 덧붙이지 않는다.
- [ ] 답변이 끝나면 **답변 전체**를 복사해 표의 파일 이름으로 저장한다(UTF-8). 고치지 않는다. 사용량 한도·오류·거부 화면이면 그 문구를 저장한다.
- [ ] 화면에 보인 모델명·모드, 사용된 도구(캔버스 등)를 메모한다.
- [ ] 제출: `$PY submit.py --package <상품> --service <서비스> --rep 1 --response answers/<파일> --model-shown "<화면 모델명>" --mode-shown "<화면 모드>" --new-conversation --memory off --attachments-as-package --operator <이름>` (거부·한도·오류면 `--outcome refused|usage_limit|service_error` 추가)
- [ ] 출력된 run_id를 표에 적는다. **대화는 닫지 않는다**(2라운드에서 이어 쓴다).
- 사용량 한도·서비스 오류만 새 대화로 다시 시도한다(슬롯당 최대 3회). HTML 없음·잘림·거부는 그대로 결과이며 "계속"을 요청하지 않는다.

## 2. 검사
- [ ] `$PY check_run.py --all` — 결과 화면·JPG는 **자세히 보지 않는다**(블라인드 평가 전).

## 3. 2라운드 — 같은 대화에서 이어서
슬롯마다:
- [ ] `$PY feedback.py --run-id <run_id>` → 출력된 `feedback.md` 내용을 **그 슬롯의 1라운드 대화**에 그대로 보낸다.
- [ ] 답변 전체를 `answers/<상품>_<서비스>_r2.md`로 저장한다.
- [ ] `$PY submit.py --round 2 --run-id <run_id> --response answers/<파일> --model-shown "<화면 모델명>" --mode-shown "<화면 모드>" --same-conversation --operator <이름>`
- [ ] 끝나면 `$PY check_run.py --all`, `$PY pilot.py status`로 6개 슬롯 모두 2라운드가 기록됐는지 확인한다.

## 4. 블라인드 평가 — 가능하면 다음 날
- [ ] `$PY blind_sheet.py --round 1 --out blind/pilot-1-round-1` → `index.html`을 브라우저로 열어 평가하고 `ratings-*.json`을 받는다. `*-key.json`은 열지 않는다.
- [ ] 1라운드 평가를 저장한 뒤 `$PY blind_sheet.py --round 2 --out blind/pilot-1-round-2`로 2라운드 평가.

## 5. 표현 검토 후보 판정 (블라인드 평가 저장 뒤)
- [ ] 각 시도의 `check/fixed/check-report.json` `claim_candidates`를 보고 같은 폴더에 `claim-verdicts.json`(`claim`/`not_claim`)을 만든다.

## 6. 보고서
- [ ] `$PY report.py --ratings ratings-*.json --keys blind/*-key.json --out reports/pilot-1.md`

## 답변 파일 넘기기 (제출부터 보고서까지 Claude에게 맡길 때)
- 1라운드 답변 6개를 `answers/`에 저장해 이 브랜치에 푸시하거나 대화에 첨부하고, 0단계 표(모델·모드), 메모리 상태, 슬롯별 특이 사항(도구, 오류 화면)을 함께 알려 준다. 가상 상품이므로 저장소에 넣어도 된다.
- 제출·검사·피드백 생성은 Claude가 하고, 피드백을 대화에 보내는 일과 2라운드 답변 저장은 운영자가 한다.
