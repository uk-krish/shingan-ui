"""Gaps a real run showed (a six-round replay of one app): hidden skips, vanished findings, a stop rule fooled by replays."""
import csv, os, subprocess, sys, tempfile, unittest
from datetime import datetime
import helpers
from helpers import make_report
import lint_report, rounds, run_state

D = helpers.DEFAULTS; REPORT = D["report.md"]; LOG = D["evidence/main/actions.log"]; COV = D["coverage.md"]

def lint(**files):
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))

def skip_all(log, stage="s2"):  # turn every check line of one stage into 'skipped <check>: <reason>'
    out = []
    for l in log.splitlines(True):
        p = l.split(" ", 3)
        if len(p) > 3 and p[1] == "T-01" and p[2] == stage and p[3].split(" ")[0] not in ("skipped", "open"):
            out.append("%s T-01 %s skipped %s: not needed here\n" % (p[0], stage, p[3].split(" ")[0]))
        else: out.append(l)
    return "".join(out)

class SkipDisclosure(unittest.TestCase):
    def test_default_is_clean(self): self.assertEqual(lint(), "")
    def test_the_skip_count_is_required(self):
        self.assertIn("report.md: add the line 'Checks skipped: 0 of 24'", lint(**{"report.md": REPORT.replace("Checks skipped: 0 of 24\n", "")}))
    def test_a_wrong_count_is_rejected(self):
        self.assertIn("'Checks skipped: 0 of 24'", lint(**{"report.md": REPORT.replace("Checks skipped: 0 of 24", "Checks skipped: 3 of 24")}))
    def test_deep_with_most_checks_skipped_is_not_deep(self):
        out = lint(**{"evidence/main/actions.log": skip_all(skip_all(LOG, "s1"), "s2"), "report.md": REPORT.replace("Checks skipped: 0 of 24", "Checks skipped: 24 of 24")})
        self.assertIn("Deep skipped 24 of 24 checks", out)
    def test_a_charter_run_may_skip_and_says_how_many(self):
        rep = REPORT.replace("Checks skipped: 0 of 24", "Checks skipped: 24 of 24").replace("Skill:", "Charter: replay the open findings\nSkill:", 1)
        self.assertEqual(lint(**{"evidence/main/actions.log": skip_all(skip_all(LOG, "s1"), "s2"), "report.md": rep}), "")

class DeepSizes(unittest.TestCase):
    def test_deep_needs_the_768_probe(self):
        log = "".join(l for l in LOG.splitlines(True) if "768px" not in l)
        self.assertIn("Deep needs probe lines at 375, 768 and 1280", lint(**{"evidence/main/actions.log": log}))
    def test_not_verified_line_clears_it(self):
        log = "".join(l for l in LOG.splitlines(True) if "768px" not in l)
        cov = COV + "\nSizes: Not verified: the browser tool could not resize\n"
        self.assertNotIn("Deep needs probe", lint(**{"evidence/main/actions.log": log, "coverage.md": cov}))
    def test_charter_run_is_exempt(self):
        log = "".join(l for l in LOG.splitlines(True) if "768px" not in l)
        self.assertNotIn("Deep needs probe", lint(**{"evidence/main/actions.log": log, "report.md": REPORT.replace("Skill:", "Charter: one task\nSkill:", 1)}))

class StopRule(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.minute = 0
    def run_round(self, ids, focused=False, fixed=()):
        self.minute += 1
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 10, self.minute, 0))
        with open(os.path.join(self.d, "findings.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "title"]); [w.writerow([i, "Title " + i]) for i in ids]
        rep = "# R\n" + ("Charter: replay\n" if focused else "") + "\n## Earlier findings\n| Earlier ID | Title | Result |\n|---|---|---|\n" + "".join("| %s | Title %s | Fixed |\n" % (i, i) for i in fixed)
        open(os.path.join(self.d, "report.md"), "w").write(rep)
        s = rounds.update(self.d); run_state.end(self.d, "finished"); return s

    def test_replays_cannot_meet_the_stop_rule(self):
        self.run_round(["G-001", "G-002"])
        self.run_round(["G-001", "G-002"], focused=True)
        s = self.run_round(["G-001", "G-002"], focused=True)
        self.assertFalse(s["stop"]); self.assertIn("focused", s["next"])

    def test_two_full_rounds_with_nothing_new_still_stop(self):
        self.run_round(["G-001"]); self.run_round(["G-001"]); s = self.run_round(["G-001"])
        self.assertTrue(s["stop"])

    def test_a_focused_round_between_does_not_hide_a_quiet_pair(self):
        self.run_round(["G-001"]); self.run_round(["G-001"]); self.run_round(["G-001"], focused=True); s = self.run_round(["G-001"])
        self.assertTrue(s["stop"])

    def test_fixed_findings_are_recorded_and_not_counted_as_found(self):
        self.run_round(["G-001", "G-002"]); self.run_round(["G-002"], fixed=["G-001"])
        rows = rounds._read(os.path.join(self.d, "findings-ledger.csv"))
        self.assertEqual([(r["round"], r["id"], r["status"]) for r in rows if r["round"] == "2"], [("2", "G-002", "found"), ("2", "G-001", "fixed")])

class NothingVanishes(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.minute = 0
    def go(self, ids, fixed=()):
        self.minute += 1
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 10, self.minute, 0))
        with open(os.path.join(self.d, "findings.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "title"]); [w.writerow([i, "Title " + i]) for i in ids]
        open(os.path.join(self.d, "report.md"), "w").write("# R\n\n## Earlier findings\n| Earlier ID | Title | Result |\n|---|---|---|\n" + "".join("| %s | Title %s | Fixed |\n" % (i, i) for i in fixed))
        rounds.update(self.d); run_state.end(self.d, "finished")
    def prev(self): return sorted(r["id"] for r in csv.DictReader(open(os.path.join(self.d, "previous-findings.csv"))))

    def test_an_open_finding_that_a_round_did_not_list_is_replayed_next_time(self):
        self.go(["G-001", "G-002", "G-003"])
        self.go(["G-002"])  # a narrowed round: G-001 and G-003 were not replayed
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 11, 0, 0))
        self.assertEqual(self.prev(), ["G-001", "G-002", "G-003"])

    def test_a_fixed_finding_is_replayed_once_more_then_dropped(self):
        self.go(["G-001", "G-002"]); self.go(["G-002"], fixed=["G-001"])
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 11, 0, 0))
        self.assertEqual(self.prev(), ["G-001", "G-002"])  # fixed last round: checked once more, so a Regressed result is possible
        self.go(["G-002"], fixed=["G-001"])                # confirmed Fixed again
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 12, 0, 0))
        self.assertEqual(self.prev(), ["G-002"])

    def test_no_ledger_means_no_change(self):
        open(os.path.join(self.d, "findings.csv"), "w").write("id,title\nG-001,A\n")
        run_state.init(self.d, "local", "all", True, None, datetime(2026, 12, 20, 11, 0, 0))
        self.assertEqual(self.prev(), ["G-001"])

class IsolatedMode(unittest.TestCase):
    def test_lint_runs_with_python_dash_I(self):  # -I hides the script folder from the import path
        with tempfile.TemporaryDirectory() as d:
            f = make_report(d)
            r = subprocess.run([sys.executable, "-I", lint_report.__file__, f], capture_output=True, text=True)
        self.assertEqual((r.returncode, "Traceback" in r.stderr), (0, False), r.stderr[-300:])

if __name__ == "__main__": unittest.main()
