import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

SELF_CHECK = ROOT / "scripts" / "self_check.py"

GOOD_SKILL = """---
name: demo
description: >-
  A demo skill used by the self check unit test, long enough to count.
---
# Demo
Run `python3 scripts/tool.py --help`. See [guide](docs/guide.md) and `references/ref.md`.
"""
TOOL = "import argparse\nap = argparse.ArgumentParser(description='demo')\nap.parse_args()\n"


def make_repo(tmp: Path, skill_md=GOOD_SKILL, tool=TOOL, template="Hello {{app}}\n", doc="Placeholder {{app}}.\n"):
    s = tmp / "skills" / "demo"
    (s / "scripts").mkdir(parents=True)
    (s / "docs").mkdir()
    (s / "references").mkdir()
    (s / "templates").mkdir()
    (s / "SKILL.md").write_text(skill_md)
    (s / "scripts" / "tool.py").write_text(tool)
    (s / "docs" / "guide.md").write_text(doc)
    (s / "references" / "ref.md").write_text("# Ref\n")
    (s / "templates" / "t.txt").write_text(template)
    return tmp


def run(root: Path, *extra: str):
    r = subprocess.run([sys.executable, str(SELF_CHECK), "--root", str(root), *extra],
                       capture_output=True, text=True)
    return r, json.loads(r.stdout.strip().splitlines()[-1])


class SelfCheckTest(unittest.TestCase):
    def test_pass(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(make_repo(Path(d)))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out["ok"])

    def test_missing_reference(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_repo(Path(d), skill_md=GOOD_SKILL + "Also `docs/missing.md`.\n")
            r, out = run(root)
            self.assertEqual(r.returncode, 1)
            self.assertIn("docs/missing.md", r.stderr)

    def test_script_without_help(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(make_repo(Path(d), tool="print('hi')\n"))
            self.assertEqual(r.returncode, 1)
            self.assertIn("--help", r.stderr)

    def test_undocumented_placeholder(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(make_repo(Path(d), template="Hello {{app}} {{secret_new}}\n"))
            self.assertEqual(r.returncode, 1)
            self.assertIn("secret_new", r.stderr)

    def test_front_matter_must_be_line_one(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(make_repo(Path(d), skill_md="\n" + GOOD_SKILL))
            self.assertEqual(r.returncode, 1)

    def test_name_must_match_folder(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(make_repo(Path(d), skill_md=GOOD_SKILL.replace("name: demo", "name: other")))
            self.assertEqual(r.returncode, 1)

    def test_no_skills_is_usage_error(self):
        with tempfile.TemporaryDirectory() as d:
            r, out = run(Path(d))
            self.assertEqual(r.returncode, 2)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_repo(Path(d))
            a, _ = run(root)
            b, _ = run(root)
            self.assertEqual(a.stdout, b.stdout)


if __name__ == "__main__":
    unittest.main()
