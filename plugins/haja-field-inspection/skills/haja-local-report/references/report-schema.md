# report.json 칸

AI가 채우는 칸은 아래뿐이다. 좌표·글꼴·색은 스크립트가 정한다.

| 칸 | 필수 | 설명 |
|---|---|---|
| site_name | 예 | 현장명 |
| inspection_date | 예 | YYYY-MM-DD |
| inspector | | 기본 `건축기술팀` |
| scope | | 표지 발표자 노트에 기록 |
| draft | | 기본 true. 표지에 `직원 검토 전 초안` 표시 |
| items[].item_id | 예 | `001` 형식, 중복 금지 |
| items[].mode | 예 | direct_criteria / partial_criteria / no_direct_match / search_unavailable / record_only |
| items[].title | 예 | 슬라이드 제목. 원본 메모의 위치·부재·쟁점 유지 |
| items[].subtitle | | 위치 · 부위 |
| items[].observation | 예 | 원본 메모(점검내용·현황내용) |
| items[].photos | | report.json 기준 상대경로, 항목당 최대 4장, 항목 간 중복 금지 |
| items[].layout_id | | 비우면 스크립트가 mode·사진 수로 고른다 |
| items[].sources | direct·partial | 근거문서 표시 `문서명 · p.N` 최대 3개 |
| items[].criteria.rows[] | direct | `{label, value}` 1~6개. value는 원문 문장 그대로 |
| items[].criteria.recommendation[] | partial | `{label, text}` 최대 3개. 확인된 범위/미확인 범위 |
| items[].criteria.summary | | no_direct_match 사유. 슬라이드에는 안 나오고 발표자 노트에만 남는다(서버와 같음) |
| items[].citations[] | direct·partial | `{evidence_id, document, page, quote}`. quote는 검색 원문 그대로. 선택 칸 `source_content_sha256`(응답 값 그대로) |

## evidence.json (`--evidence`)

하자예방지원점검 MCP의 `search_field_inspection_evidence`·`get_field_inspection_evidence` 응답(structuredContent)을 그대로 저장한 파일이다. 여러 응답이면(잘린 원문을 `continuation`으로 이어 읽은 페이지 포함) 부른 순서대로 JSON 배열로 묶는다. 같은 `evidence_id`가 검색 미리보기(잘림)와 상세조회(완전)에 함께 있으면 스크립트가 완전한 원문을 쓴다. 스크립트가 `evidence_id`별 원문(`text`·`source_span`·`source_spans[].text`), `source_content_sha256`, `source_complete`, `text_truncated`, `source_text_kind`, `source_title`, `source_page`를 찾아 아래를 대조한다. 하나라도 틀리면 PPT를 만들지 않고 종료 코드 3으로 끝난다.

- 인용 ID가 응답에 있는가, 원문 sha256이 응답의 `source_content_sha256`과 같은가
- direct 근거가 잘리지 않은 현행 원문인가(summary/label 금지)
- quote가 원문에 글자 그대로 있는가(공백만 정규화), 문서명·쪽이 응답과 같은가
- 기준행·권장문의 수치·단위가 인용 원문에 있는가, 원문 단위를 빼지 않았는가(서버 `presentation-plan-validator`와 같은 규칙)

## 예시

```json
{
  "site_name": "시험현장(가상) 푸르지오",
  "inspection_date": "2026-12-12",
  "inspector": "건축기술팀",
  "scope": "목업세대 및 현장 전반 (가짜 사진 시험)",
  "draft": true,
  "items": [
    {
      "item_id": "001",
      "mode": "direct_criteria",
      "title": "욕실 바닥 배수구 주변 물고임 · 구배 불량",
      "subtitle": "세대 욕실 · 바닥 타일",
      "observation": "욕실 바닥 배수구 주변 물고임 발생, 바닥 타일 구배가 배수구 방향으로 형성되지 않음",
      "photos": [
        "photos/photo01.jpg",
        "photos/photo02.jpg"
      ],
      "sources": [
        "공동주택시공매뉴얼 07-1 타일공사 · p.18"
      ],
      "criteria": {
        "rows": [
          {
            "label": "욕실 바닥 구배",
            "value": "욕실바닥의 구배는 1/100기준(1m에 1㎝ 구배)으로 발코니는 1/150으로 한다."
          },
          {
            "label": "역구배 주의 부위",
            "value": "바닥 모르타르 작업 시 욕실은 배수 트렌치 및 육가 근처, 발코니는 바닥 재료분리대(일명 꼼꼬미) 부위에서 역구배가 발생이 많으므로 특별히 주의한다."
          }
        ]
      },
      "citations": [
        {
          "evidence_id": "evidence:text:63637b644df41c6b7cefd362",
          "document": "공동주택시공매뉴얼 07-1 타일공사",
          "page": 18,
          "quote": "욕실바닥의 구배는 1/100기준(1m에 1㎝ 구배)으로 발코니는 1/150으로 한다."
        },
        {
          "evidence_id": "evidence:text:63637b644df41c6b7cefd362",
          "document": "공동주택시공매뉴얼 07-1 타일공사",
          "page": 18,
          "quote": "바닥 모르타르 작업 시 욕실은 배수 트렌치 및 육가 근처, 발코니는 바닥 재료분리대(일명 꼼꼬미) 부위에서 역구배가 발생이 많으므로 특별히 주의한다."
        }
      ]
    },
    {
      "item_id": "003",
      "mode": "partial_criteria",
      "title": "발코니 벽체 방수층 치켜올림 높이 약 100mm",
      "subtitle": "세대 발코니 · 벽체 하부 방수",
      "observation": "발코니 벽체 방수층 치켜올림 높이 약 100mm로 확인됨",
      "photos": [
        "photos/photo04.jpg"
      ],
      "sources": [
        "공동주택시공매뉴얼 04-1 실내방수 · p.10"
      ],
      "criteria": {
        "recommendation": [
          {
            "label": "확인된 범위",
            "text": "치켜올림 부위에는 미리 방수 시멘트 페이스트를 바르고, 그 위를 100㎜ 이상의 겹침을 두고 평면부와 치켜올림부를 바른다."
          },
          {
            "label": "미확인 범위",
            "text": "치켜올림 높이 자체의 기준은 이번 검색 원문에서 확인되지 않았습니다. 담당자 확인이 필요합니다."
          }
        ]
      },
      "citations": [
        {
          "evidence_id": "evidence:text:07515c2f2f65c8ebb18314d1",
          "document": "공동주택시공매뉴얼 04-1 실내방수",
          "page": 10,
          "quote": "치켜올림 부위에는 미리 방수 시멘트 페이스트를 바르고, 그 위를 100㎜ 이상의 겹침을 두고 평면부와 치켜올림부를 바른다."
        }
      ]
    },
    {
      "item_id": "005",
      "mode": "record_only",
      "title": "현장 전경 · 공사 진행 현황",
      "subtitle": "현장전체",
      "observation": "현장 전경 공사 진행 현황",
      "photos": [
        "photos/photo06.jpg"
      ],
      "criteria": {},
      "citations": []
    }
  ]
}
```
