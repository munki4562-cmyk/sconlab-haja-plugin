---
name: haja-local-report
description: 하자예방지원점검 보고서를 사진을 서버로 보내지 않고 이 대화의 AI 작업공간에서 만든다. 기준 검색은 하자예방지원점검 MCP에 메모 글만 보내고(photo_mode=text_only), 보고서는 서버와 같은 양식 계약(ppt_design_contract_v1)을 읽는 스크립트(fill_report.py)로 칸만 채운다. "하자예방 보고서", "점검 보고서", "로컬 보고서", "사진 안 보내고 보고서"라고 하면 쓴다.
---

# 하자예방지원점검 · 로컬 보고서

사진은 이 컴퓨터나 앱의 작업공간에서만 다룬다. 서버로 가는 것은 **메모 글**뿐이다.
보고서 모양(좌표·글꼴·색·사진 배치)은 `scripts/fill_report.py`가 서버 렌더러와 같은 계약 파일(`assets/ppt_design_contract_v1.json`, 저장소 `shared/`와 같은 파일)로 고정한다.
AI는 `report.json`의 칸만 채운다. PPT를 직접 그리거나 모양을 바꾸지 않는다(9월에 양식이 매번 달라진 원인).

## 순서

1. **접수**: 사진·메모를 받는 대로 항목 번호(001부터, 지운 번호 재사용 금지)·위치·원문 메모·사진 파일명만 적는다. 이때는 검색·판정·보고서 생성을 하지 않는다.
2. **점검 끝**이라고 하면 기준 검색. 메모 글만 보낸다. 사진·사진 경로·사진 설명은 보내지 않는다.
   - 하자예방지원점검 MCP `search_field_inspection_evidence`:
     ```json
     {"photo_mode":"text_only","inspection_items":[{"item_id":"001","observation":"원문 메모 그대로","location":"욕실","criteria_focus":"세면볼 접합부 코킹 시공 기준"}]}
     ```
     `photo_check_id`·`photos`는 넣지 않는다. 응답의 `photo_mode`가 `text_only`, `photos_received`가 0인지 본다.
   - **잘린 원문은 이어 읽는다.** 점검 쟁점에 쓸 만한 후보(문서명·쪽·`match_proof`로 판단) 가운데 `source_complete=false`, `excerpt_truncated=true`, `source_spans_truncated=true` 중 하나라도 있는 후보는 근거로 쓰기 전에 그 ID를 모아 `get_field_inspection_evidence`를 부른다(항목당 후보 최대 8개, 한 번에 모아서).
     ```json
     {"evidence_set_id":"최신 응답의 evidence_set_id","items":[{"item_id":"001","candidate_ids":["잘린 후보 ID", "…"]}]}
     ```
     응답에 `continuation`이 있으면 그 `arguments`를 고치지 말고 그대로 다시 불러 `continuation`이 없어질 때까지 이어 읽는다. 같은 검색은 반복하지 않는다.
   - 상세 응답에서 `source_complete=true`이고 span의 `text_truncated=false`인 원문이 완전한 원문이다. `unavailable_candidates`에 오른 후보, 이어 읽어도 잘린 후보는 근거로 쓰지 않는다. `text_ref_span_id`는 같은 후보의 그 span 글 전체와 같다는 뜻이다(잘림 아님).
   - 미리보기가 잘린 채로 "근거가 적다"고 끝내지 않는다. 잘린 후보를 다 이어 읽은 뒤에 근거 수를 정한다.
   - 후보가 없거나 모두 부적합한 항목만 `rescue_field_inspection_evidence`에 사진에서 본 위치·부재·공간관계를 **글로** 보낸다.
   - 검색·상세조회 응답(structuredContent)은 모두(이어 읽은 페이지 포함) 부른 순서대로 JSON 배열 하나에 담아 `evidence.json`으로 저장해 둔다(4단계 대조용). 같은 ID는 스크립트가 완전한 원문을 골라 쓴다.
   - MCP가 없으면 PRUGIO Ontology MCP `batch_search_prugio_candidates`(routing_mode `field_inspection_criteria`)에 q1=원문 메모, q2=중립 기준 쟁점으로 부른다.
