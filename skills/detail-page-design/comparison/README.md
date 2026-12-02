# 비교 실험 실행 안내 (파일럿 pilot-1)

> 운영자용 단계별 체크리스트: `PILOT_CHECKLIST.md`

계획과 규칙은 `../COMPARISON_PLAN.md`에 있다. 명령은 저장소 루트에서 실행한다고 가정한다.

```bash
cd skills/detail-page-design/comparison
PY=../../../detail-page-auto/.venv/bin/python
```

## 0. 준비 (한 번)
1. 각 서비스에서 쓸 모델과 모드를 정하고 `pilot-config.json`의 `services.*.model`, `services.*.mode`에 **화면에 표시된 그대로** 적는다.
2. 모델을 고정한다. 이후에는 바꿀 수 없다(바꾸려면 새 pilot_id).
   ```bash
   $PY pilot.py lock
   ```
3. 각 서비스의 메모리·맞춤 지시(Custom instructions)를 가능하면 끈다. 끌 수 없으면 제출 때 `--memory on --memory-note "내용"`으로 적는다.

패키지(`packages/ventilation-box-v3`, `packages/hand-cream-v3`)는 이미 만들어 두었다. 고치지 않는다.

## 1. 1라운드 (칸마다 새 대화)
1. 서비스에서 **새 대화**를 연다.
2. `packages/<패키지>/PROMPT.md` 전체를 붙여넣고, `images/`의 사진을 `MANIFEST.json`의 `image_order` 순서로 첨부해 보낸다. 다른 말을 덧붙이지 않는다.
3. 답변 전체를 복사해 파일(예: `answer.md`)로 저장한다. 수정하지 않는다. 사용량 한도나 오류 화면이면 그 문구를 저장한다.
4. 제출한다.
   ```bash
   $PY submit.py --package hand-cream-v3 --service chatgpt --rep 1 --response answer.md \
     --model-shown "<화면 모델명>" --mode-shown "<화면 모드>" --new-conversation --memory off \
     --attachments-as-package --tools "<보인 도구, 없으면 생략>" --operator <이름>
   ```
   - 거부·사용량 한도·서비스 오류는 `--outcome refused|usage_limit|service_error`를 붙인다. HTML 없음·잘림은 자동으로 판정된다.
   - 사용량 한도·서비스 오류만 새 대화로 다시 시도할 수 있다(칸마다 최대 3회). HTML 없음·잘림·거부는 그대로 결과다. "계속"을 요청하지 않는다.
   - 대화를 열어 둔다(2라운드에서 이어 쓴다). 출력된 run_id를 대화 제목 등에 적어 두면 편하다.
5. 진행 현황: `$PY pilot.py status`

## 2. 검사
```bash
$PY check_run.py --all
```
각 시도에 `check/raw`, `check/fixed`(JPG, 390px 축소본, check-report.json)가 생긴다. 무결성 문제가 표시되면 원인을 확인한다(파일을 손으로 고치지 않는다).

여기서는 **검사 보고서와 JPG를 자세히 보지 않는다.** 표현 검토 후보 판정은 블라인드 평가가 끝난 뒤(5단계)에 한다. 평가자가 한 사람(운영자)이라 생성 화면과 오류 목록을 먼저 보면 블라인드 효과가 약해지기 때문이다.

## 3. 2라운드 (같은 대화에서 이어서)
1. 피드백을 만든다: `$PY feedback.py --run-id <run_id>`
2. 출력된 `feedback.md` 내용을 **그 실행의 1라운드 대화**에 그대로 보낸다.
3. 답변을 저장하고 제출한다.
   ```bash
   $PY submit.py --round 2 --run-id <run_id> --response answer2.md \
     --model-shown "<화면 모델명>" --mode-shown "<화면 모드>" --same-conversation --operator <이름>
   ```
   사용량 한도·서비스 오류면 같은 대화에서 같은 피드백으로 다시 시도한다(최대 3회).
4. `$PY check_run.py --all`

## 4. 블라인드 평가 (라운드마다 따로)
- 가능하면 마지막 생성과 평가 사이에 간격을 둔다(예: 다음 날). 채팅 화면에서 본 결과의 기억을 줄이기 위해서다.
```bash
$PY blind_sheet.py --round 1 --out blind/pilot-1-round-1
```
- `blind/pilot-1-round-1/index.html`을 브라우저로 열어 평가하고 `ratings-*.json`을 내려받는다.
- `blind/pilot-1-round-1-key.json`(대응표)은 평가가 끝날 때까지 열지 않는다.
- 2라운드 시트는 1라운드 평가를 마친 뒤 따로 만든다.
- 시트를 만들 때 검사 이후 바뀐 파일이 있는 실행은 빠지고 화면에 이유가 표시된다.

## 5. 표현 검토 후보 판정 (블라인드 평가를 저장한 뒤)
표현 검토 후보가 있으면 `check/fixed/check-report.json`의 `claim_candidates` 순서대로 판정해 같은 시도 폴더에 `claim-verdicts.json`을 만든다(판정값은 `claim` 또는 `not_claim`).
```json
{"verdicts": [{"index": 0, "verdict": "not_claim", "note": "부정 문장"}]}
```

## 6. 보고서
```bash
$PY report.py --ratings ratings-*.json --keys blind/*-key.json --out reports/pilot-1.md
```

## 테스트
```bash
cd .. && ../../detail-page-auto/.venv/bin/python -m pytest tests -q -p no:cacheprovider
```
실제 AI 서비스·네트워크를 호출하지 않는다.
