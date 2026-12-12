# 하자예방지원점검 플러그인 — 설치 안내

현장 사진과 메모로 하자예방지원점검 보고서(PPT)를 만드는 플러그인입니다. **사진은 내 PC·휴대폰의 대화 안에만 있고, 스콘랩 서버로는 메모 글만 갑니다.** 서버는 PRUGIO 당사 기준 원문을 찾아 주고, 보고서는 이 플러그인의 스킬이 정해진 양식으로 만듭니다. 이 저장소에는 스킬(작업 안내·양식·스크립트)과 서버 주소만 들어 있고 비밀값은 없습니다.

- 서버 주소: `https://smart-con-lab.com/api/field-inspection-plugin/mcp`
- 스콘랩 로그인과 **하자예방지원점검** 권한이 필요합니다(관리자가 줍니다).
- 쓰는 곳별로 로그인 이름(OAuth client)이 다릅니다: Codex `sconlab-field-inspection-codex`, Claude(Code·claude.ai) `sconlab-field-inspection-claude`, ChatGPT `sconlab-field-inspection-chatgpt`.

## Codex 앱·CLI

> VS Code 같은 개발 도구 안의 Codex가 아니라 **Codex 앱** 또는 **Codex CLI**에서 씁니다.

- 앱: **플러그인** 화면 → **마켓플레이스 추가** → 주소 칸에 `munki4562-cmyk/sconlab-haja-plugin` → 목록의 **하자예방지원점검** 설치 → 새 대화.
- CLI:
  ```
  codex plugin marketplace add munki4562-cmyk/sconlab-haja-plugin
  codex plugin add haja-field-inspection@sconlab-haja
  ```
  처음 쓸 때 스콘랩 로그인 창이 뜹니다.

## Claude Code

```
/plugin marketplace add munki4562-cmyk/sconlab-haja-plugin
/plugin install haja-field-inspection@sconlab-haja
```

명령창에서는 `claude plugin marketplace add munki4562-cmyk/sconlab-haja-plugin` 뒤 `claude plugin install haja-field-inspection@sconlab-haja`. 설치 뒤 `/mcp`에서 `sconlab_field_inspection`을 골라 스콘랩 로그인을 합니다.

## claude.ai (웹·휴대폰 앱)

PC 웹에서 한 번 설치하면 휴대폰 앱에서도 씁니다. 방법은 둘 중 하나입니다.

**가. 관리자가 회사 전체에 배포 (권장, 직원은 로그인만)**
관리자가 조직 설정에서 플러그인(`haja-field-inspection-claude.zip`)을 올리거나 이 저장소를 연결하고 기본 설치로 지정합니다. 직원은 커넥터 화면에서 **하자예방지원점검 → 연결 → 스콘랩 로그인**만 합니다.

**나. 직원이 직접 설치**
1. 설정 → 커넥터 → **사용자 지정 커넥터 추가**: 이름 `하자예방지원점검`, 주소 `https://smart-con-lab.com/api/field-inspection-plugin/mcp`, 고급 설정의 OAuth Client ID `sconlab-field-inspection-claude`(비밀값은 비움) → **연결** → 스콘랩 로그인.
2. 관리자에게 받은 `haja-local-report-skill.zip`을 압축을 풀지 않고 **스킬 업로드**로 올리고, 목록에서 켜져 있는지 봅니다.
3. 설정 → 기능의 **코드 실행과 파일 만들기**를 켭니다(스킬이 이것으로 PPT를 만듭니다).
4. 같은 이름의 커넥터가 이미 있으면 하나만 남깁니다.

## ChatGPT

설정 → 플러그인 → **플러그인 압축 파일 업로드**로 관리자에게 받은 `haja-field-inspection-chatgpt.zip`을 올리고, 플러그인의 앱 연결에서 스콘랩 로그인을 합니다. 회사 워크스페이스에서는 업로드 권한이 있어야 합니다.

## 점검할 때

1. 새 대화에서 "하자예방 점검 시작, 현장은 ○○"이라고 말합니다.
2. 항목마다 사진과 메모를 올립니다(이때는 접수만 합니다).
3. 다 올렸으면 "**점검 끝**"이라고 말합니다. 기준 검색 → 판정 → PPT 첨부까지 한 번에 진행됩니다.

결과는 직원 검토 전 초안입니다. 담당자가 확인한 뒤 사용합니다.

## 안 될 때

- "로그인이 필요 없다"는 경고가 뜨거나 로그인 창에서 오류가 나면 주소와 Client ID를 다시 확인합니다.
- PPT 대신 "스킬을 설치해 달라"는 안내가 나오면 스킬(또는 플러그인)을 다시 설치합니다.
- 그래도 안 되면 화면 캡처와 시각을 기술팀에 보냅니다.

## 새 버전 받기

- Codex: 앱은 마켓플레이스 새로 고침, CLI는 `codex plugin marketplace upgrade`
- Claude Code: `/plugin marketplace update sconlab-haja`
- claude.ai·ChatGPT: 새 zip을 다시 올립니다(관리자 배포라면 관리자가 합니다).

## 관리자용

- `python3 scripts/check_skill_sync.py` — 스킬이 원본 저장소와 같은 파일인지 체크섬 대조(`--github`면 GitHub 원본과 직접 대조).
- `python3 scripts/build_zips.py` — `dist/`에 업로드용 zip 세 개(claude.ai 스킬, claude.ai 플러그인, ChatGPT 플러그인)를 만듭니다.
- `scripts/build_chatgpt_zip.py` — Codex 플러그인 폴더를 ChatGPT 업로드용 zip으로 바꿉니다 zip 안 `.mcp.json`에는 허용 키만 남깁니다(`$schema` 등 허용 목록 밖 키는 빼서 "Extra inputs are not permitted" 거부를 막고, 서버 `type`은 남김). 원본 파일은 그대로입니다.
- `python3 -m unittest discover -s tests -v` — ChatGPT zip 시험(네트워크 없이 `.mcp.json` 키·`type`·주소·client와 원본 불변 확인).
- 형식·지원 범위 근거: [docs/platform-support.md](docs/platform-support.md)
