import json, tempfile, unittest
import helpers
from helpers import make_report
import ledger, lint_report

LOG = helpers.DEFAULTS["evidence/main/actions.log"]
FINAL = LOG + '10:00:10 T-01 s2 final "Save" -> saved message shown\n'

def run(host="local", **answers):
    return json.dumps({"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": host,
                       "attended": True, "answers": answers, "timings": [], "ended": "finished"})

def records(deleted="no", task="T-01", stage="s2"):
    return ledger.HEADER + "| D-01 | %s | %s | Patient SHINGAN-TEST-20261219-1805 | Patients list | SHINGAN-TEST-20261219-1805 | press Delete | %s |\n" % (task, stage, deleted)

def lint(**files):
    with tempfile.TemporaryDirectory() as d:
        return "\n".join(lint_report.lint(make_report(d, **files)))

class Data(unittest.TestCase):
    def test_final_without_ledger_row(self):
        self.assertIn("final press T-01 s2 has no row in created-records.md", lint(**{"evidence/main/actions.log": FINAL, "run.json": run(disposable="yes")}))

    def test_delete_needs_marked_row(self):
        log = FINAL + "10:00:20 T-01 s2 delete D-01 -> gone from list\n"
        out = lint(**{"evidence/main/actions.log": log, "run.json": run(disposable="yes"), "created-records.md": records()})
        self.assertIn("delete D-01 has no row marked 'yes (app Delete)' in created-records.md", out)

    def test_local_final_needs_disposable_answer(self):
        self.assertIn("final button pressed without the check-screen answer", lint(**{"evidence/main/actions.log": FINAL, "created-records.md": records()}))

    def test_staging_final_needs_allow_records(self):
        out = lint(**{"evidence/main/actions.log": FINAL, "created-records.md": records(), "run.json": run("staging", disposable="yes")})
        self.assertIn("final button pressed without the check-screen answer", out)

    def test_guessed_rule_cannot_be_confirmed(self):
        rep = helpers.DEFAULTS["report.md"].replace("**Status:** Seen running in the app", "**Status:** Seen running in the app; rule drafted by the skill, not confirmed by you")
        self.assertIn("G-001: a broken rule drafted by the skill cannot be Confirmed", lint(**{"report.md": rep}))

    def test_rules_md_needs_origin(self):
        rules = "# Rules\n\n## T-01 Register a patient\n- The new patient shows in the list (yours)\n- Phone is required\n"
        out = lint(**{"rules.md": rules})
        self.assertIn("rules.md T-01: rule 'Phone is required' must end with (yours) or (guessed)", out)
        self.assertNotIn("shows in the list", out)

    def test_checked_row_needs_evidence(self):
        cov = helpers.DEFAULTS["coverage.md"] + "\n## Checked, no problem found\n| Task | Stage or rule | What was checked | Result | Evidence |\n|---|---|---|---|---|\n| T-01 | Save | saved message | shown | none |\n"
        self.assertIn("coverage.md: checked row 'T-01 Save' has no evidence", lint(**{"coverage.md": cov}))

    def test_clean_run_with_final_and_ledger(self):
        self.assertEqual(lint(**{"evidence/main/actions.log": FINAL, "created-records.md": records(), "run.json": run(disposable="yes")}), "")

if __name__ == "__main__":
    unittest.main()

class ReviewFixes(unittest.TestCase):
    def test_run_json_not_an_object(self):  # C1
        out = lint(**{"evidence/main/actions.log": FINAL, "created-records.md": records(), "run.json": "[]"})
        self.assertIn("run.json missing or unreadable", out)

    def test_answers_not_an_object(self):  # C1
        bad = json.dumps({"run_id": "x", "tag": "t", "host": "local", "answers": [], "ended": "finished"})
        out = lint(**{"evidence/main/actions.log": FINAL, "created-records.md": records(), "run.json": bad})
        self.assertIn("final button pressed without the check-screen answer", out)

    def test_ledger_stage_number_forms_match(self):  # I2
        for stage in ("3", "3 Save", "s3"):
            log = LOG + '10:00:10 T-01 s3 final "Save" -> saved\n'
            out = lint(**{"evidence/main/actions.log": log, "created-records.md": records(stage=stage), "run.json": run(disposable="yes")})
            self.assertNotIn("has no row in created-records.md", out, stage)

class Phase1Safety(unittest.TestCase):
    FILES = lambda self, host, **a: {"evidence/main/actions.log": FINAL, "created-records.md": records(), "run.json": run(host, **a)}
    ALLOW = {"allow_records": "yes", "notify": "no", "shared": "no"}

    def test_staging_press_needs_all_three_answers(self):
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Staging answers: allow_records yes, notify no, shared no\nStopped before")
        self.assertEqual(lint(**dict(self.FILES("staging", **self.ALLOW), **{"report.md": rep})), "")
        for drop in ("allow_records", "notify", "shared"):
            a = dict(self.ALLOW); del a[drop]
            self.assertIn("final button pressed without the check-screen answer", lint(**self.FILES("staging", **a)), drop)

    def test_staging_notify_yes_or_shared_yes_blocks_the_press(self):
        for k in ("notify", "shared"):
            a = dict(self.ALLOW); a[k] = "yes"
            self.assertIn("final button pressed", lint(**self.FILES("staging", **a)), k)

    def test_local_press_does_not_need_notify(self):
        self.assertEqual(lint(**self.FILES("local", disposable="yes")), "")

    def stop_files(self, host, reason, **a):
        wf = helpers.DEFAULTS["workflows.md"].replace("| 2 Save | Driven | evidence/main/actions.log | saved |", "| 2 Save | Stopped by rule: %s | none | not pressed |" % reason)
        return {"workflows.md": wf, "run.json": run(host, **a)}

    def test_stop_reason_must_fit_the_answers(self):
        bad = lint(**self.stop_files("local", "database not confirmed disposable", disposable="yes"))
        self.assertIn("does not fit the check-screen answers", bad)
        self.assertNotIn("does not fit", lint(**self.stop_files("local", "database not confirmed disposable")))
        self.assertIn("does not fit", lint(**self.stop_files("staging", "staging data not allowed", **self.ALLOW)))
        self.assertNotIn("does not fit", lint(**self.stop_files("staging", "staging data not allowed", allow_records="no", notify="no", shared="no")))
        self.assertNotIn("does not fit", lint(**self.stop_files("staging", "would notify a real person", notify="yes")))
        self.assertNotIn("does not fit", lint(**self.stop_files("local", "stop-before", disposable="yes")))

    def test_pending_row_on_a_finished_run_fails(self):
        rec = records().replace("| no |\n", "| no | pending |\n")
        out = lint(**{"evidence/main/actions.log": FINAL, "created-records.md": rec, "run.json": run(disposable="yes")})
        self.assertIn("D-01 is still pending", out)
        ok = lint(**{"evidence/main/actions.log": FINAL, "created-records.md": rec, "run.json": run(disposable="yes").replace('"finished"', '"interrupted"')})
        self.assertNotIn("still pending", ok)
