"""Contract tests for the shared CLI rules in PLAN.md section 6, applied to every Python script present."""
import unittest

from helpers import SCRIPTS, run_py


class CliContractTest(unittest.TestCase):
    def test_every_script_has_help(self):
        if not SCRIPTS.is_dir():
            self.skipTest("no scripts yet")
        names = sorted(p.name for p in SCRIPTS.glob("*.py") if not p.name.startswith("_"))
        if not names:
            self.skipTest("no python scripts yet")
        for n in names:
            with self.subTest(script=n):
                r = run_py(n, "--help")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertTrue(r.stdout.strip())

    def test_unknown_flag_is_usage_error(self):
        if not SCRIPTS.is_dir():
            self.skipTest("no scripts yet")
        for p in sorted(SCRIPTS.glob("*.py")):
            if p.name.startswith("_"):
                continue
            with self.subTest(script=p.name):
                r = run_py(p.name, "--definitely-not-a-flag")
                self.assertEqual(r.returncode, 2)

    def test_scripts_do_not_import_third_party(self):
        allowed = {"yaml"}
        import re
        import sys
        std = set(sys.stdlib_module_names)
        if not SCRIPTS.is_dir():
            self.skipTest("no scripts yet")
        for p in sorted(SCRIPTS.glob("*.py")):
            for m in re.finditer(r"^(?:from|import)\s+([A-Za-z_][A-Za-z0-9_]*)", p.read_text(), re.M):
                top = m.group(1)
                local = (SCRIPTS / f"{top}.py").exists()
                with self.subTest(script=p.name, module=top):
                    self.assertTrue(top in std or top in allowed or local, f"{p.name} imports {top}")


if __name__ == "__main__":
    unittest.main()
