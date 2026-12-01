import unittest
from pathlib import Path

from helpers import FIXTURES, SKILL, run_py, script


class SwarmkitTest(unittest.TestCase):
    def setUp(self):
        script("swarmkit.py")

    def test_help(self):
        self.assertEqual(run_py("swarmkit.py", "--help").returncode, 0)

    def test_validate_detects_cycle(self):
        f = FIXTURES / "units_cycle.yaml"
        r = run_py("swarmkit.py", "validate", "--units", str(f))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_validate_detects_duplicate_output(self):
        f = FIXTURES / "units_dup_output.yaml"
        r = run_py("swarmkit.py", "validate", "--units", str(f))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_validate_accepts_good_units(self):
        f = FIXTURES / "units_ok.yaml"
        r = run_py("swarmkit.py", "validate", "--units", str(f))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_example_units_validate(self):
        ex = SKILL / "examples" / "uae_tax"
        r = run_py("swarmkit.py", "validate", "--config", str(ex / "fbux.yaml"), "--units", str(ex / "units.yaml"),
                   "--root", "/tmp/fbux-example-root")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_validate_picks_up_config_in_cwd(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "fbux.yaml").write_text((FIXTURES / "fbux_acme.yaml").read_text())
            r = run_py("swarmkit.py", "init", cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = run_py("swarmkit.py", "plan", cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = run_py("swarmkit.py", "validate", cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = run_py("swarmkit.py", "waves", cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("no build_tasks", r.stderr)


if __name__ == "__main__":
    unittest.main()
