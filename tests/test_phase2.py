import json, os, tempfile, unittest
import helpers
from helpers import make_report
import lint_report

LOG = helpers.DEFAULTS["evidence/main/actions.log"]
WF = helpers.DEFAULTS["workflows.md"]
REPORT = helpers.DEFAULTS["report.md"]

def lint(**files):
    with tempfile.TemporaryDirectory() as d:
        return "\n".join(lint_report.lint(make_report(d, **files)))

def without(log, task_stage, check): return "".join(l for l in log.splitlines(True) if not l.split(" ", 1)[1].startswith("%s %s " % (task_stage[0], task_stage[1]) + check + " "))

class TwelveChecks(unittest.TestCase):
    def test_all_twelve_pass(self): self.assertEqual(lint(), "")

    def test_missing_check_named(self):
        out = lint(**{"evidence/main/actions.log": without(LOG, ("T-01", "s2"), "refresh")})
        self.assertIn("T-01: stage '2 Save' is Driven but the log has no line for: refresh", out)

    def test_one_log_line_per_stage_is_not_enough(self):
        out = lint(**{"evidence/main/actions.log": "10:00:00 open http://localhost:3000/ at 1280px light\n10:00:05 T-01 s1 result -> ok\n10:00:09 T-01 s2 result -> ok\n"})
        self.assertIn("stage '1 Fill the form' is Driven but the log has no line for: measure, back-next", out)

    def test_skipped_with_reason_counts(self):
        log = without(LOG, ("T-01", "s2"), "search-back") + "10:01:00 T-01 s2 skipped search-back: no search box on this stage\n"
        self.assertEqual(lint(**{"evidence/main/actions.log": log, "report.md": REPORT.replace("Checks skipped: 0 of 24", "Checks skipped: 1 of 24")}), "")

    def test_skipped_without_reason_does_not_count(self):
        log = without(LOG, ("T-01", "s2"), "search-back") + "10:01:00 T-01 s2 skipped search-back:\n"
        self.assertIn("no line for: search-back", lint(**{"evidence/main/actions.log": log}))

    def test_any_cancel_way_counts(self):
        log = without(LOG, ("T-01", "s2"), "cancel-button") + "10:01:00 T-01 s2 escape -> dialog closed, warning shown\n"
        self.assertEqual(lint(**{"evidence/main/actions.log": log}), "")

    def test_stopped_stage_needs_no_drill(self):
        wf = WF.replace("| 2 Save | Driven | evidence/main/actions.log | saved |", "| 2 Save | Stopped by rule: stop-before | none | not pressed |")
        rep = REPORT.replace("Stopped before the final button: 0", "Stopped before the final button: 1").replace("Checks skipped: 0 of 24", "Checks skipped: 0 of 12")
        run = json.dumps({"run_id": "x", "tag": "SHINGAN-TEST-x", "scope": "all", "host": "local", "attended": True, "answers": {}, "timings": [], "ended": "finished"})
        self.assertEqual(lint(**{"workflows.md": wf, "report.md": rep, "run.json": run, "evidence/main/actions.log": without(LOG, ("T-01", "s2"), "")}), "")

class CoverageMatchesLog(unittest.TestCase):
    def test_reviewed_needs_probe_lines_in_the_log(self):
        out = lint(**{"evidence/main/actions.log": "".join(l for l in LOG.splitlines(True) if " probe " not in l)})
        self.assertIn("is Reviewed but actions.log has no 'probe' line at 375px", out)
        self.assertIn("is Reviewed but actions.log has no 'probe' line at 1280px", out)

    def test_probe_lines_clear_it(self):
        self.assertNotIn("is Reviewed but", lint())

    def test_negative_prose_is_rejected(self):
        cov = helpers.DEFAULTS["coverage.md"].replace("probe at 375 and 1280, states default and error, controls inspected, source: not given, tasks driven", "no probe was run, no state was seen, no control was opened, source: not given, no task was driven")
        out = lint(**{"coverage.md": cov})
        self.assertIn("says it did not do 'probe'", out)

    def test_source_not_given_is_fine(self):
        self.assertNotIn("did not do", lint())

