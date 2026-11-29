import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scripts.readme_agent as agent


class ReadmeAgentTests(unittest.TestCase):
    def test_validate_accepts_required_documentation(self):
        readme = Path("README.md").read_text(encoding="utf-8")
        errors = agent.validate(readme)
        self.assertNotIn("missing required heading: ## Run the R&D interface", errors)

    def test_update_layout_is_complete(self):
        readme = "## Layout\n\n```text\nold\n```\n"
        updated = agent.update_layout(readme)
        self.assertIn("src/ui_app.py", updated)
        self.assertIn("scripts/readme_agent.py", updated)

    def test_validate_reports_missing_heading(self):
        with tempfile.TemporaryDirectory():
            readme = "# Minimal\n"
            errors = agent.validate(readme)
        self.assertTrue(any("missing required heading" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
