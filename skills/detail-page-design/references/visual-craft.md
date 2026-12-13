# 탈-AI · 한국 상세페이지 그래픽 연출 가이드 (`visual-craft`)

AI가 만든 상세페이지가 "단순하고 AI스럽다"고 느껴지는 이유는 거의 항상 같다. **① 모든 섹션이 똑같은 흰 바탕 + 둥근 회색 카드 반복**, **② 사진과 글이 따로 놀며 레이어(겹침·경계 걸침·프레임)가 없음**, **③ 제목과 본문의 크기·굵기·자간 대비가 약함**, **④ 고민→해결→증거로 이어지는 감정·시선 리듬이 평평함**.

이 문서는 한국 스마트스토어·쿠팡·올리브영·와디즈·무신사·B2B 카탈로그의 실제 상세페이지 감각을 **외부 이미지·유료 API·외부 폰트 없이** 순수 HTML·CSS·글자 없는 인라인 SVG로 구현하는 구체적인 연출법이다. 모든 기법은 `scripts/render.py`의 0-오류 기준과 호환된다.

---

## 1. AI-Slop 자가 진단 (이 6가지를 피한다)

| AI스러운 실패 패턴 | 진짜 한국 상세페이지 연출 |
|---|---|
| 모든 섹션이 `#FFFFFF` + `border-radius:16px` + 흐릿한 그림자 카드 | 바탕을 `--bg-dark` / `--bg-tint` / `--bg-base` / `--bg-alt`로 3~5회 전환하고, 카드 대신 **1px 에디토리얼 룰선·비대칭 벤토·풀블리드 컷·좌측 액센트 바**를 섞는다 |
| 모든 텍스트가 가운데 정렬 블로그처럼 세로 나열 | 히어로·선언은 중앙 또는 비대칭 분할, 특징·사양·FAQ는 **좌측 정렬 + 2열 구조**로 시선 축을 고정한다 |
| 평범한 단색 박스 배경 | `--texture` CSS 패턴(미세 모눈·도트 그리드·라디얼 스포트라이트·이중 룰선)으로 인쇄물·스튜디오 질감을 더한다 |
| 사진이 그냥 `<img style="width:100%">` 사각형으로 툭 놓임 | **아치형 프레임**, **딥 컬러 경계 걸침(overlap)**, **이중 1px 에디토리얼 액자**, **엇갈린 2열 화보(staggered)**, **비대칭 크롭(전체 vs 부분 확대)**으로 연출한다 |
| `pain`과 `solution`이 같은 밝기·같은 카드 모양 | `pain`은 어둡거나 차분한 톤 + 말풍선/체크리스트로 긴장을 쌓고, **하향 꺾쇠·사선 전환** 뒤 `solution`에서 밝거나 깊은 브랜드 면으로 확 뒤집는다 |
| 제목 36px, 본문 24px처럼 밋밋한 크기 차이 | 히어로 `68~84px` / 핵심 숫자 `60~92px` / 섹션 제목 `44~54px` / 본문 `26~28px` / 라벨 `22px`로 **2.5배 이상 크기 대비**를 만든다 |

---

## 2. 바로 쓰는 8가지 한국 상세페이지 그래픽 기법

> 아래 CSS는 모두 `scripts/design_system.py --tokens css`가 생성하는 `:root` 변수와 맞물려 동작한다.

### 기법 A. 매거진·카탈로그 마스트헤드 헤더 (Hero 상단)
첫 화면 맨 위에 1px 상하선으로 구획된 얇은 마스트헤드 띠를 두면 "웹페이지"가 아니라 "잡지 표지 / 브랜드 카탈로그"처럼 보인다.
```css
.masthead {
  display: flex; justify-content: space-between; align-items: center;
  padding: 20px var(--sec-pad-x); border-bottom: 1px solid var(--border);
  font-size: 22px; letter-spacing: .12em; text-transform: uppercase;
}
```
- 왼쪽엔 짧은 라벨(`EDITORIAL`, `PRODUCT SPEC` 등) 또는 범주(`product.category`), 오른쪽엔 상품명·가격을 배치한다(라벨은 원문과 별도 `<span>`).

### 기법 B. 딥 컬러 경계 걸침 히어로 (Overlap Hero)
위쪽 절반을 `--bg-dark`(또는 `--brand-surface`)로 깔고, 제품 사진 프레임이 어두운 면과 아래 밝은 면의 경계를 가로지르게 배치하면 즉시 입체적인 커머스 히어로가 된다.
```css
.hero-overlap {
  background: linear-gradient(180deg, var(--bg-dark) 0 62%, var(--bg-base) 62% 100%);
  padding: 64px var(--sec-pad-x) 72px;
}
.hero-photo-stage {
  margin-top: 40px; border-radius: var(--radius-photo); overflow: hidden;
  box-shadow: 0 28px 60px rgba(0, 0, 0, .22); background: var(--bg-base);
}
```

### 기법 C. 순수 CSS 표면 질감 (외부 이미지 없이 깊이 부여)
스타일별 `background-image: var(--texture)`에 `background-size`를 조합한다.
- **블루프린트 모눈** (`b2b-swiss-blueprint`): `background-size: 28px 28px;`
- **클리니컬 도트 그리드** (`clinical-trust-lab`, `apple-clean-tech`): `background-size: 22px 22px;`
- **팝 하프톤 닷** (`pop-commerce-poster`): `background-size: 16px 16px;`
- **다크 스포트라이트 / 웜 글로우** (`dark-pro-flagship`, `oliveyoung-editorial`): `background-size: 100% 100%;`