3. **문안**: 항목마다 mode를 정한다.
   - `direct_criteria`: 점검 부위·쟁점을 직접 다루는 완전한 원문이 있을 때만. 기준행 값은 원문 문장 그대로 쓴다.
   - `partial_criteria`: 일부만 다룰 때. 확인된 범위와 미확인 범위를 나눠 쓴다.
   - `no_direct_match`: 직접 기준이 없을 때. 유사자료를 근거문서로 넣지 않는다.
   - `search_unavailable`: 검색이 실패했을 때. 기준 없음으로 단정하지 않는다.
   - `record_only`: 전경·공정 현황처럼 판정이 없는 메모. 기준·근거를 넣지 않는다.
   - `citations`에는 `evidence_id`, 문서명, 쪽, **원문 그대로의 quote**를 넣는다. 원문에 없는 수치·단위·조건을 만들지 않는다.
   - **근거를 고르는 범위**: 처음부터 완전했던 원문과 이어 읽어 완전해진 원문을 모두 본다.
     - `direct_criteria` 항목이면, 쟁점을 직접 다루는 문장을 다른 완전한 원문(같은 문서의 다른 쪽 포함)에서도 찾아 기준행으로 더한다.
     - 직접 기준이 없고 이어 읽은 원문이 쟁점 일부만 다루면 `partial_criteria`로 둔다. 그 문장을 그대로 "확인된 범위"에 옮기고, 남은 쟁점은 "미확인 범위"에 적는다.
     - 어느 쪽이든 원문 문장 그대로만 옮긴다. 줄이거나 바꿔 쓰거나 여러 문장을 합치지 않는다. 원문의 앞머리 기호(`-`, `1)`)만 뺄 수 있다.
     - 기준행은 최대 6개, 근거문서(`sources`)는 최대 3개다. 넘치면 쟁점에 가장 직접적인 것만 남긴다. 표판과 본문판처럼 같은 내용이 겹치면 한 번만 쓴다.
   - **근거로 세지 않는 원문**: 목록·제목만 있는 원문(예: "발코니 핸드레일 설치 기준 [기술검토서] … LIST", 자재·제품 이름만 나열한 쪽)은 기준 문장이 아니다. 기준행·근거문서에 넣지 않는다. 목록이 가리키는 문서가 후보에 있으면 그 원문을 읽는다. 검토 배경·작성자·결재란·적용 시점 같은 문장도 기준행에 넣지 않는다.
4. **양식 채우기**: `references/report-schema.md` 형식으로 `report.json`을 쓰고 실행한다.

   ```bash
   pip install python-pptx pillow   # 없을 때만
   python3 scripts/fill_report.py report.json 하자예방지원점검_결과보고서.pptx --evidence evidence.json
   ```

   - 입력 오류(모드 오타·번호 중복·사진 중복·사진 5장 이상·기준행 7개 이상·direct인데 인용 없음·record_only에 근거)는 종료 코드 2로 멈춘다.
   - `--evidence` 대조 오류(인용 ID 없음, 원문 해시 불일치, 잘린 원문, quote가 원문과 다름, 원문에 없는 수치·단위, 원문 단위 누락)는 종료 코드 3으로 멈춘다. 문안을 원문에 맞게 고쳐 다시 실행한다.
   - 만든 뒤 자동 점검(지면 밖 도형, 넘침 추정, Paperlogy 외 글꼴, 발표자 노트, Content_Types 무결성)을 돌린다. `문제 없음`이 아니면 문안을 줄여 다시 만든다.
5. **전달**: 만든 .pptx 파일을 그대로 첨부한다. 다른 도구로 다시 만들거나 손으로 고치지 않는다. 스크립트를 실행할 수 없는 환경이면 임의 양식으로 만들지 말고 그렇다고 알린다.

## 지키는 것

- 사진은 서버·다른 렌더러·외부 저장소로 보내지 않는다.
- 기준 문구는 검색 원문에서 그대로 옮긴다.
- 글꼴은 Paperlogy(4 Regular/5 Medium/6 SemiBold/7 Bold)만 쓴다. 스크립트가 넣는다. PPTX에 글꼴이 들어가지는 않으므로, Paperlogy가 없는 기기(휴대폰 PowerPoint 등)에서는 대체 글꼴로 보인다. 서버 보고서도 같다.
- 양식을 다시 만들 때만 `scripts/make_template.py`를 쓴다.

## 파일

- `scripts/fill_report.py` — 양식 채우기 + 입력 검증 + 근거 대조(`--evidence`) + 사후 점검 (`--check 파일.pptx`로 점검만)
- `scripts/evidence_check.py` — 근거 원문·해시·수치·단위 대조(표준 라이브러리만). 서버 검증기와 수치 추출이 같은지 CI가 시험한다.
- `assets/ppt_design_contract_v1.json` — 서버 렌더러와 같은 양식 계약(바이트 단위로 같아야 함, CI 대조)
- `scripts/make_template.py` — `assets/haja_report_template.pptx`(A4 가로, 테마 글꼴 Paperlogy) 재생성
- `references/report-schema.md` — report.json·evidence.json 칸 설명과 예시
- `tests/parity_report.json`, `tests/parity_evidence.json` — 서버 렌더러와 화소 비교 시험 입력(가짜 그림·가짜 기준)
