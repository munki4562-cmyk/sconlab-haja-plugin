#!/usr/bin/env python3
"""업로드용 zip을 만든다. 표준 라이브러리만 쓴다. 만든 zip은 저장소에 넣지 않는다(dist/는 .gitignore).

  python3 scripts/build_zips.py [--out dist]

만드는 것
  haja-local-report-skill.zip        claude.ai 개인 스킬 업로드용(맨 위에 haja-local-report/ 폴더, 그 안에 SKILL.md)
  haja-field-inspection-claude.zip   claude.ai 플러그인 업로드용(맨 위에 .claude-plugin/plugin.json, skills/, .mcp.json)
  haja-field-inspection-chatgpt.zip  ChatGPT '플러그인 압축 파일 업로드'용(scripts/build_chatgpt_zip.py로 변환)

zip 안 파일 순서·시각을 고정해 같은 입력이면 같은 zip이 나온다.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "haja-field-inspection"
SKILL = PLUGIN / "skills" / "haja-local-report"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)
SKIP = {".DS_Store", "__pycache__"}

CHATGPT_CLIENT = "sconlab-field-inspection-chatgpt"


def files_under(base: Path) -> list[Path]:
    return sorted(p for p in base.rglob("*") if p.is_file() and not (SKIP & set(p.relative_to(base).parts)) and p.suffix != ".pyc")


def write_zip(out: Path, entries: list[tuple[str, bytes]]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(entries):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if name.endswith(".py") else 0o644) << 16
            zf.writestr(info, data)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    print(f"{out}  ({len(entries)}개 파일, sha256 {digest[:16]})")


def skill_entries(prefix: str) -> list[tuple[str, bytes]]:
    return [(f"{prefix}{p.relative_to(SKILL).as_posix()}", p.read_bytes()) for p in files_under(SKILL)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args()

    # 1) claude.ai 개인 스킬
    write_zip(args.out / "haja-local-report-skill.zip", skill_entries("haja-local-report/"))

    # 2) claude.ai 플러그인(Claude Code 플러그인 폴더 그대로)
    claude = [(".claude-plugin/plugin.json", (PLUGIN / ".claude-plugin" / "plugin.json").read_bytes()),
              (".mcp.json", (PLUGIN / ".mcp.json").read_bytes()),
              ("assets/icon.png", (PLUGIN / "assets" / "icon.png").read_bytes()),
              ("README.md", (PLUGIN / "README.md").read_bytes())]
    write_zip(args.out / "haja-field-inspection-claude.zip", claude + skill_entries("skills/haja-local-report/"))

    # 3) ChatGPT 플러그인(Codex 플러그인 폴더 → OpenAI 공식 .mcp.json 형식, ChatGPT OAuth client)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_chatgpt_zip import build
    build(PLUGIN, args.out / "haja-field-inspection-chatgpt.zip", CHATGPT_CLIENT, None, None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
