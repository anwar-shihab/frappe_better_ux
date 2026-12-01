import json
import re
import unittest

from helpers import TEMPLATES

PH = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\}\}")
FILL = {k: f"x_{k}" for k in (
    "app", "product", "prefix", "personas", "category", "category_label", "root", "target",
    "fallback", "reference_app", "project_rules", "module", "module_scrub")}


def fill(text: str) -> str:
    for k, v in FILL.items():
        text = text.replace("{{" + k + "}}", v)
    return text


class TemplateTest(unittest.TestCase):
    def setUp(self):
        if not TEMPLATES.is_dir():
            self.skipTest("templates not built yet")

    def test_frappe_json_parses_after_fill(self):
        files = sorted((TEMPLATES / "frappe").rglob("*.json"))
        if not files:
            self.skipTest("no frappe json templates yet")
        for f in files:
            with self.subTest(file=f.name):
                json.loads(fill(f.read_text()))

    def test_role_files_have_output_section_and_word_cap(self):
        files = sorted((TEMPLATES / "roles").glob("*.md"))
        if not files:
            self.skipTest("no role templates yet")
        for f in files:
            text = f.read_text()
            with self.subTest(file=f.name):
                self.assertRegex(text, r"(?im)^#+\s*Output")
                self.assertRegex(text, r"(?i)word cap:?\s*\d+")


if __name__ == "__main__":
    unittest.main()
