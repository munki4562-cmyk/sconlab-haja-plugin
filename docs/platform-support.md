# 형식·지원 범위 근거 (2026-12-12 확인)

공식 문서로 확인한 것은 **확인**, 문서에 없어 짐작한 것은 **추측**으로 적는다. 링크는 2026-12-12에 열어 본 공식 페이지다.

## 1. Claude Code 플러그인

| 항목 | 상태 | 근거 |
|---|---|---|
| 저장소 맨 위 `.claude-plugin/marketplace.json`에 `name`·`owner`·`plugins[]`(각 `name`·`source`)가 필요하고, 같은 저장소 안 플러그인은 `"source": "./plugins/..."` | 확인 | https://code.claude.com/docs/en/plugins/create-marketplace.md |
| `plugin.json`은 `name`만 필수. `skills/<이름>/SKILL.md`와 플러그인 맨 위 `.mcp.json`을 기본으로 읽음 | 확인 | https://code.claude.com/docs/en/plugins-reference.md |
| `claude plugin validate <경로>`가 공식 검사 도구 | 확인 | 같은 문서 |
| 원격 MCP의 미리 등록된 client는 `"oauth": {"clientId": ...}`(필요하면 `callbackPort`), 콜백은 `http://localhost:<포트>/callback` | 확인(`claude mcp add-json` 예시 기준) | https://code.claude.com/docs/en/mcp.md |
| 위 `oauth` 칸을 플러그인 `.mcp.json`에 써도 똑같이 동작 | 추측(문서 예시는 `add-json`뿐. `claude plugin validate`는 통과) | 같은 문서 |
| 비공개 GitHub 저장소도 마켓플레이스로 추가 가능(내 PC의 git 자격 사용) | 확인 | https://code.claude.com/docs/en/plugins/host-marketplace.md |

## 2. Codex 플러그인

| 항목 | 상태 | 근거 |
|---|---|---|
| `.codex-plugin/plugin.json`(name·version·description·author·interface, `skills`, `mcpServers`)은 지금도 지원되는 '호환 형식'. 새 형식은 플러그인 맨 위 `plugin.json` | 확인 | https://developers.openai.com/plugins/build/plugins |
| 저장소 `.agents/plugins/marketplace.json`, 각 항목에 `policy.installation`·`policy.authentication`·`category` | 확인 | 같은 문서 |
| `interface.logo`와 `composerIcon` 둘 다 필요 | 확인 | https://developers.openai.com/plugins/deploy/submission |
| 미리 등록된 client로 MCP 로그인 시 Codex 콜백은 `http://127.0.0.1/callback`(포트는 매번 바뀜, RFC 8252). 서버가 `authorization_response_iss_parameter_supported`를 알리면 이 고정 경로를 씀 | 확인 | https://learn.chatgpt.com/docs/extend/mcp |
| 플러그인 `.mcp.json`의 `"oauth": {"client_id": ...}` | 추측(유리 플러그인과 같은 형식. Codex `config.toml`의 `[mcp_servers.x.oauth] client_id`와 같은 이름. 플러그인용 공식 예시는 `extensions.com.openai.auth`만 있음) | 같은 문서 |
| 플러그인 검사 명령 | 없음. `codex plugin`에는 add·list·marketplace·remove만 있음(codex-cli 0.177.3 help). 업로드 때만 검사 | 로컬 CLI, https://developers.openai.com/plugins/build/plugins |

## 3. claude.ai 웹·데스크톱·휴대폰 앱

| 항목 | 상태 | 근거 |
|---|---|---|
| claude.ai는 지금 플러그인을 받는다. 플러그인 화면에서 **Add > Upload plugin**(zip, 맨 위나 한 단계 아래 폴더에 `.claude-plugin/plugin.json`, 5,000개·200MB 한도) | 확인 | https://claude.com/docs/plugins/platform-support.md, https://claude.com/docs/plugins/build.md |
| 'Chat' 열은 웹·데스크톱·**휴대폰 앱** 대화를 함께 가리키고, 스킬은 Chat에서 로드됨 | 확인 | https://claude.com/docs/plugins/platform-support.md |
| 플러그인 안 원격 MCP(`http`)는 Chat에서 플러그인 화면의 **Connectors**에 나오고, 추가·연결하면 동작 | 확인 | 같은 문서 |
| Team·Enterprise Owner는 조직 설정 › Plugins & skills에서 플러그인을 zip이나 GitHub 저장소로 올리고 **Installed by default** 또는 **Required**로 지정 가능 | 확인 | https://claude.com/docs/plugins/admin.md |
| 기본 설치로 지정해도 묶인 커넥터는 자동으로 추가되지 않음. Owner가 조직 설정 › Connectors에서 커넥터를 추가하고, 직원은 자기 계정으로 연결 | 확인 | 같은 문서 |
| 사용자 지정 커넥터: 고급 설정에 OAuth Client ID 입력, 콜백 `https://claude.ai/api/mcp/auth_callback`. Team에서는 Owner만 추가. 연결은 Anthropic 클라우드에서 하므로 휴대폰 앱에서도 동작 | 확인 | https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp |
| 개인 스킬 업로드(zip 맨 위에 스킬 폴더, 폴더 이름 = `SKILL.md`의 `name`), Team·Enterprise Owner는 스킬을 조직 전체에 배포 가능 | 확인 | https://claude.com/docs/skills/how-to.md, https://support.claude.com/en/articles/12512180-use-skills-in-claude |
| 직원이 스킬을 직접 올리려면 조직 정책의 **User-created skills**가 켜져 있어야 함 | 확인 | https://claude.com/docs/plugins/admin.md |
| 개인이 따로 올린 스킬(플러그인 아님)이 휴대폰 앱에 동기화되는지 | 문서에 없음(미확인). 플러그인에 든 스킬은 휴대폰 Chat에서 로드됨 | — |
| 플러그인 `.mcp.json`의 `oauth.clientId`를 claude.ai가 그대로 쓰는지 | 추측: 문서에 없음. 우리 서버는 자동 client 등록(DCR)이 없으므로, Owner가 조직 커넥터를 같은 주소·Client ID `sconlab-field-inspection-claude`로 추가하는 길이 안전 | — |

