#!/usr/bin/env python3
"""Scan the repository for personal or real-looking data.

Flags: e-mail addresses (except example domains and no-reply addresses), 15-digit tax-id-like
numbers, IBAN-like strings, local user paths, session ids, and any string listed in the
environment variable FBUX_PRIVACY_DENY (comma separated, case-insensitive).
Append "pii-ok" in a line to allow it on purpose.

Exit: 0 clean, 1 findings, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache", "fbux-work", ".venv"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".woff", ".woff2", ".zip", ".gz"}
MAX_BYTES = 5_000_000

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9.])")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net", "users.noreply.github.com")
ALLOWED_EMAIL_PREFIXES = ("noreply@", "no-reply@")
# 15 digits not embedded in a longer digit run (UAE TRN length, also catches similar ids).
LONG_ID = re.compile(r"(?<![0-9])[0-9]{15}(?![0-9])")
IBAN = re.compile(r"\b[A-Z]{2}[0-9]{2}[A-Z0-9]{4}[0-9]{7}(?:[A-Z0-9]?){0,16}\b")
# Paths are assembled so this file does not match itself.
LOCAL_PATH = re.compile(r"(?:/ho" + r"me/[a-z_][a-z0-9_-]*/|/Us" + r"ers/[A-Za-z][A-Za-z0-9_-]*/|/ro" + r"ot/\.)")
SESSION = re.compile(r"(?:session_[0-9A-Za-z]{12,}|claude\.ai/code/session\S*)")


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.suffix.lower() in BINARY_EXT or path.stat().st_size > MAX_BYTES:
            continue
        yield path, rel


def deny_terms() -> list[str]:
    raw = os.environ.get("FBUX_PRIVACY_DENY", "")
    return [t.strip().lower() for t in raw.split(",") if t.strip()]


def scan_line(line: str, deny: list[str]) -> list[tuple[str, str]]:
    if "pii-ok" in line:
        return []
    hits: list[tuple[str, str]] = []
    for m in EMAIL.finditer(line):
        addr = m.group(0).lower()
        if addr.endswith(tuple("@" + d for d in ALLOWED_EMAIL_DOMAINS)):
            continue
        if addr.startswith(ALLOWED_EMAIL_PREFIXES):
            continue
        # JS decorators and scoped npm packages look like e-mails only without a dot; regex needs a dot.
        hits.append(("email", m.group(0)))
    for m in LONG_ID.finditer(line):
        hits.append(("long-id", m.group(0)))
    for m in IBAN.finditer(line):
        hits.append(("iban", m.group(0)))
    for m in LOCAL_PATH.finditer(line):
        hits.append(("local-path", m.group(0)))
    for m in SESSION.finditer(line):
        hits.append(("session-id", m.group(0)))
    low = line.lower()
    for term in deny:
        if term in low:
            hits.append(("deny-term", term))
    return hits


def scan(root: Path) -> list[dict]:
    deny = deny_terms()
    findings: list[dict] = []
    for path, rel in iter_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for no, line in enumerate(text.splitlines(), 1):
            for kind, value in scan_line(line, deny):
                findings.append({"file": rel.as_posix(), "line": no, "kind": kind, "match": value})
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="repository root")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(json.dumps({"ok": False, "error": f"not a directory: {root}"}))
        return 2
    findings = scan(root)
    for f in findings:
        print(f"{f['file']}:{f['line']}: {f['kind']}: {f['match']}", file=sys.stderr)
    print(json.dumps({"tool": "pii_scan", "ok": not findings, "findings": len(findings)}, sort_keys=True))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
