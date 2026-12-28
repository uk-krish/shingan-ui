"""2.14.0 S6: a partly reviewed screen names the missing check, repeated cards are flagged, staging answers are printed, the cold read looks for contradictions."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_proof_lines import web, COV, REP
from test_lint_data import run
import helpers, readability_pack as rp
FULL = "| Reviewed | probe at 375 and 1280, states default and error, controls inspected, source: not given, tasks driven |"

class Partly(unittest.TestCase):
    def cov(self, note): return COV.replace(FULL, "| Partly reviewed | %s |" % note)
    def test_missing_names_one_of_the_five_checks(self):
        self.assertIn("one of: probe, states, controls, source, tasks", web(**{"coverage.md": self.cov("probe done; missing: some things")}))
        self.assertEqual(web(**{"coverage.md": self.cov("probe done; missing: states, the error state needs a failing server")}), "")

SECOND = helpers.CARD.replace("G-001", "G-002")
class Repeated(unittest.TestCase):
    CSV = helpers.DEFAULTS["findings.csv"]
    def two(self, title, page="Patients > New patient, /patients/new", extra=""):
        c = SECOND.replace(helpers.TITLE, title).replace("Patients > New patient, /patients/new", page)
        row = self.CSV.splitlines()[1].replace("G-001", "G-002").replace(helpers.TITLE, title)
        return web(**{"report.md": REP + "\n" + c, "findings.csv": self.CSV + row + "\n", "coverage.md": COV + extra})
    SAME = "Patient form loses typed details after going Back on the review step"
    def test_two_cards_that_say_the_same_thing_about_one_page(self):
        self.assertIn("G-001 and G-002 look like the same finding", self.two(self.SAME))
    def test_a_reason_line_keeps_both(self):
        self.assertEqual(self.two(self.SAME, extra="\nNot a repeat G-001 G-002: one is the button, one is the gesture\n"), "")
    def test_another_page_or_another_problem_is_fine(self):
        self.assertEqual(self.two(self.SAME, "Billing > New bill, /bills/new"), "")
        self.assertEqual(self.two("Phone field on the patient form accepts letters and saves them"), "")

class Answers(unittest.TestCase):
    ALLOW = {"allow_records": "yes", "notify": "no"}
    def test_a_staging_report_prints_the_answers(self):
        out = web(**{"run.json": run("staging", **self.ALLOW)})
        self.assertIn("Staging answers: allow_records yes, notify no, shared not answered", out)
    def test_the_right_line_is_clean_and_a_wrong_one_is_not(self):
        rep = lambda a: REP.replace("Stopped before", "Staging answers: %s\nStopped before" % a)
        self.assertEqual(web(**{"run.json": run("staging", **self.ALLOW), "report.md": rep("allow_records yes, notify no, shared not answered")}), "")
        self.assertIn("Staging answers:", web(**{"run.json": run("staging", **self.ALLOW), "report.md": rep("allow_records yes, notify no, shared no")}))
    def test_a_local_run_needs_no_line(self): self.assertNotIn("Staging answers", web())

class ColdRead(unittest.TestCase):
    def setUp(self): self.d = helpers.make_report(tempfile.mkdtemp())
    def test_the_reader_is_asked_for_contradictions(self): self.assertIn("Conflicts:", rp.pack(self.d)[0])
    def test_a_conflict_is_reported_and_none_is_clean(self):
        self.assertEqual(rp.conflicts("G-001\nFeature: x\nConflicts: none\n"), [])
        self.assertEqual(rp.conflicts("Conflicts: G-003 and G-007, one says contrast was not measured\n"), ["G-003 and G-007, one says contrast was not measured"])

if __name__ == "__main__": unittest.main()
