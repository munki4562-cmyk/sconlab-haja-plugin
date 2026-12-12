#!/usr/bin/env python3
"""보고서 스킬(local-report)이 원본 저장소와 같은 파일인지 체크섬으로 대조한다.

원본: munki4562-cmyk/haja-prevention-field-inspection
      plugins/haja-prevention-field-inspection/skills/local-report  (tests/ 제외)
사본: plugins/haja-field-inspection/skills/haja-local-report  (claude.ai 업로드 규칙: 폴더 이름 = SKILL.md name)

쓰는 법
  python3 scripts/check_skill_sync.py                      # 사본 ↔ skill-source.json(기록된 체크섬)
  python3 scripts/check_skill_sync.py --source <원본 클론>   # 사본 ↔ 원본 클론의 작업 파일
  python3 scripts/check_skill_sync.py --github [--ref main]  # 사본 ↔ GitHub 원본(gh 로그인 필요, 원본은 비공개)
  python3 scripts/check_skill_sync.py --write --source <원본 클론>  # 원본과 같을 때만 skill-source.json 갱신

다르면 종료 코드 1. 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "skill-source.json"
COPY_DIR = ROOT / "plugins" / "haja-field-inspection" / "skills" / "haja-local-report"
SOURCE_REPO = "munki4562-cmyk/haja-prevention-field-inspection"
SOURCE_DIR = "plugins/haja-prevention-field-inspection/skills/local-report"
EXCLUDED_TOP = {"tests"}          # 원본에 있지만 공개 사본에 넣지 않는 폴더
EXTRA_ALLOWED = {"agents/openai.yaml"}   # 사본에만 있는 파일: Codex 스킬 화면·MCP 의존성 표시용


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def included(rel: str) -> bool:
    parts = rel.split("/")
    return parts[0] not in EXCLUDED_TOP and "__pycache__" not in parts and not rel.endswith((".pyc", ".DS_Store"))


def copy_files() -> dict[str, str]:
    return {p.relative_to(COPY_DIR).as_posix(): sha256(p.read_bytes())
            for p in sorted(COPY_DIR.rglob("*")) if p.is_file() and included(p.relative_to(COPY_DIR).as_posix())}


def local_source(clone: Path) -> tuple[dict[str, str], str | None]:
    base = clone / SOURCE_DIR
    if not base.is_dir():
        sys.exit(f"원본 폴더가 없습니다: {base}")
    files = {p.relative_to(base).as_posix(): sha256(p.read_bytes())
             for p in sorted(base.rglob("*")) if p.is_file() and included(p.relative_to(base).as_posix())}
    try:
        commit = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        commit = None
    return files, commit


def gh(path: str) -> object:
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"gh api 실패({path}): {out.stderr.strip()}")
    return json.loads(out.stdout)


def github_source(ref: str) -> tuple[dict[str, str], str]:
    commit = gh(f"repos/{SOURCE_REPO}/commits/{ref}")["sha"]
    tree = gh(f"repos/{SOURCE_REPO}/git/trees/{commit}?recursive=1")["tree"]
    files = {}
    prefix = SOURCE_DIR + "/"
    for node in tree:
        if node["type"] != "blob" or not node["path"].startswith(prefix):
            continue
        rel = node["path"][len(prefix):]
        if included(rel):
            blob = gh(f"repos/{SOURCE_REPO}/git/blobs/{node['sha']}")
            files[rel] = sha256(base64.b64decode(blob["content"]))
    return files, commit


def compare(label: str, expected: dict[str, str], actual: dict[str, str]) -> bool:
    ok = True
    for rel in sorted(set(expected) | set(actual)):
        if rel not in actual:
            print(f"  없음(사본에 빠짐)  {rel}"); ok = False
        elif rel not in expected:
            if rel in EXTRA_ALLOWED:
                continue
            print(f"  추가(원본에 없음)  {rel}"); ok = False
        elif expected[rel] != actual[rel]:
            print(f"  다름               {rel}"); ok = False
    print(f"{label}: {'같음' if ok else '다름'} ({len(actual)}개 파일)")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, help="원본 저장소 클론 경로")
    ap.add_argument("--github", action="store_true", help="gh api로 GitHub 원본과 대조")
    ap.add_argument("--ref", default="main")
    ap.add_argument("--write", action="store_true", help="원본과 같을 때 skill-source.json 갱신")
    args = ap.parse_args()

    actual = copy_files()
    if args.source or args.github:
        expected, commit = local_source(args.source) if args.source else github_source(args.ref)
        ok = compare(f"사본 ↔ 원본({commit or 'commit 모름'})", expected, actual)
        if ok and args.write:
            MANIFEST.write_text(json.dumps({
                "source_repo": SOURCE_REPO, "source_dir": SOURCE_DIR, "source_commit": commit,
                "excluded": sorted(EXCLUDED_TOP), "files": expected,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"기록: {MANIFEST.relative_to(ROOT)}")
        return 0 if ok else 1

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return 0 if compare(f"사본 ↔ skill-source.json(원본 {manifest['source_commit'][:12]})", manifest["files"], actual) else 1


if __name__ == "__main__":
    sys.exit(main())
