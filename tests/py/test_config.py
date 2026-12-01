import json
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES, run_py, script


class ConfigTest(unittest.TestCase):
    def setUp(self):
        script("fbux_config.py")

    def test_help(self):
        self.assertEqual(run_py("fbux_config.py", "--help").returncode, 0)

    def test_check_fixture_resolves_auto_and_is_deterministic(self):
        a = run_py("fbux_config.py", "check", "--config", str(FIXTURES / "fbux_acme.yaml"))
        b = run_py("fbux_config.py", "check", "--config", str(FIXTURES / "fbux_acme.yaml"))
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        conc = json.loads(a.stdout.strip().splitlines()[-1])["concurrency"]
        for key in ("per_workflow", "max_workflows"):
            self.assertIsInstance(conc[key], int, key)
            self.assertGreaterEqual(conc[key], 1, key)

    def test_missing_required_app_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.yaml"
            p.write_text("product: x\n")
            self.assertEqual(run_py("fbux_config.py", "check", "--config", str(p)).returncode, 2)

    def test_missing_file_exits_2(self):
        self.assertEqual(run_py("fbux_config.py", "check", "--config", "/nonexistent/fbux.yaml").returncode, 2)


if __name__ == "__main__":
    unittest.main()
