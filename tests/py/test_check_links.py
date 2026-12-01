import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

sys.path.insert(0, str(ROOT / "tests"))
import check_links  # noqa: E402


class LinkTest(unittest.TestCase):
    def make(self, files):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for name, text in files.items():
            p = Path(d.name) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        return Path(d.name)

    def test_ok_and_external(self):
        r = self.make({"a.md": "[b](b.md#title) [x](https://example.com/x) `[n](nope.md)`\n", "b.md": "# Title\n"})
        self.assertEqual(check_links.check(r), [])

    def test_missing_file(self):
        r = self.make({"a.md": "[b](nope.md)\n"})
        self.assertEqual(len(check_links.check(r)), 1)

    def test_missing_anchor(self):
        r = self.make({"a.md": "[b](b.md#absent)\n", "b.md": "# Title\n"})
        self.assertEqual(len(check_links.check(r)), 1)

    def test_code_fence_ignored(self):
        r = self.make({"a.md": "```\n[b](nope.md)\n```\n"})
        self.assertEqual(check_links.check(r), [])

    def test_repository(self):
        self.assertEqual(check_links.check(ROOT), [])


if __name__ == "__main__":
    unittest.main()
