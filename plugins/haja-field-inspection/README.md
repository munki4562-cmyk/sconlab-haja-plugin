# 하자예방지원점검 플러그인 (0.1.0)

현장 사진과 메모로 하자예방지원점검 보고서(PPT)를 만드는 플러그인입니다. **사진은 내 PC·대화 안에만 두고 서버로 보내지 않습니다.** 스콘랩 서버로는 메모 글만 가고, 서버는 PRUGIO 당사 기준 원문을 찾아 돌려줍니다. 보고서는 이 플러그인의 스킬이 고정 양식 스크립트로 만듭니다. 비밀값은 들어 있지 않습니다.

## 들어 있는 것

| 파일 | 역할 |
|---|---|
| `.codex-plugin/plugin.json` | Codex용 플러그인 이름·설명·시작 예시 |
| `codex.mcp.json` | Codex용 서버 연결. `https://smart-con-lab.com/api/field-inspection-plugin/mcp`, 스콘랩 로그인(client_id `sconlab-field-inspection-codex`) |
| `.claude-plugin/plugin.json` | Claude Code·claude.ai용 플러그인 이름·설명 |
| `.mcp.json` | Claude용 서버 연결. 같은 주소, 스콘랩 로그인(clientId `sconlab-field-inspection-claude`) |
| `skills/haja-local-report/` | 보고서 스킬: `SKILL.md`(작업 순서), `scripts/fill_report.py`(양식 채우기·근거 대조·사후 점검), `assets/`(양식·양식 계약), `references/report-schema.md` |
| `assets/icon.png` | 아이콘 |

스킬 파일은 원본 저장소 `haja-prevention-field-inspection`의 `skills/local-report`와 같은 파일입니다(시험 입력 `tests/`만 뺌). 저장소 맨 위에서 `python3 scripts/check_skill_sync.py`로 확인합니다.

## 필요한 것

- 스콘랩 로그인과 관리자 화면의 **하자예방지원점검** 권한
- 보고서를 만들 곳에서 Python 3과 `python-pptx`, `pillow`(없으면 스킬이 설치를 안내합니다). claude.ai에서는 **코드 실행과 파일 만들기**를 켭니다.

## 써 보기

1. "하자예방 점검 시작, 현장은 ○○ 푸르지오"
2. 항목마다 사진과 메모를 올립니다(이때는 접수만 합니다).
3. "점검 끝" → 기준 검색 → 판정 → PPT 첨부까지 이어서 진행합니다.

결과는 직원 검토 전 초안입니다. 설치는 저장소 맨 앞의 [설치 안내](../../README.md)를 따릅니다.
