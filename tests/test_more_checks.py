"""2.10.0: boundary values (inside empty-long), test-cases.md, and a Regressed result that must have been Fixed before."""
import csv, os, re, sys, tempfile, unittest
import helpers
from helpers import make_report
import lint_report, rounds, run_state, cases

LOG, REPORT = helpers.DEFAULTS["evidence/main/actions.log"], helpers.DEFAULTS["report.md"]
def lint(**files):
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))
REF = os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "references")
EARLIER = "\n## Earlier findings\n| Earlier ID | Title | Result |\n|---|---|---|\n| G-001 | Old | %s |\n"

class Boundary(unittest.TestCase):
    def test_boundary_name_counts_for_the_empty_long_check(self):
        log = re.sub(r"( T-\d+ s\d+ )empty-long\b", r"\1boundary", LOG)
        self.assertNotIn("empty-long", lint(**{"evidence/main/actions.log": log}))
    def test_the_guides_ask_for_min_and_max_values(self):
        for f in ("drill.md", "drill-android.md"):
            t = open(os.path.join(REF, f), encoding="utf-8").read().lower()
            self.assertIn("minimum", t, f); self.assertIn("maximum", t, f); self.assertIn("`boundary`", t, f)

class Cases(unittest.TestCase):
    def folder(self, **kw):
        d = tempfile.mkdtemp(); return make_report(d, **kw)
    def test_one_row_per_driven_stage_and_check(self):
        f = self.folder(); rows = cases.build(f)
        driven = sum(1 for _, sts in lint_report._tasks(open(os.path.join(f, "workflows.md")).read()) for _, st in sts if st == "Driven")
        self.assertEqual(len(rows), driven * 12)
        self.assertEqual(rows[0]["case"], "TC-T01-s1-measure")
    def test_result_and_detail_come_from_the_log(self):
        f = self.folder(); rows = {r["case"]: r for r in cases.build(f)}
        self.assertEqual(rows["TC-T01-s1-measure"]["result"], "Ran")
        self.assertTrue(rows["TC-T01-s1-measure"]["detail"])
    def test_a_skipped_check_shows_its_reason(self):
        log = "".join(l if " T-01 s2 keyboard " not in l else "10:09:00 T-01 s2 skipped keyboard: touch-only dialog\n" for l in LOG.splitlines(True))
        f = self.folder(**{"evidence/main/actions.log": log}); r = {x["case"]: x for x in cases.build(f)}["TC-T01-s2-keyboard"]
        self.assertEqual((r["result"], r["detail"]), ("Skipped", "touch-only dialog"))
    def test_a_stage_with_no_line_is_not_run(self):
        log = "".join(l for l in LOG.splitlines(True) if " T-01 s2 keyboard " not in l)
        f = self.folder(**{"evidence/main/actions.log": log}); self.assertEqual({x["case"]: x for x in cases.build(f)}["TC-T01-s2-keyboard"]["result"], "Not run")
    def test_writes_a_markdown_file_with_totals(self):
        f = self.folder(); cases.write(f); t = open(os.path.join(f, "test-cases.md"), encoding="utf-8").read()
        self.assertIn("| Case | Task | Stage | Check | Result | What happened |", t); self.assertRegex(t, r"Ran: \d+ · Skipped: \d+ · Not run: \d+")
    def test_pipes_in_log_text_do_not_break_the_table(self):
        log = LOG.replace("T-01 s1 measure -> ", "T-01 s1 measure -> a | b ", 1)
        f = self.folder(**{"evidence/main/actions.log": log}); cases.write(f)
        for line in open(os.path.join(f, "test-cases.md"), encoding="utf-8"):
            if line.startswith("| TC-"): self.assertEqual(len(re.findall(r"(?<!\\)\|", line)), 7, line)

class RegressedNeedsHistory(unittest.TestCase):
    FILES = lambda self, res, ledger: {"previous-findings.csv": "id,title\nG-001,Old\n", "evidence/main/actions.log": LOG + "10:09:00 replay G-001 -> bug is back\n",
                                       "report.md": REPORT + EARLIER % res, **({"findings-ledger.csv": ledger} if ledger else {})}
    HEAD = "round,run_id,id,title,kind,status\n"
    def test_regressed_without_a_fixed_round_is_refused(self):
        self.assertIn("Regressed needs", lint(**self.FILES("Regressed", None)))
        self.assertIn("Regressed needs", lint(**self.FILES("Regressed", self.HEAD + "1,a,G-001,Old,full,found\n")))
    def test_regressed_after_a_fixed_round_is_accepted(self):
        led = self.HEAD + "1,a,G-001,Old,full,found\n2,b,G-001,Old,full,fixed\n"
        self.assertNotIn("Regressed needs", lint(**self.FILES("Regressed", led)))

class FixedIsCheckedOnce(unittest.TestCase):
    HEAD = "round,run_id,id,title,kind,status\n"
    def carried(self, ledger):
        d = tempfile.mkdtemp(); open(os.path.join(d, "findings-ledger.csv"), "w").write(self.HEAD + ledger)
        open(os.path.join(d, "previous-findings.csv"), "w").write("id,title\nG-009,Other\n"); rounds.carry_over(d)
        return sorted(r["id"] for r in csv.DictReader(open(os.path.join(d, "previous-findings.csv"))))
    def test_a_finding_fixed_last_round_is_replayed_once_more(self):
        self.assertEqual(self.carried("1,a,G-001,Old,full,found\n2,b,G-001,Old,full,fixed\n2,b,G-009,Other,full,found\n"), ["G-001", "G-009"])
    def test_a_finding_fixed_twice_or_long_ago_is_not(self):
        self.assertEqual(self.carried("1,a,G-001,Old,full,found\n2,b,G-001,Old,full,fixed\n3,c,G-001,Old,full,fixed\n3,c,G-009,Other,full,found\n"), ["G-009"])
        self.assertEqual(self.carried("1,a,G-001,Old,full,found\n2,b,G-001,Old,full,fixed\n3,c,G-009,Other,full,found\n"), ["G-009"])

if __name__ == "__main__": unittest.main()