### 기법 D. `pain` → `solution` 극적 전환 브릿지
고민 섹션 바닥 중앙에 CSS 삼각형(또는 글자 없는 인라인 SVG 하향 화살표)을 걸치거나 사선 `clip-path`로 화면을 가른다.
```css
.bridge-arrow {
  width: 0; height: 0; margin: 0 auto;
  border-left: 28px solid transparent; border-right: 28px solid transparent;
  border-top: 24px solid var(--bg-dark);
}
```
- 주의: `clip-path`를 쓸 때는 글자 영역이 잘리지 않도록 섹션 상하 패딩을 `48px` 이상 넉넉히 확보한다(`CLIPPED_TEXT` 방지).

### 기법 E. 아치·이중 1px·하드 오프셋 사진 프레임 (스타일별 차별화)
같은 제품 사진이라도 프레임 문법이 달라지면 페이지 인상이 완전히 바뀐다.
- **뷰티·보태니컬 아치 프레임**: `border-radius: 360px 360px 16px 16px; overflow: hidden;`
- **럭셔리·레트로 이중 액자**: 바깥 `padding: 12px; border: 1px solid var(--border);` + 안쪽 `border: 1px solid var(--border-strong);`
- **팝 커머스 네오브루탈 프레임**: `border: 2.5px solid var(--ink); box-shadow: 6px 6px 0 var(--ink); border-radius: 14px;`
- **무신사·스위스 직각 풀블리드**: `border-radius: 0; border: 1px solid var(--border);`

### 기법 F. 비대칭 벤토 그리드 & 스태거드 2열 화보
- **벤토(Bento) 2+1 / 1+2**: `display: grid; grid-template-columns: 1.25fr 1fr; gap: 20px;`에서 첫 번째 타일을 `grid-column: 1 / -1` 또는 `background: var(--bg-dark); color: var(--ink-on-dark);`로 강조해 시선의 닻을 만든다.
- **스태거드(Staggered) 2열 갤러리**: 2열 그리드의 짝수 카드에 `margin-top: 48px;`을 주어 매거진 화보 리듬을 만든다.

### 기법 G. 한국어 타이포그래피 완성도 (860px → 390px 모바일 가독성)
- 대형 한글 제목(`48~84px`): `letter-spacing: -0.03em; line-height: 1.22; word-break: keep-all;`
- 본문(`26~28px`): `line-height: 1.68; word-break: keep-all; overflow-wrap: anywhere; max-width: 720px;`
- 숫자(`stats`, 사양표): `font-variant-numeric: tabular-nums; letter-spacing: -0.02em;`
- 문장 내 핵심 키워드 강조: 원문은 그대로 두고 일부만 `<em class="hl">`로 형광펜 밑줄(`box-shadow: inset 0 -10px 0 rgba(...)`) 또는 `--brand-text` 색상 강조.

### 기법 H. 글자 없는 인라인 SVG 그래픽 (아이콘·지시선·따옴표)
이모지 대신 깔끔한 인라인 `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true">`를 사용한다.
- 체크 아이콘, 하향 전환 화살표, 대형 따옴표 장식, 도면 콜아웃 연결선(선+원점만 SVG, 번호 `01`은 HTML `<span>`으로 여백에 배치).
- **금지**: SVG 내부에 `<text>`, `<title>`, `<desc>`를 절대 넣지 않는다(`SVG_TEXT` 오류 발생).

---

## 3. `render.py` 0-오류 보장 안전선

그래픽 연출을 풍부하게 하더라도 아래 6개 경계는 반드시 지킨다.
1. **원문 불변**: 승인 JSON 문자열은 한 글자도 바꾸거나 줄이지 않는다. 라벨(`POINT`, `SPEC`)·순서 번호(`01`~`20`, `STEP 01`)는 원문과 반드시 **별도 요소(`<span>` 등)**로 분리하고, 숫자 원문(`320 mm`, `3개`) 옆에 순서 번호를 둘 때는 `gap: 8px` 이상 또는 줄바꿈·공백으로 확실히 띄운다.
2. **배경 장식 숫자**: 큰 장식 번호를 쓸 때도 바탕 대비 `3:1` 이상을 지키고, 본문 수치와 겹쳐 읽히지 않게 배치한다. 아주 옅은 워터마크 효과는 숫자 대신 **기하학 도형(원·선·모눈)**으로 만든다.
3. **사진 원본 색 유지**: 제품 `<img>`나 감싼 부모에 `filter`(단독 `drop-shadow` 제외)·`mix-blend-mode`·반투명 색 덮개를 절대 쓰지 않는다. 크기 지정 시 `object-fit: cover` 또는 `contain`으로 비율을 지킨다.
4. **글자 대비 AA**: 일반 본문 `4.5:1` 이상, 큰 글자(`≥48px` 또는 `≥32px` 700+) `3:1` 이상. `design_system.py`가 생성한 `--brand-text`, `--ink-muted`, `--bg-dark`, `--accent-on-dark` 토큰을 쓰면 자동으로 충족된다.
5. **최소 크기 & 잘림 방지**: 모든 텍스트 `22px` 이상. `overflow: hidden` 박스 안에 글자를 가두지 않는다(`CLIPPED_TEXT` 방지).
6. **오프라인 & 무스크립트**: 외부 URL(`http`, `https`, `//`, `@import`), `<script>`, CSS `content: "문자"`, 이모지 금지.