**결론(직원에게 가장 쉬운 길)**: 조직이 Team·Enterprise라면 Owner가 ① 플러그인 zip(`haja-field-inspection-claude.zip`)을 조직 플러그인으로 올려 **Installed by default**로 두고 ② 조직 커넥터를 같은 주소·Client ID로 추가한다. 직원은 커넥터 연결(스콘랩 로그인)만 한다. 조직 관리가 없으면 직원이 개인 커넥터 추가 + 스킬 zip 업로드(또는 플러그인 zip 업로드)를 한다.

## 4. ChatGPT '플러그인 압축 파일 업로드'

| 항목 | 상태 | 근거 |
|---|---|---|
| ChatGPT 웹에서 플러그인 zip 업로드 가능. 회사 워크스페이스에서는 업로드 권한 필요(Enterprise는 기본 꺼짐), 사용자 지정 MCP가 든 플러그인 업로드는 별도 권한 | 확인 | https://help.openai.com/en/articles/20001256-plugins-in-chatgpt, https://learn.chatgpt.com/docs/enterprise/apps-and-connectors |
| zip 매니페스트는 맨 위 `plugin.json`(새 형식) 또는 `.codex-plugin/plugin.json`(호환 형식) | 확인(제출 zip 기준) / 추측(웹 업로드 zip이 같은 형식인지는 웹 업로드 문서에 따로 없음) | https://developers.openai.com/plugins/build/plugins, https://developers.openai.com/plugins/deploy/submission |
| 미리 등록된 공개 client의 MCP 선언: `extensions.com.openai.auth` = `{type: oauth, authorizationUrl, tokenUrl, client: {mode: provided, clientId, tokenEndpointAuthMethod: none}}`. zip에 비밀값 금지 | 확인 | https://developers.openai.com/plugins/build/plugins |
| zip 안 `.mcp.json`(Codex 호환 형식)에는 `$schema`를 넣지 않음. `$schema`는 맨 위 `mcp.json`(Agent Plugins 형식)에만 씀 | 확인(제출 문서: "This format omits the Agent Plugins schema". 실제 업로드도 `$schema`를 "Extra inputs are not permitted"로 거부, 2026-12-12) | https://developers.openai.com/plugins/deploy/submission#complete-metadata-examples |
| 콜백: 서버가 RFC 9207 `iss`를 지원하면 `https://chatgpt.com/connector_platform_oauth_redirect`, 아니면 `https://chatgpt.com/connector/oauth/{callback_id}` | 확인(우리 서버는 `authorization_response_iss_parameter_supported: true`) | https://developers.openai.com/plugins/build/auth |
| 플러그인 하나에 MCP 서버를 여러 개 선언할 수 있지만 연결은 하나만 | 확인(제출 문서) | https://developers.openai.com/plugins/deploy/submission |
| MCP 서버가 든 가져온 플러그인은 **Desktop only**가 붙을 수 있고, 그러면 웹에서 못 씀. "원격 MCP만으로 웹 호환이 되지는 않는다" | 확인(조건은 문서에 자세히 없음) | https://help.openai.com/en/articles/20001256-plugins-in-chatgpt, https://learn.chatgpt.com/docs/extend/mcp |
| 이 저장소의 ChatGPT zip이 웹에서 그대로 연결될지 | 추측: 형식은 공식 예시를 따랐지만, 실제 업로드 화면에서 확인해야 함 | — |
| 기존 운영 방식(`.app.json`으로 ChatGPT에 이미 만든 앱에 연결) | 확인: `apps`는 ChatGPT에 이미 있는 앱을 잇는 용도이고, `.app.json`이 든 zip은 지금 제출 불가. 개인 앱 ID라 공개 저장소에 넣지 않음 | https://developers.openai.com/plugins/build/plugins, https://developers.openai.com/plugins/deploy/submission |

