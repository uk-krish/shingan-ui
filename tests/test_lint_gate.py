import json, tempfile, unittest
import helpers
from helpers import make_report
import lint_report

def wf(*stages, task="T-01 Register a patient (role: Front desk, entry: /patients/new)"):
    rows = "".join("| %s | %s | %s | note |\n" % (name, st, "evidence/main/actions.log" if st == "Driven" else "none") for name, st in stages)
    return "# Tasks\n\n## %s\n| Stage | Status | Evidence | Note |\n|---|---|---|---|\n%s" % (task, rows)

def run(ended="finished"):
    return json.dumps({"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": "local",
                       "attended": True, "answers": {}, "timings": [], "ended": ended})

LOG = helpers.DEFAULTS["evidence/main/actions.log"]

def lint(**files):
    with tempfile.TemporaryDirectory() as d:
        return "\n".join(lint_report.lint(make_report(d, **files)))

class Gate(unittest.TestCase):
    def test_workflows_required_for_web(self):
        self.assertIn("workflows.md is required for a live run", lint(**{"workflows.md": None}))

    def test_run_json_missing(self):
        self.assertIn("run.json missing or unreadable", lint(**{"run.json": None}))

    def test_run_json_invalid(self):
        self.assertIn("run.json missing or unreadable", lint(**{"run.json": "{not json"}))

    def test_not_started_rejected(self):
        self.assertIn("stage '2 Save' is Not started", lint(**{"workflows.md": wf(("1 Fill the form", "Driven"), ("2 Save", "Not started"))}))

    def test_stop_reason_typo_lists_allowed(self):
        out = lint(**{"workflows.md": wf(("1 Fill the form", "Driven"), ("2 Save", "Stopped by rule: stop before"))})
        self.assertIn("stage '2 Save' has an unknown stop reason", out); self.assertIn("would notify a real person", out)

    def test_bare_stop_rejected_on_web(self):
        self.assertIn("unknown stop reason", lint(**{"workflows.md": wf(("1 Fill the form", "Driven"), ("2 Save", "Stopped by rule"))}))

    def test_middle_stop_needs_na_after(self):
        out = lint(**{"workflows.md": wf(("1 Fill the form", "Stopped by rule: stop-before"), ("2 Save", "Driven"))})
        self.assertIn("stage '2 Save' comes after a stop; mark it 'Not applicable (stopped earlier)'", out)

    def test_middle_stop_with_na_is_clean(self):
        out = lint(**{"workflows.md": wf(("1 Fill the form", "Stopped by rule: stop-before"), ("2 Save", "Not applicable (stopped earlier)"))})
        self.assertNotIn("workflows.md", out)

    def test_stage_without_number(self):
        self.assertIn("stage 'Fill the form' has no number", lint(**{"workflows.md": wf(("Fill the form", "Driven"), ("2 Save", "Driven"))}))

    def test_driven_needs_exact_log_line(self):
        log = "10:00:00 open http://localhost:3000/x at 1280px light\n10:00:01 T-01 s1 a -> b\n10:00:02 T-01 s21 a -> b\n10:00:03 T-010 s2 a -> b\n"
        out = lint(**{"evidence/main/actions.log": log})
        self.assertIn("stage '2 Save' is Driven with no log line", out); self.assertNotIn("stage '1 Fill the form' is Driven with no log line", out)

    def test_blocked_not_reached_needs_interrupted(self):
        w = wf(("1 Fill the form", "Driven"), ("2 Save", "Blocked: not reached in this run"))
        self.assertIn("run.json says the run finished", lint(**{"workflows.md": w}))

    def test_blocked_not_reached_ok_when_interrupted(self):
        w = wf(("1 Fill the form", "Driven"), ("2 Save", "Blocked: not reached in this run"))
        out = lint(**{"workflows.md": w, "run.json": run("interrupted"), "report.md": helpers.DEFAULTS["report.md"].replace("1 of 1", "0 of 1")})
        self.assertNotIn("workflows.md", out); self.assertNotIn("completion line", out)

    def test_completion_line_wrong_numbers(self):
        out = lint(**{"report.md": helpers.DEFAULTS["report.md"].replace("1 of 1", "2 of 1")})
        self.assertIn("report.md: completion line must read 'Driven to the end: 1 of 1 tasks'", out)

    def test_mixed_web_and_adb_is_web(self):
        out = lint(**{"evidence/main/actions.log": LOG + "10:01:00 adb shell am start -n com.demo/.Main\n", "run.json": None})
        self.assertIn("run.json missing or unreadable", out)

    def test_android_drive_is_gated_like_web(self):
        # 2.9.0: an Android drive (adb am start / launch) gets the web gates; before, it passed with none.
        out = lint(**{"evidence/main/actions.log": "10:00:00 launch com.demo.app\n10:00:01 T-01 s1 a -> b\n", "run.json": None,
                      "workflows.md": wf(("1 Fill the form", "Driven"), ("2 Save", "Stopped by rule"))})
        self.assertIn("run.json missing or unreadable", out)

    def test_stop_before_counts_as_end(self):
        self.assertEqual(lint_report.completion(wf(("1 Fill the form", "Driven"), ("2 Save", "Stopped by rule: stop-before"))), (1, 1))

    def test_clean_default(self):
        self.assertEqual(lint(), "")

if __name__ == "__main__":
    unittest.main()

class ReviewFixes(unittest.TestCase):
    def test_stopped_earlier_needs_an_earlier_stop(self):  # I1
        w = wf(("1 Fill the form", "Not applicable (stopped earlier)"), ("2 Save", "Not applicable (stopped earlier)"))
        self.assertIn("stage '1 Fill the form' says stopped earlier but no earlier stage stopped", lint(**{"workflows.md": w}))
