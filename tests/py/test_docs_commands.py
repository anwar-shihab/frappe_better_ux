"""Every command line in the docs must use only flags its script knows, and name scripts that exist."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPTS, SKILL

DOCS = [SKILL / "SKILL.md", SKILL / "README.md", ROOT / "README.md", SKILL / "docs" / "orchestration.md",
        SKILL / "docs" / "config.md", SKILL / "docs" / "phases.md", SKILL / "docs" / "troubleshooting.md"]
CMD = re.compile(r"^\s*(?:\$\s*)?(python3|node)\s+(?:\$SK/|\S*?/)?scripts/([A-Za-z0-9_]+\.(?:py|js))\b(.*)$")
FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")


def commands():
    for doc in DOCS:
        if not doc.is_file():
            continue
        fence = False
        for no, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                fence = not fence
                continue
            if not fence:
                continue
            m = CMD.match(line)
            if m:
                rest = re.sub(r"#.*$", "", m.group(3))
                yield doc.relative_to(ROOT).as_posix(), no, m.group(1), m.group(2), rest


class DocsCommandsTest(unittest.TestCase):
    def test_commands_use_known_scripts_and_flags(self):
        helps: dict[str, str] = {}
        seen = 0
        for doc, no, runner, name, rest in commands():
            seen += 1
            path = SCRIPTS / name
            self.assertTrue(path.is_file(), f"{doc}:{no}: no such script {name}")
            words = rest.split()
            sub = words[0] if words and not words[0].startswith(("-", "<", "$", '"')) else ""
            key = f"{name} {sub}".strip()
            if key not in helps:
                cmd = [sys.executable if runner == "python3" else "node", str(path)] + ([sub] if sub else []) + ["--help"]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                except FileNotFoundError:
                    self.skipTest("node not installed")
                helps[key] = r.stdout + r.stderr
                if sub and r.returncode != 0:  # not a sub-command: help of the script itself
                    r = subprocess.run(cmd[:-2] + ["--help"], capture_output=True, text=True, timeout=60)
                    helps[key] = r.stdout + r.stderr
            for flag in FLAG.findall(rest):
                self.assertIn(flag, helps[key], f"{doc}:{no}: {name} {sub} has no flag {flag}")
        self.assertGreater(seen, 20, "the docs should contain many script commands")


if __name__ == "__main__":
    unittest.main()