class StoppedCount(unittest.TestCase):
    STOP = WF.replace("| 2 Save | Driven | evidence/main/actions.log | saved |", "| 2 Save | Stopped by rule: stop-before | none | not pressed |")

    def test_line_required(self):
        out = lint(**{"report.md": REPORT.replace("Stopped before the final button: 0\n", "")})
        self.assertIn("completion line must be followed by 'Stopped before the final button: 0'", out)

    def test_count_must_match_workflows(self):
        out = lint(**{"workflows.md": self.STOP})
        self.assertIn("'Stopped before the final button: 1'", out)

class Needs(unittest.TestCase):
    def wf(self, *heads):
        body = "| Stage | Status | Evidence | Note |\n|---|---|---|---|\n| 1 Open | Driven | evidence/main/actions.log | x |\n"
        return "# Tasks\n\n" + "\n".join("## %s\n%s" % (h, body) for h in heads)
    A = "T-01 Register a patient (role: Front desk, entry: /patients/new)"
    def test_needs_is_not_part_of_the_entry(self):
        m = lint_report.TASK_HEAD.match("## T-14 Verify (role: Front desk, entry: /eligibility, needs: T-01, T-02)")
        self.assertEqual((m.group(4), m.group(5)), ("/eligibility", "T-01, T-02"))

    def test_missing_task_rejected(self):
        wf = self.wf(self.A, "T-02 Verify (role: Front desk, entry: /v, needs: T-09)")
        self.assertIn("T-02 needs T-09, which is not in workflows.md", "\n".join(lint_report.workflow_problems(wf)))

    def test_needed_task_must_come_first(self):
        wf = self.wf("T-02 Verify (role: Front desk, entry: /v, needs: T-01)", self.A)
        self.assertIn("T-02 needs T-01, which comes later; list and drive it first", "\n".join(lint_report.workflow_problems(wf)))

    def test_loop_rejected(self):
        wf = self.wf("T-01 A (role: r, entry: /a, needs: T-02)", "T-02 B (role: r, entry: /b, needs: T-01)")
        self.assertIn("loop", "\n".join(lint_report.workflow_problems(wf)))

    def test_good_order_is_clean(self):
        wf = self.wf(self.A, "T-02 Verify (role: Front desk, entry: /v, needs: T-01)")
        self.assertEqual(lint_report.workflow_problems(wf), [])

class RuleLookup(unittest.TestCase):
    RULES = "# Rules\n\n## T-01 Register a patient\n- The new patient shows in the list (yours)\n- Phone is required (guessed)\n"
    def card(self, found, conf="Confirmed"):
        c = helpers.CARD.replace("workflow pass, data-lost", found)
        return REPORT.replace(helpers.CARD, c)

    def test_wrong_result_must_cite_a_rule(self):
        out = lint(**{"rules.md": self.RULES, "report.md": self.card("workflow pass, wrong-result")})
        self.assertIn("G-001: a wrong-result card must cite its rule in Found by", out)

    def test_guessed_rule_cannot_be_confirmed(self):
        out = lint(**{"rules.md": self.RULES, "report.md": self.card("workflow pass, wrong-result, rule T-01 #2")})
        self.assertIn("G-001: rule T-01 #2 is (guessed); a broken guessed rule cannot be Confirmed", out)

    def test_yours_rule_can_be_confirmed(self):
        out = lint(**{"rules.md": self.RULES, "report.md": self.card("workflow pass, wrong-result, rule T-01 #1")})
        self.assertNotIn("wrong-result", out); self.assertNotIn("guessed", out)

    def test_unknown_rule_rejected(self):
        out = lint(**{"rules.md": self.RULES, "report.md": self.card("workflow pass, wrong-result, rule T-01 #7")})
        self.assertIn("G-001: rule T-01 #7 is not in rules.md", out)

if __name__ == "__main__": unittest.main()
