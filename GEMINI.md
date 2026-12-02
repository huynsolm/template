# Gemini CLI 안내

이 저장소에서 작업할 때는 먼저 `AGENTS.md`를 읽고 그 규칙을 따른다(유료 AI API 금지, 채팅 사이트 자동 조작·크롤링 금지, 실제 상품·거래처 자료 커밋 금지, 테스트가 커밋된 파일을 바꾸지 않음 등). 이 파일과 `AGENTS.md`가 다르면 `AGENTS.md`를 따른다.

## 상세페이지 디자인
- 스킬 본문: `skills/detail-page-design/SKILL.md` (참고 기준은 같은 폴더의 `references/`)
- 사용자 명령: `/detail-page:design <입력 JSON 경로> [요청]` — 승인된 문구와 사진으로 860px HTML을 디자인하고 `scripts/render.py`로 렌더링·검사한다.
- 스킬로 직접 쓰려면(실험 기능): Gemini CLI 설정에서 Agent Skills를 켜고 `gemini skills link skills/detail-page-design`. `/skills`로 목록을 확인한다.
- 입력 문구는 한 글자도 바꾸지 않는다. 문구 수정은 앱(`detail-page-auto/`)에서 한다.

## 검수
- 공용 검수 요청서: `REVIEW_REQUEST_SKILL.md`
- 사용자 명령: `/review:skill <검수자 이름>` — 결과는 `SKILL_REVIEW_<검수자 이름>.md` 한 파일. 다른 검수자의 보고서는 읽지 않는다.
- 재검수(v3): `REVIEW_REQUEST_SKILL_V3.md`, 사용자 명령 `/review:skill-v3 <검수자 이름>` — 결과는 `SKILL_REVIEW_<검수자 이름>_V3.md`.
- v3 반영 확인: `REVIEW_REQUEST_SKILL_V3_FIX.md`, 사용자 명령 `/review:skill-v3-fix <검수자 이름>` — 결과는 `SKILL_REVIEW_<검수자 이름>_V3_FIX.md`.
- v3 반영 확인 2: `REVIEW_REQUEST_SKILL_V3_FIX2.md`, 사용자 명령 `/review:skill-v3-fix2 <검수자 이름>` — 결과는 `SKILL_REVIEW_<검수자 이름>_V3_FIX2.md`.
- 확인 검수 5: `REVIEW_REQUEST_SKILL_V3_FIX5.md`, 사용자 명령 `/review:skill-v3-fix5 <검수자 이름>` — 결과는 `SKILL_REVIEW_<검수자 이름>_V3_FIX5.md`.

## 서비스 비교 실험
- Gemini는 비교 실험의 참가 서비스다. 실험 중(A 트랙)에는 이 저장소 설정이 아니라 `skills/detail-page-design/comparison/packages/*/PROMPT.md`를 Gemini 웹 새 대화에 그대로 보낸다. 절차: `skills/detail-page-design/comparison/README.md`.
