# 상세페이지 디자인 스타일 카탈로그 (12종)

`ui-ux-pro-max-skill`의 스타일 인텔리전스 구조를 한국 860px 상세페이지에 맞게 재설계한 **12종 선택형 디자인 스타일**이다. 같은 상품(`input.json`)이라도 `--style`만 바꾸면 팔레트·글꼴 조합·표면 질감·사진 프레임·섹션 배치 리듬이 완전히 다른 상세페이지로 전환된다.

> CLI 실행이 가능한 환경에서는 먼저 아래 명령으로 스타일 목록 확인 및 디자인 시스템·CSS 토큰을 자동 생성한다.
> ```bash
> python scripts/design_system.py --list-styles
> python scripts/design_system.py --input input.json                        # 상품 기반 자동 추천
> python scripts/design_system.py --input input.json --style musinsa-lookbook --variance 8 --density 4
> python scripts/design_system.py --input input.json --style b2b-swiss-blueprint --tokens css
> ```

---

## 스타일 12종 한눈에 보기

| `style_id` | 이름 | 핵심 무드·그래픽 문법 | 글꼴(제목 / 본문) | 추천 상품 |
|---|---|---|---|---|
| `oliveyoung-editorial` | **올리브영·뷰티 에디토리얼** | 웜 아이보리·블러시 틴트, 1px 룰선, 매거진 마스트헤드, 아치·소프트 라운드 사진 | Gowun Batang / Pretendard | 화장품, 핸드크림, 스킨케어, 향수 |
| `wadiz-story-impact` | **와디즈·스마트스토어 스토리 임팩트** | 딥 컬러 경계 걸침 히어로, 다크 고민→하향 꺾쇠→밝은 해결 반전, 임팩트 수치 띠 | Pretendard(+Black Han Sans) / Pretendard | 문제해결형 신제품, 생활용품, 펀딩 |
| `apple-clean-tech` | **하이엔드 테크 쇼케이스** | 순백+쿨 슬레이트 교차, 비대칭 벤토 타일, 초대형 `tabular-nums` 수치, 미세 도트 | Pretendard / Pretendard | 전자제품, IT 소품, 소형가전, 오디오 |
| `musinsa-lookbook` | **무신사·패션 룩북 매거진** | 0px 직각 에디토리얼 크롭, 비대칭 2단 화보, 스태거드 갤러리, 흑백+단일 액센트 | Gowun Batang / Pretendard | 패션, 가방, 잡화, 브랜드 굿즈 |
| `b2b-swiss-blueprint` | **스위스 인더스트리얼 카탈로그** | 블루프린트 모눈 배경, 1px 직각 격자, 도면 콜아웃, 다크 헤더 기술 사양표 | Pretendard / Pretendard | 환기함, 설비, 공구, 자재, B2B 부품 |
| `organic-botanical` | **내추럴 보태니컬·리빙** | 크림·오트·세이지 바탕, 상단 아치형 사진 틀, 넉넉한 여백, 부드러운 곡선 | Gowun Batang / Pretendard | 식품, 차·커피, 주방, 리빙, 친환경 |
| `pop-commerce-poster` | **팝 커머스 리테일 포스터** | 2.5px 진한 테두리 + `6px 6px 0` 하드 그림자, 사선 컬러 띠, 굵은 포스터 제목 | Black Han Sans(짧은 제목) / Pretendard | 간식, 반려동물, 문구, 시즌·MZ 리테일 |
| `luxury-atelier` | **프리미엄 럭셔리 아틀리에** | 딥 차콜 히어로 + 웜 스톤 전환, 이중 1px 헤어라인 액자, 극단적 여백 | Gowun Batang / Pretendard | 프리미엄 선물, 주얼리, 하이엔드 뷰티 |
| `clinical-trust-lab` | **더마·클리니컬 신뢰 랩** | 미세 랩 도트 그리드, 원형 인덱스 체크리스트, 정밀 비교표, 좌측 3px 액센트 바 | Pretendard / Pretendard | 더마 코스메틱, 위생, 건강, 안전·필터 |
| `retro-craft-heritage` | **레트로 크래프트·푸드 헤리티지** | 신문·잡지 이중 룰선(3px+1px), 따뜻한 크림 지면, 스탬프형 인덱스 배지 | Gowun Batang / Pretendard | 로스터리 커피, 베이커리, 수제·전통식품 |
| `bento-feature-showcase` | **모던 벤토 쇼케이스** | 2:1 / 1:2 비대칭 벤토 타일, 다크 강조 타일 1개 + 틴트 타일, 풀블리드 사진 휴식 | Pretendard / Pretendard | 다기능 가전, 올인원 키트, 스마트 리빙 |
| `dark-pro-flagship` | **다크 플래그십 프로** | 딥 옵시디언 스포트라이트 히어로 + 히어로 연장 다크 수치 띠 → 밝은 사양표 반전 | Pretendard / Pretendard | 프로 장비, 캠핑, 차량, 하이엔드 기어 |

---

## 디자인 다이얼 (스타일 세부 튜닝)

스타일을 고른 뒤에도 두 다이얼(`1~10`)로 페이지 성격과 밀도를 미세 조정할 수 있다.

| 다이얼 | 낮음 (`1~3`) | 중간 (`4~7`, 기본) | 높음 (`8~10`) |
|---|---|---|---|
| `--variance` (레이아웃 과감함) | 정돈·대칭·안정형 (미니멀 룰선) | 균형 커머스형 (강약 반전 2~3곳) | 비대칭·스태거드·오버랩·포스터형 |
| `--density` (정보 밀도) | 여백 중심 룩북 (`164px` 섹션 패딩) | 표준 상세페이지 (`136px` 섹션 패딩) | 정보 밀집 B2B 카탈로그 (`104px` 패딩) |

## 스타일 전환·혼합 예시
- 화장품을 더 과감한 화보처럼: `--style musinsa-lookbook --variance 8 --density 3`
- 화장품을 발랄한 SNS/팝 리테일처럼: `--style pop-commerce-poster --variance 9 --density 5`
- 환기함을 고급 프로 장비처럼: `--style dark-pro-flagship --variance 7 --density 6`
- 환기함을 와디즈 펀딩 스토리처럼: `--style wadiz-story-impact --variance 7 --density 5`
