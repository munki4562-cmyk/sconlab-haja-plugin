#!/usr/bin/env python3
"""Codex 플러그인 폴더를 ChatGPT '플러그인 압축 파일 업로드'용 zip으로 바꾼다. 표준 라이브러리만 쓴다.

  python3 scripts/build_chatgpt_zip.py <Codex 플러그인 폴더> <나갈 zip> --client-id <ChatGPT용 OAuth client>
         [--mcp <Codex .mcp.json 경로(기본: plugin.json의 mcpServers)>] [--only <서버 이름>]

바꾸는 것(OpenAI 공식 형식, https://developers.openai.com/plugins/build/plugins):
  - zip 맨 위에 .codex-plugin/plugin.json, skills/, .mcp.json, assets/를 둔다(.codex-plugin은 공식 '호환 형식').
  - .mcp.json의 각 서버를 {"type":"streamable-http","url",...,"extensions":{"com.openai":{"auth":{...}}}}로 쓴다.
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
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"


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
        servers[name] = {"type": "streamable-http", "url": url,
                         "extensions": {"com.openai": {"auth": openai_auth(url, client_id)}}}
    if not servers:
        sys.exit("넣을 MCP 서버가 없습니다(--only 확인).")
    return {"$schema": SCHEMA, "mcpServers": servers}


def build(plugin: Path, out: Path, client_id: str, mcp_path: Path | None, only: list[str] | None) -> Path:
    manifest = json.loads((plugin / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    mcp_path = mcp_path or (plugin / manifest.get("mcpServers", "./.mcp.json")).resolve()
    codex_mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    manifest["mcpServers"] = "./.mcp.json"
    manifest.pop("apps", None)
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
