import json
import unittest

from helpers import TEMPLATES

REQUIRED_CATEGORY = {"swarm", "provides", "needs", "metrics_needed", "health_checks", "components", "build_tasks"}
REQUIRED_TASK = {"id", "title", "files", "depends_on", "effort_days", "risk", "v15_fallback", "acceptance"}


class SchemaTest(unittest.TestCase):
    def test_schemas_are_valid_json(self):
        d = TEMPLATES / "contracts"
        files = sorted(d.glob("*.schema.json")) if d.is_dir() else []
        if not files:
            self.skipTest("contract schemas not built yet")
        for f in files:
            with self.subTest(file=f.name):
                s = json.loads(f.read_text())
                self.assertIsInstance(s, dict)

    def test_category_schema_names_required_keys(self):
        f = TEMPLATES / "contracts" / "category.schema.json"
        if not f.is_file():
            self.skipTest("category schema not built yet")
        text = f.read_text()
        for key in sorted(REQUIRED_CATEGORY | REQUIRED_TASK):
            with self.subTest(key=key):
                self.assertIn(f'"{key}"', text)


if __name__ == "__main__":
    unittest.main()
