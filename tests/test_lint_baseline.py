import tempfile, unittest
from helpers import make_report
import lint_report

class Baseline(unittest.TestCase):
    def test_clean_folder_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(lint_report.lint(make_report(d)), [])

    def test_override_deletes_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("missing file: findings.csv", lint_report.lint(make_report(d, **{"findings.csv": None})))

if __name__ == "__main__":
    unittest.main()
