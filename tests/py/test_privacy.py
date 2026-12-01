import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

SCAN = ROOT / "tests" / "pii_scan.py"
sys.path.insert(0, str(ROOT / "tests"))
import pii_scan  # noqa: E402


def scan_text(text: str, deny=()):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "a.md").write_text(text)
        old = os.environ.get("FBUX_PRIVACY_DENY")
        os.environ["FBUX_PRIVACY_DENY"] = ",".join(deny)
        try:
            return pii_scan.scan(Path(d))
        finally:
            if old is None:
                os.environ.pop("FBUX_PRIVACY_DENY", None)
            else:
                os.environ["FBUX_PRIVACY_DENY"] = old


class PiiScanTest(unittest.TestCase):
    def test_real_email_flagged(self):
        self.assertEqual(scan_text("contact jane.doe" + "@corp.io now")[0]["kind"], "email")

    def test_example_email_allowed(self):
        self.assertEqual(scan_text("contact jane@example.com and noreply@github.com"), [])

    def test_long_id_flagged(self):
        self.assertEqual(scan_text("TRN 1001" + "23456789012")[0]["kind"], "long-id")

    def test_14_and_16_digits_not_flagged(self):
        self.assertEqual(scan_text("10012345678901 and 1001234567890123"), [])

    def test_iban_flagged(self):
        self.assertTrue(any(f["kind"] == "iban" for f in scan_text("pay AE07" + "0331234567890123456 today")))

    def test_local_path_flagged(self):
        self.assertTrue(scan_text("see " + "/ho" + "me/alice/work")[0]["kind"] == "local-path")

    def test_session_flagged(self):
        self.assertTrue(scan_text("session_" + "01AbCdEfGhIjKlMn")[0]["kind"] == "session-id")

    def test_deny_term(self):
        self.assertEqual(scan_text("By Some Person", deny=["some person"])[0]["kind"], "deny-term")

    def test_pii_ok_marker(self):
        self.assertEqual(scan_text("jane" + "@corp.io pii-ok"), [])

    def test_repository_is_clean(self):
        r = subprocess.run([sys.executable, str(SCAN), "--root", str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
