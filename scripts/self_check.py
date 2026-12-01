#!/usr/bin/env python3
"""Repository self-check for skills under skills/*/.

Checks, per skill:
  front-matter     SKILL.md starts with --- on line 1, has name (= folder name) and description
  length           SKILL.md has at most 450 lines
  references       every relative file path named in SKILL.md exists (links and backticked paths)
  help             every CLI script in scripts/ answers --help with exit 0 and some output
  placeholders     every {{name}} used in templates/ is a key of templates/placeholders.json (or documented as {{name}} in a doc file)
Use --deep to also check references in the skill README.md, docs/*.md and the repository README.md and CONTRIBUTING.md.
Use --no-run to skip executing scripts (static checks only).

Prints one JSON summary line on stdout. Exit: 0 all passed, 1 a check failed, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

MAX_SKILL_LINES = 450
PATH_PREFIXES = ("scripts/", "docs/", "templates/", "references/", "examples/", "skills/")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s#]+)(?:#[^)\s]*)?(?:\s+\"[^\"]*\")?\)")
BACKTICK = re.compile(r"`([^`\n]+)`")
PATH_TOKEN = re.compile(r"(?<![\w./-])((?:skills|scripts|docs|templates|references|examples)/[A-Za-z0-9_./-]+)")
PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\}\}")
DOC_EXTRA = ("templates/README.md", "templates/PLACEHOLDERS.md")
TEXT_EXT = {".md", ".json", ".yaml", ".yml", ".js", ".py", ".css", ".txt", ".html", ".csv", ".sh"}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def front_matter(text: str) -> tuple[dict[str, str], str | None]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, "SKILL.md must start with --- on line 1"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, "front matter has no closing ---"
    data: dict[str, str] = {}
    key = None
    for line in lines[1:end]:
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            val = m.group(2).strip()
            data[key] = "" if val in (">-", ">", "|", "|-") else val
        elif key and line.strip():
            data[key] = (data[key] + " " + line.strip()).strip()
    return data, None


def candidate_paths(text: str) -> set[str]:
    """Relative file paths mentioned as links or as path-like tokens in backticks or code."""
    found: set[str] = set()
    for m in MD_LINK.finditer(text):
        t = m.group(1)
        if not re.match(r"^[a-z][a-z0-9+.-]*:", t):
            found.add(t)
    for m in BACKTICK.finditer(text):
        for p in PATH_TOKEN.finditer(m.group(1)):
            found.add(p.group(1))
    for p in PATH_TOKEN.finditer("\n".join(ln for ln in text.splitlines() if ln.lstrip().startswith(("$", "python", "node", "bash")))):
        found.add(p.group(1))
    return found


def skippable(token: str) -> bool:
    if token.startswith("skills/") and token.endswith("/") and not any(c in token for c in "<>{}*$|~"):
        return False  # a folder of this repository named in prose: it must exist
    return any(c in token for c in "<>{}*$|~") or "..." in token or token.endswith(("/", ".")) or token.startswith("/")


def check_references(skill: Path, root: Path, files: list[Path]) -> list[str]:
    errors = []
    for f in files:
        for token in sorted(candidate_paths(read(f))):
            token = token.rstrip(".,;:)")
            if skippable(token):
                continue
            bases = [f.parent, skill, root]
            if not any((b / token).exists() for b in bases):
                errors.append(f"{f.relative_to(root).as_posix()}: referenced file not found: {token}")
    return errors


def cli_scripts(skill: Path) -> list[Path]:
    out = []
    d = skill / "scripts"
    if not d.is_dir():
        return out
    for p in sorted(d.iterdir()):
        if not p.is_file() or p.name.startswith("_"):
            continue
        if p.suffix == ".py":
            out.append(p)
        elif p.suffix == ".js" and "process.argv" in read(p):
            out.append(p)
    return out


def check_help(skill: Path, root: Path, run: bool) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    for script in cli_scripts(skill):
        rel = script.relative_to(root).as_posix()
        if script.suffix == ".py":
            text = read(script)
            if "argparse" not in text and "--help" not in text:
                errors.append(f"{rel}: no --help support (argparse or explicit --help)")
                continue
            cmd = [sys.executable, str(script), "--help"]
        else:
            if shutil.which("node") is None:
                notes.append(f"{rel}: skipped, node not installed")
                continue
            cmd = ["node", str(script), "--help"]
        if not run:
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=str(root))
        except subprocess.TimeoutExpired:
            errors.append(f"{rel}: --help timed out")
            continue
        if r.returncode != 0:
            tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or [""]
            errors.append(f"{rel}: --help exit {r.returncode}: {tail[0][:160]}")
        elif not (r.stdout or r.stderr).strip():
            errors.append(f"{rel}: --help printed nothing")
    return errors, notes


def doc_files(skill: Path) -> list[Path]:
    out = []
    for p in sorted(skill.rglob("*.md")):
        rel = p.relative_to(skill).as_posix()
        if rel.startswith("templates/") and rel not in DOC_EXTRA:
            continue
        out.append(p)
    return out


def check_placeholders(skill: Path, root: Path) -> list[str]:
    tdir = skill / "templates"
    if not tdir.is_dir():
        return []
    used: dict[str, str] = {}
    for p in sorted(tdir.rglob("*")):
        if p.is_file() and p.suffix.lower() in TEXT_EXT:
            try:
                text = read(p)
            except UnicodeDecodeError:
                continue
            for m in PLACEHOLDER.finditer(text):
                used.setdefault(m.group(1), p.relative_to(root).as_posix())
    documented: set[str] = set()
    registry = tdir / "placeholders.json"
    if registry.is_file():
        documented.update(json.loads(read(registry)).get("placeholders", {}))
    for d in doc_files(skill):
        documented.update(m.group(1) for m in PLACEHOLDER.finditer(read(d)))
    return [
        f"placeholder {{{{{name}}}}} used in {where} is not documented (add it to a docs table)"
        for name, where in sorted(used.items())
        if name not in documented
    ]


def check_skill(skill: Path, root: Path, run: bool, deep: bool) -> dict:
    errors: list[str] = []
    notes: list[str] = []
    md = skill / "SKILL.md"
    if not md.is_file():
        return {"skill": skill.name, "errors": ["SKILL.md missing"], "notes": []}
    text = read(md)
    fm, err = front_matter(text)
    if err:
        errors.append(err)
    else:
        if fm.get("name") != skill.name:
            errors.append(f"front matter name {fm.get('name')!r} must equal folder name {skill.name!r}")
        if len(fm.get("description", "")) < 40:
            errors.append("front matter description is missing or too short")
    n = len(text.splitlines())
    if n > MAX_SKILL_LINES:
        errors.append(f"SKILL.md has {n} lines, limit is {MAX_SKILL_LINES}")
    targets = [md]
    if deep:
        # examples/ describe another app's repository, so their paths are not ours
        targets += [p for p in doc_files(skill) if p != md and not p.relative_to(skill).as_posix().startswith("examples/")]
        targets += [root / n for n in ("README.md", "CONTRIBUTING.md") if (root / n).is_file()]
    errors += check_references(skill, root, targets)
    e, nn = check_help(skill, root, run)
    errors += e
    notes += nn
    errors += check_placeholders(skill, root)
    return {"skill": skill.name, "errors": errors, "notes": notes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="repository root")
    ap.add_argument("--no-run", action="store_true", help="do not execute scripts (static checks only)")
    ap.add_argument("--deep", action="store_true", help="also check README.md and docs/ references")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    skills_dir = root / "skills"
    skills = sorted(p for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []
    if not skills:
        print(json.dumps({"tool": "self_check", "ok": False, "error": f"no skills under {skills_dir}"}))
        return 2
    results = [check_skill(s, root, not args.no_run, args.deep) for s in skills]
    for r in results:
        for e in r["errors"]:
            print(f"{r['skill']}: {e}", file=sys.stderr)
        for n in r["notes"]:
            print(f"{r['skill']}: note: {n}", file=sys.stderr)
    failed = sum(len(r["errors"]) for r in results)
    print(json.dumps({"tool": "self_check", "ok": failed == 0, "skills": [r["skill"] for r in results], "errors": failed}, sort_keys=True))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
