# ChatGPT·Gemini에서 쓰기

Claude Skill을 쓸 수 없는 서비스에서 같은 방식으로 상세페이지를 디자인하는 방법이다. 지시문 원문은 `instructions.md`(버전 표시 포함)다.

## 일상 사용 (서비스별 설정)
- **ChatGPT**: 프로젝트를 만들고 `instructions.md` 전체를 프로젝트 지침에 붙여넣는다. `references/`의 `moods.md`, `section-patterns.md`, `design-principles.md`, `input-format.md`를 프로젝트 파일로 올린다. 더 풍부한 한국 상세페이지 연출과 12종 스타일 전환을 쓰려면 `design-styles.md`와 `visual-craft.md`도 함께 올린다.
- **Gemini**: Gem을 만들고 같은 지시문을 Gem 지침에, 같은 참고 파일들을 지식 파일로 올린다.
- **사용할 때**: 대화마다 `draft.json`(또는 `input.json`) 내용과 사진을 함께 올리고 "이 상품 상세페이지를 디자인해 줘"(또는 "무신사 룩북 스타일로 디자인해 줘", "팝 커머스 포스터 스타일로 다시 만들어 줘")라고 요청한다. 사진 파일 이름은 JSON의 `image` 값과 같아야 한다.
- **받은 결과**: HTML을 `page.html`로 JSON과 같은 폴더에 저장하고 검사·렌더링한다.

```bash
detail-page-auto/.venv/bin/python skills/detail-page-design/scripts/render.py 작업폴더/page.html --source 작업폴더/draft.json --out 작업폴더/design-out
```

검사 오류가 나오면 `check-report.json`의 오류 목록을 같은 대화에 붙여넣고 "이 오류만 고쳐 줘, 문구는 바꾸지 마"라고 요청한다.

## Gemini CLI (저장소를 받아 컴퓨터에서 실행)
코드 실행·렌더링·검사까지 Claude Code와 같은 흐름으로 쓸 수 있다.
- 저장소 루트에서 `gemini`를 실행하면 `GEMINI.md`와 사용자 명령(`.gemini/commands/`)을 읽는다.
- `/detail-page:design <입력 JSON 경로> [요청]` — `SKILL.md`를 불러와 디자인 → `render.py` 렌더링·검사 → JPG 확인·수정까지 진행한다.
- 스킬 기능(실험)을 켠 경우: `gemini skills link skills/detail-page-design` 후 `/skills`로 확인하면, 상세페이지 디자인 요청에 스킬이 자동으로 쓰인다(활성화 승인 필요).
- 렌더링에는 앱 가상환경(`detail-page-auto/.venv`)의 Python·Playwright가 필요하다.

## 서비스 비교 실험
비교 실험(A 트랙)에서는 프로젝트·Gem 지식 파일을 쓰지 않는다. `comparison/build_package.py`가 지시문·참고 기준·입력을 한 메시지(`PROMPT.md`)로 묶는다. 절차는 `COMPARISON_PLAN.md`와 `comparison/README.md`를 본다.
