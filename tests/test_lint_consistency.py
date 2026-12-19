import json, tempfile, unittest
import helpers
from helpers import make_report
import lint_report

COV = helpers.DEFAULTS["coverage.md"]
CHECKS = '{"viewport": [1280, 900], "styles": []}'
RUN = lambda ended="finished": json.dumps({"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": "local",
                                           "attended": True, "answers": {}, "timings": [], "ended": ended})
TITLE = helpers.TITLE

def lint(**files):
    with tempfile.TemporaryDirectory() as d:
        return "\n".join(lint_report.lint(make_report(d, **files)))

class Consistency(unittest.TestCase):
    def test_style_data_without_comparison_is_rejected(self):
        self.assertIn("compare_styles.py", lint(**{"evidence/main/home-checks-1280.json": CHECKS, "coverage.md": COV.split("\n\nConsistency")[0]}))

    def test_style_data_with_comparison_is_clean(self):
        out = lint(**{"evidence/main/home-checks-1280.json": CHECKS, "evidence/consistency.json": "{}", "coverage.md": COV.split("\n\nConsistency")[0]})
        self.assertNotIn("compare_styles", out)

    def test_no_style_data_needs_honest_line(self):
        out = lint(**{"coverage.md": COV.split("\n\nConsistency")[0]})
        self.assertIn("Consistency: Not verified:", out)

    def test_missing_coverage_file_does_not_crash(self):
        self.assertIn("missing file: coverage.md", lint(**{"coverage.md": None}))

    def test_honest_line_is_enough(self):
        self.assertNotIn("Consistency", lint())

class Replay(unittest.TestCase):
    PREV = "id,type,module,severity,confidence,title,where,source_file,evidence,found_by\nG-009,ux,Patients,Minor,Confirmed,Back clears the search,/patients,,x,ux\n"
    LOG = helpers.DEFAULTS["evidence/main/actions.log"]
    def report(self, rows):
        base = helpers.DEFAULTS["report.md"]
        return base.replace("## Summary", "## Summary", 1) + "\n## Earlier findings\n\n| Earlier ID | Title | Result |\n|---|---|---|\n" + rows

    def test_missing_table_is_rejected(self):
        self.assertIn("G-009", lint(**{"previous-findings.csv": self.PREV}))

    def test_still_open_with_replay_line_is_clean(self):
        out = lint(**{"previous-findings.csv": self.PREV, "report.md": self.report("| G-009 | Back clears the search | Still open |\n"),
                      "evidence/main/actions.log": self.LOG + "10:00:30 replay G-009 -> search still blank after Back\n"})
        self.assertNotIn("G-009", out)

    def test_result_without_replay_line_is_rejected(self):
        out = lint(**{"previous-findings.csv": self.PREV, "report.md": self.report("| G-009 | Back clears the search | Fixed |\n")})
        self.assertIn("replay G-009", out)

    def test_not_replayed_rejected_when_run_finished(self):
        out = lint(**{"previous-findings.csv": self.PREV, "report.md": self.report("| G-009 | Back clears the search | Not replayed: no time |\n")})
        self.assertIn("G-009", out); self.assertIn("finished", out)

    def test_not_replayed_allowed_when_run_interrupted(self):
        out = lint(**{"previous-findings.csv": self.PREV, "run.json": RUN("interrupted"),
                      "report.md": self.report("| G-009 | Back clears the search | Not replayed: run stopped |\n")})
        self.assertNotIn("G-009", out)

    def test_no_previous_file_means_no_gate(self):
        self.assertNotIn("Earlier findings", lint())

if __name__ == "__main__":
    unittest.main()
