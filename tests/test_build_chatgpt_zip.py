"""ChatGPT 업로드용 zip 시험. 네트워크 없이 돈다(서버 OAuth 메타데이터 조회는 가짜로 바꾼다).

  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "haja-field-inspection"
sys.path.insert(0, str(ROOT / "scripts"))

import build_chatgpt_zip as bcz  # noqa: E402

CLIENT = "sconlab-field-inspection-chatgpt"
FAKE_AUTH = {
    "type": "oauth",
    "authorizationUrl": "https://auth.example.com/authorize",
    "tokenUrl": "https://auth.example.com/token",
    "client": {"mode": "provided", "clientId": CLIENT, "tokenEndpointAuthMethod": "none"},
    "baseScopes": ["field-inspection"],
}
# Codex·Claude Code용 원본: zip을 만들어도 바뀌면 안 된다.
ORIGINALS = [".mcp.json", "codex.mcp.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"]


def digests() -> dict[str, str]:
    return {p: hashlib.sha256((PLUGIN / p).read_bytes()).hexdigest() for p in ORIGINALS}


class BuildChatgptZipTest(unittest.TestCase):
    def setUp(self) -> None:
        self.before = digests()
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "chatgpt.zip"
        with mock.patch.object(bcz, "openai_auth", side_effect=lambda url, cid: json.loads(json.dumps(FAKE_AUTH))), \
                mock.patch("builtins.print"):
            bcz.build(PLUGIN, self.out, CLIENT, None, None)
        with zipfile.ZipFile(self.out) as zf:
            self.names = set(zf.namelist())
            self.mcp = json.loads(zf.read(".mcp.json"))
            self.manifest = json.loads(zf.read(".codex-plugin/plugin.json"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_mcp_has_no_schema_or_extra_keys(self) -> None:
        self.assertNotIn("$schema", self.mcp)
        self.assertEqual(set(self.mcp), {"mcpServers"})
        for server in self.mcp["mcpServers"].values():
            self.assertEqual(set(server), {"type", "url", "extensions"})
            self.assertEqual(server["type"], "streamable-http")  # 12-12 웹 업로드 성공 형식: type 유지
            self.assertNotIn("oauth", server)  # Codex·Claude 전용 칸은 넣지 않는다

    def test_mcp_keeps_server_url_and_client(self) -> None:
        source = json.loads((PLUGIN / "codex.mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(set(self.mcp["mcpServers"]), set(source["mcpServers"]))
        for name, server in self.mcp["mcpServers"].items():
            self.assertEqual(server["url"], source["mcpServers"][name]["url"])
            self.assertEqual(server["extensions"]["com.openai"]["auth"], FAKE_AUTH)

    def test_manifest_points_to_cleaned_mcp(self) -> None:
        self.assertEqual(self.manifest["mcpServers"], "./.mcp.json")
        self.assertFalse([k for k in self.manifest if k.startswith("$")])
        self.assertNotIn("apps", self.manifest)
        self.assertLessEqual(set(self.manifest), bcz.MANIFEST_KEYS)
        self.assertIn("skills/haja-local-report/SKILL.md", self.names)
        self.assertNotIn("codex.mcp.json", self.names)

    def test_originals_unchanged(self) -> None:
        self.assertEqual(digests(), self.before)
        claude = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(claude["mcpServers"]["sconlab_field_inspection"]["oauth"],
                         {"clientId": "sconlab-field-inspection-claude"})
        codex = json.loads((PLUGIN / "codex.mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(codex["mcpServers"]["sconlab_field_inspection"]["oauth"],
                         {"client_id": "sconlab-field-inspection-codex"})


class CleanMcpTest(unittest.TestCase):
    def test_allowlist_drops_unknown_keys_only(self) -> None:
        dirty = {
            "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
            "mcpServers": {"s": {
                "type": "streamable-http", "url": "https://example.com/mcp", "oauth": {"client_id": "x"},
                "extensions": {"com.openai": {"auth": {**FAKE_AUTH, "note": "x",
                                                       "client": {**FAKE_AUTH["client"], "secret": "x"}},
                                              "other": 1},
                               "org.example": {}},
            }},
        }
        clean, removed = bcz.clean_mcp(dirty)
        self.assertEqual(clean, {"mcpServers": {"s": {"type": "streamable-http", "url": "https://example.com/mcp",
                                                      "extensions": {"com.openai": {"auth": FAKE_AUTH}}}}})
        self.assertEqual(sorted(removed), sorted([
            "$schema", "mcpServers.s.oauth", "mcpServers.s.extensions.org.example",
            "mcpServers.s.extensions.com.openai.other", "mcpServers.s.extensions.com.openai.auth.note",
            "mcpServers.s.extensions.com.openai.auth.client.secret"]))


if __name__ == "__main__":
    unittest.main()
