# 입력 형식

detail-page-auto 앱의 문서 형식(`schema_version` 1.0/1.1)이다. 작업 폴더의 `draft.json`, 내보내기 ZIP의 `input.json`이 이 형식이다. 사진 경로는 이 JSON 파일이 있는 폴더 기준 상대 경로다.

```json
{
  "schema_version": "1.1",
  "product": {"name": "상품명", "category": "범주", "price": "가격 또는 판매 상태(없을 수 있음)", "brand_color": "#35655b"},
  "sections": [ {"id": "hero-1", "type": "hero", ...}, ... ]
}
```

## 섹션 종류와 꼭 보여 줄 것

| type | 필드 | 디자인 메모 |
|---|---|---|
| `hero` | `headline`, `subcopy`?, `image` | 정확히 1개. 상품명(`product.name`)과 가격(`product.price`가 있으면)도 첫 화면이나 상품 정보에 반드시 보여 준다. |
| `stats` | `items[]`: `value`, `label` | 핵심 수치 1~4개. `value`를 크게. 값 끝 괄호 설명은 줄바꿈해도 되지만 글자를 빼지 않는다. |
| `pain` | `title`, `items[]`(문장) | 고객 고민. |
| `solution` | `title`, `body`, `image`? | 고민에 대한 답. 페이지의 "큰 순간" 후보. |
| `image` | `image`, `staged`? | 단독 사진. `staged: true`면 사진 아래에 **"연출 이미지입니다"**를 반드시 표시. |
| `features` | `items[]`: `title`, `desc`, `image`? | 상품 특징. |
| `structure` | `items[]`: `name`, `desc`, `image`? | 구조·구성. 도면 사진이 있으면 함께. |
| `targets` | `items[]`, `groups[]`?(`name`: 업종/용도/대상, `items[]`) | `groups`가 있으면 그룹별로 나눠 보여 주고, 그룹 이름(업종·용도·대상)을 라벨로 쓴다. |
| `gallery` | `items[]`: `image`, `alt`?, `staged`? | 사진 모음. `staged` 사진마다 "연출 이미지입니다" 표시. `alt`는 `<img alt>`에 넣는다(화면 캡션은 선택, 보이면 원문 그대로). |
| `how_to` | `steps[]`: `title`, `desc` | 사용 순서. 순서 번호를 붙인다. |
| `cases` | `items[]`: `name`, `desc` | 적용 사례(순서가 아님). 단계처럼 번호·화살표로 잇지 않는다. |
| `review` | `items[]`: `text`, `rating`(1~5), `source` | 실제 후기. `source`를 반드시 함께 보여 준다. 별점은 ★ 기호로 `rating`만큼 표시할 수 있다(숫자 점수는 쓰지 않는다). |
| `spec` | `rows[][2]` 또는 `spec_table`(`columns`, `rows`, `notes`) | 사양표. 모든 칸과 주석을 빠짐없이. 모든 행이 같은 값인 열은 "공통 사양"으로 한 번만 보여 줘도 된다. |
| `faq` | `items[]`: `q`, `a` | |
| `notice` | `body` | 구매·배송·교환 안내. 맨 끝, 읽기 쉬운 크기로. 생략 불가. |

`id`, `type`, `image`, `fact_ids`, `permission_confirmed`, `brand_color`, `schema_version`은 화면에 쓰는 글자가 아니다.

## 앱 밖에서 시작할 때
사용자가 상품 정보를 채팅으로 줬다면 위 구조의 `input.json`을 만들어 저장하고 사용자에게 보여 준다. 사용자가 준 문장만 넣고, 비어 있는 섹션은 만들지 않는다(문구를 지어내지 않는다). 섹션은 `hero` 하나만 필수다.
