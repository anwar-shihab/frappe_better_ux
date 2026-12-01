#!/usr/bin/env python3
"""Offline markdown link check: relative links and #anchors must resolve inside the repository.

External (http, https, mailto) links are not fetched. Links in fenced code blocks are ignored.
Exit: 0 ok, 1 broken links, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "fbux-work", ".venv"}
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|\!\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")


def slug(title: str) -> str:
    s = re.sub(r"[`*_]", "", title.strip().lower())
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    out: set[str] = set()
    fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        m = HEADING.match(line)
        if m:
            out.add(slug(m.group(1)))
    return out


def md_files(root: Path):
    for p in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        yield p


def check(root: Path) -> list[str]:
    errors: list[str] = []
    cache: dict[Path, set[str]] = {}
    for md in md_files(root):
        fence = False
        for no, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                fence = not fence
                continue
            if fence:
                continue
            for m in LINK.finditer(re.sub(r"`[^`]*`", "", line)):
                target = m.group(1) or m.group(2)
                if re.match(r"^[a-z][a-z0-9+.-]*:", target) or "{{" in target or "<" in target:
                    continue
                base, _, frag = target.partition("#")
                dest = md if not base else (md.parent / base).resolve()
                if base and not dest.exists():
                    errors.append(f"{md.relative_to(root).as_posix()}:{no}: missing file {target}")
                    continue
                if frag and dest.suffix == ".md" and dest.is_file():
                    if dest not in cache:
                        cache[dest] = anchors(dest)
                    if slug(frag) not in cache[dest] and frag.lower() not in cache[dest]:
                        errors.append(f"{md.relative_to(root).as_posix()}:{no}: missing anchor {target}")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="repository root")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(json.dumps({"ok": False, "error": f"not a directory: {root}"}))
        return 2
    errors = check(root)
    for e in errors:
        print(e, file=sys.stderr)
    print(json.dumps({"tool": "check_links", "ok": not errors, "broken": len(errors)}, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
