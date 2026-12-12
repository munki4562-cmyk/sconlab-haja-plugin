#!/usr/bin/env python3
"""Codex 플러그인 폴더를 ChatGPT '플러그인 압축 파일 업로드'용 zip으로 바꾼다. 표준 라이브러리만 쓴다.

  python3 scripts/build_chatgpt_zip.py <Codex 플러그인 폴더> <나갈 zip> --client-id <ChatGPT용 OAuth client>
         [--mcp <Codex .mcp.json 경로(기본: plugin.json의 mcpServers)>] [--only <서버 이름>]

바꾸는 것(OpenAI 공식 형식, https://developers.openai.com/plugins/build/plugins):
  - zip 맨 위에 .codex-plugin/plugin.json, skills/, .mcp.json, assets/를 둔다(.codex-plugin은 공식 '호환 형식').
  - .mcp.json의 각 서버를 {"type":"streamable-http","url",...,"extensions":{"com.openai":{"auth":{...}}}}로 쓴다.
    zip은 Codex 호환 형식이므로 .mcp.json에 `$schema`를 넣지 않는다(공식 Codex 예시,
    https://developers.openai.com/plugins/deploy/submission#complete-metadata-examples).
    서버 `type`은 남긴다: 2026-12-12 ChatGPT 웹 업로드가 `$schema`만 뺀·`type`을 남긴 zip을 받았다.
    허용 목록(MCP_*_KEYS)에 없는 키는 모두 뺀다. ChatGPT 업로드는 모르는 키를 "Extra inputs are not permitted"로 거부한다.
    auth.type=oauth, client.mode=provided, client.clientId=<--client-id>, tokenEndpointAuthMethod=none(비밀값 없는 공개 client).
    authorizationUrl·tokenUrl·baseScopes는 서버의 공개 메타데이터(RFC 9728·8414)에서 읽는다.
  - Codex 전용 oauth.client_id, .app.json(apps)은 넣지 않는다. 비밀값은 어디에도 넣지 않는다.

ChatGPT의 콜백은 서버가 authorization_response_iss_parameter_supported=true를 알리면
https://chatgpt.com/connector_platform_oauth_redirect 이다(https://developers.openai.com/plugins/build/auth).
그 주소를 서버의 해당 client에 등록해야 로그인된다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

FIXED_TIME = (2026, 1, 1, 0, 0, 0)
SKIP_PARTS = {".DS_Store", "__pycache__", ".git"}

# Codex 호환 .mcp.json에 남길 키(공식 문서의 Codex 예시·OAuth 설정 표, 12-12 웹 업로드 성공 형식 기준). 이 밖의 키는 zip에 넣지 않는다.
MCP_ROOT_KEYS = {"mcpServers"}
MCP_SERVER_KEYS = {"type", "url", "extensions"}
MCP_EXT_KEYS = {"com.openai"}
MCP_OPENAI_KEYS = {"auth"}
MCP_AUTH_KEYS = {"type", "authorizationUrl", "tokenUrl", "registrationUrl", "client", "authorizationServerBase",
                 "resource", "baseScopes", "defaultScopes", "oidcEnabled", "oidcConfigurationUrl",
                 "oidcUserinfoEndpoint", "oidcScopesSupported"}
MCP_CLIENT_KEYS = {"mode", "clientId", "tokenEndpointAuthMethod"}
# Codex 호환 매니페스트(.codex-plugin/plugin.json)에서 문서로 확인한 키. 모르는 키는 빼지 않고 경고만 한다.
MANIFEST_KEYS = {"name", "version", "description", "author", "homepage", "repository", "license", "keywords",
                 "extensions", "skills", "mcpServers", "interface", "id"}


def _pick(obj: dict, allowed: set[str], where: str, removed: list[str]) -> dict:
    for k in obj:
        if k not in allowed:
            removed.append(f"{where}.{k}" if where else k)
    return {k: v for k, v in obj.items() if k in allowed}


def clean_mcp(mcp: dict) -> tuple[dict, list[str]]:
    """허용 목록에 있는 키만 남긴 .mcp.json과 뺀 키 경로 목록을 돌려준다."""
    removed: list[str] = []
    out = _pick(mcp, MCP_ROOT_KEYS, "", removed)
    servers = {}
    for name, server in out.get("mcpServers", {}).items():
        at = f"mcpServers.{name}"
        s = _pick(server, MCP_SERVER_KEYS, at, removed)
        if "extensions" in s:
            ext = _pick(s["extensions"], MCP_EXT_KEYS, f"{at}.extensions", removed)
            if "com.openai" in ext:
                oa = _pick(ext["com.openai"], MCP_OPENAI_KEYS, f"{at}.extensions.com.openai", removed)
                if "auth" in oa:
                    auth = _pick(oa["auth"], MCP_AUTH_KEYS, f"{at}.extensions.com.openai.auth", removed)
                    if isinstance(auth.get("client"), dict):
                        auth["client"] = _pick(auth["client"], MCP_CLIENT_KEYS,
                                               f"{at}.extensions.com.openai.auth.client", removed)
                    oa["auth"] = auth
                ext["com.openai"] = oa
            s["extensions"] = ext
        servers[name] = s
    out["mcpServers"] = servers
    return out, removed


def clean_manifest(manifest: dict) -> tuple[dict, list[str]]:
    """`$`로 시작하는 주석성 키(`$schema` 등)와 `apps`만 빼고, 문서에 없는 키는 경고만 한다."""
    removed = [k for k in manifest if k.startswith("$") or k == "apps"]
    out = {k: v for k, v in manifest.items() if k not in removed}
    unknown = sorted(set(out) - MANIFEST_KEYS)
    if unknown:
        print(f"주의: plugin.json에 문서로 확인 못 한 키가 있습니다(그대로 둠): {', '.join(unknown)}", file=sys.stderr)
    return out, removed


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "plugin-zip-builder"})
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)


def well_known(base_url: str, kind: str) -> str:
    u = urllib.parse.urlsplit(base_url)
    return f"{u.scheme}://{u.netloc}/.well-known/{kind}{u.path.rstrip('/')}"


def openai_auth(mcp_url: str, client_id: str) -> dict:
    prm = fetch_json(well_known(mcp_url, "oauth-protected-resource"))
    issuer = prm["authorization_servers"][0]
    asm = fetch_json(well_known(issuer, "oauth-authorization-server"))
    auth = {
        "type": "oauth",
        "authorizationUrl": asm["authorization_endpoint"],
        "tokenUrl": asm["token_endpoint"],
        "client": {"mode": "provided", "clientId": client_id, "tokenEndpointAuthMethod": "none"},
    }
    scopes = prm.get("scopes_supported") or asm.get("scopes_supported")
    if scopes:
        auth["baseScopes"] = scopes
    if not asm.get("authorization_response_iss_parameter_supported"):
        print(f"주의: {issuer}가 iss 응답을 알리지 않아 ChatGPT는 callback ID별 주소를 씁니다.", file=sys.stderr)
    return auth


def convert_mcp(codex_mcp: dict, client_id: str, only: list[str] | None) -> dict:
    servers = {}
    for name, server in codex_mcp["mcpServers"].items():
        if only and name not in only:
            continue
        url = server["url"]
        servers[name] = {"type": "streamable-http", "url": url, "extensions": {"com.openai": {"auth": openai_auth(url, client_id)}}}
    if not servers:
        sys.exit("넣을 MCP 서버가 없습니다(--only 확인).")
    return clean_mcp({"mcpServers": servers})[0]


def build(plugin: Path, out: Path, client_id: str, mcp_path: Path | None, only: list[str] | None) -> Path:
    manifest = json.loads((plugin / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    mcp_path = mcp_path or (plugin / manifest.get("mcpServers", "./.mcp.json")).resolve()
    codex_mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    manifest, _ = clean_manifest(manifest)
    manifest["mcpServers"] = "./.mcp.json"
    entries: dict[str, bytes] = {
        ".codex-plugin/plugin.json": (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(),
        ".mcp.json": (json.dumps(convert_mcp(codex_mcp, client_id, only), ensure_ascii=False, indent=2) + "\n").encode(),
    }
    # 매니페스트가 가리키는 skills 폴더와 assets(아이콘), README만 담는다.
    skills_dir = (plugin / manifest.get("skills", "./skills/")).resolve()
    for base, prefix in ((skills_dir, "skills/"), (plugin / "assets", "assets/")):
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                rel = p.relative_to(base)
                if p.is_file() and not (SKIP_PARTS & set(rel.parts)) and p.suffix != ".pyc":
                    entries[prefix + rel.as_posix()] = p.read_bytes()
    if (plugin / "README.md").is_file():
        entries["README.md"] = (plugin / "README.md").read_bytes()

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if name.endswith(".py") else 0o644) << 16
            zf.writestr(info, entries[name])
    print(f"{out}  ({len(entries)}개 파일, sha256 {hashlib.sha256(out.read_bytes()).hexdigest()[:16]}, "
          f"MCP {', '.join(json.loads(entries['.mcp.json'])['mcpServers'])}, client {client_id})")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plugin", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--client-id", required=True)
    ap.add_argument("--mcp", type=Path)
    ap.add_argument("--only", action="append", help="이 이름의 MCP 서버만 넣는다(여러 번 가능)")
    args = ap.parse_args()
    build(args.plugin.resolve(), args.out, args.client_id, args.mcp, args.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