### 4-1. ChatGPT zip 키 점검 (2026-12-12)

ChatGPT 웹 업로드가 `.mcp.json: `$schema` is invalid: Extra inputs are not permitted.`로 zip을 거부했다. 그래서 `scripts/build_chatgpt_zip.py`가 zip 안 `.mcp.json`에 **허용 목록에 있는 키만** 남기도록 바꿨다. Codex·Claude Code용 원본(`.mcp.json`, `codex.mcp.json`, `.codex-plugin/`, `.claude-plugin/`)은 건드리지 않는다(`tests/test_build_chatgpt_zip.py`가 확인).

| zip 안 파일 | 키 | 처리 | 상태 | 근거 |
|---|---|---|---|---|
| `.mcp.json` 맨 위 | `$schema` | **뺌** | 확인: Codex 형식은 스키마를 넣지 않음, 실제 업로드에서 거부됨 | https://developers.openai.com/plugins/deploy/submission#complete-metadata-examples |
| `.mcp.json` 서버 | `type`(`streamable-http`) | **뺌** | 확인: 공식 Codex `.mcp.json` 예시는 서버에 `url`·`extensions`만 두고, 패키징 문서는 "portable MCP format also declares a transport `type`"라고 Agent Plugins 형식만의 칸으로 적음. 단, `type`이 있으면 업로드가 거부되는지는 미확인(이번 오류 문구에는 없었음) | https://developers.openai.com/plugins/build/plugins#plugin-creator-output, 위 제출 문서 |
| `.mcp.json` 서버 | `url`, `extensions.com.openai.auth` | 남김 | 확인 | 위 두 문서 |
| `.mcp.json` `auth` | `type`, `authorizationUrl`, `tokenUrl`, `client`, `baseScopes`(그 밖에 표에 있는 `registrationUrl`·`authorizationServerBase`·`resource`·`defaultScopes`·`oidc*`도 허용) | 남김. 표에 없는 키는 뺌 | 확인(OAuth configuration reference 표) | https://developers.openai.com/plugins/build/plugins#oauth-configuration-reference |
| `.mcp.json` `auth.client` | `mode`, `clientId`, `tokenEndpointAuthMethod` | 남김. 그 밖은 뺌 | 확인(같은 표) | 같은 문서 |
| `.mcp.json` 서버 | Codex 전용 `oauth.client_id`, Claude 전용 `oauth.clientId` | 넣지 않음(전부터) | 확인: OpenAI 형식의 로그인 설정은 `extensions.com.openai.auth` | 같은 문서 |
| `.codex-plugin/plugin.json` | `name`, `version`, `description`, `author`, `keywords`, `skills`, `mcpServers`, `interface` | 그대로 | 확인(Manifest fields 표. `$schema`는 "omit for Codex") | https://developers.openai.com/plugins/deploy/submission#manifest-fields |
| `.codex-plugin/plugin.json` `interface` | `displayName`, `shortDescription`, `longDescription`, `developerName`, `category`, `capabilities`, `composerIcon`, `logo`, `defaultPrompt` | 그대로 | 확인(Listing metadata 표) | https://developers.openai.com/plugins/deploy/submission#listing-metadata |
| `.codex-plugin/plugin.json` | `$`로 시작하는 키, `apps` | 뺌(지금 원본에는 없음) | 확인(`$schema` omit for Codex, `apps`가 든 zip은 제출 불가) | 같은 문서 |
| `.codex-plugin/plugin.json` | 표에 없는 다른 키 | 빼지 않고 빌드 때 경고만 | 미확인(업로드 검사가 모르는 키를 거부하는지 문서에 없음) | — |
| `skills/*/SKILL.md` 머리말 | `name`, `description` | 그대로 | 확인 | https://developers.openai.com/plugins/build/skills |
| `skills/*/agents/openai.yaml` | `interface.display_name`·`short_description`·`default_prompt`, `dependencies.tools[]`(`type`·`value`·`description`·`transport`·`url`) | 그대로 | 확인(Codex 스킬 문서의 예시 키와 같음). 웹 업로드가 이 파일을 엄격히 검사하는지는 미확인 | https://developers.openai.com/codex/skills#optional-metadata, https://developers.openai.com/plugins/build/skills |
| 웹 '플러그인 압축 파일 업로드'가 제출(개발자 대시보드) 검사와 같은 규칙인지 | — | — | 미확인(웹 업로드 도움말에 키 규칙이 없음). 위 처리는 제출 문서 기준 | https://help.openai.com/en/articles/20001256-plugins-in-chatgpt |
