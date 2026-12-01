"""Tests for scripts/index_shots.py (gallery builder). Fictional data only."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "frappe-better-ux" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import index_shots as ix  # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")


def make(root: Path):
    (root / "status").mkdir(parents=True)
    rows = []
    for lane, ver, state, rel in [("l1", "v16", "new_empty", "screens/real/l1/v16/l1_01_new_empty.png"),
                                  ("l1", "v15", "new_empty", "screens/real/l1/v15/l1_01_new_empty.png"),
                                  ("p1", "v16", "proposed", "screens/proposed/p1/mock.png"),
                                  ("l1", "v16", "gone", "screens/real/l1/v16/missing.png")]:
        f = root / rel
        if state != "gone":
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(PNG)
        rows.append({"lane": lane, "path": str(f), "state": state, "title": f"<b>{state}</b>", "version": ver, "ts": "t"})
    rows.append(rows[0] | {"title": "newer line wins"})
    rows_text = "\n".join(json.dumps(r) for r in rows) + "\nnot json\n"
    (root / "status" / "screenshots.jsonl").write_text(rows_text)


class IndexShotsTest(unittest.TestCase):
    def test_gallery(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make(root)
            out = root / "screens" / "index.html"
            outs = []
            for _ in range(2):
                r = subprocess.run([sys.executable, str(SCRIPTS / "index_shots.py"), "--register", str(root / "status/screenshots.jsonl"),
                                    "--out", str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                outs.append(out.read_bytes())
            self.assertEqual(outs[0], outs[1])
            stats = json.loads(r.stdout)
            self.assertEqual((stats["shots"], stats["missing"], stats["proposed"], stats["lanes"], stats["bad_lines"]), (3, 1, 1, 2, 1))
            html = out.read_text()
            self.assertIn(ix.PROPOSED_LABEL, html)
            self.assertIn('src="real/l1/v16/l1_01_new_empty.png"', html)
            self.assertIn("newer line wins", html)
            self.assertNotIn("<b>", html)  # titles are escaped
            self.assertLess(html.index("l1 <span"), html.index("p1 <span"))

    def test_compare(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make(root)
            for side, names in (("before", ["a.png", "b.png"]), ("after", ["b.png", "c.png"])):
                (root / side).mkdir()
                for n in names:
                    (root / side / n).write_bytes(PNG)
            r = subprocess.run([sys.executable, str(SCRIPTS / "index_shots.py"), "--register", str(root / "status/screenshots.jsonl"),
                                "--out", str(root / "i.html"), "--compare", str(root / "before"), str(root / "after")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["compare"], {"new": 1, "pairs": 1, "removed": 1})

    def test_missing_register(self):
        r = subprocess.run([sys.executable, str(SCRIPTS / "index_shots.py"), "--register", "/nope", "--out", "/tmp/x.html"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
