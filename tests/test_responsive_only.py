"""Responsive only runs when the user asks (run.json answers.responsive_only = yes). Deep and Deep Drill never get the extra widths."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers, probe_page, run_state
from helpers import make_report
import lint_report
LOG, REPORT = helpers.DEFAULTS["evidence/main/actions.log"], helpers.DEFAULTS["report.md"]
EXTRA = "".join("10:04:0%d probe /patients/new %dpx: 0 small targets, 0 unlabeled controls\n" % (i, w) for i, w in enumerate((320, 1024)))

def lint(**files):
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))
def run(v):
    r = json.loads(helpers.DEFAULTS["run.json"]); r["answers"] = dict(r.get("answers") or {}, responsive_only=v); return json.dumps(r)

class Probe(unittest.TestCase):
    def test_responsive_only_uses_five_widths_light(self):
        self.assertEqual(probe_page.shots(False, responsive=True), [(w, "light") for w in (320, 375, 768, 1024, 1280)])
    def test_deep_and_deep_drill_do_not_change(self):
        self.assertEqual(probe_page.shots(False), [(375, "light"), (768, "light"), (1280, "light")])
        self.assertFalse(any(w in (320, 1024) for w, _ in probe_page.shots(True)))

class Lint(unittest.TestCase):
    def test_not_asked_means_not_required(self):
        for v in (None, "no"): self.assertNotIn("Responsive only", lint(**{"run.json": run(v)}))
    def test_asked_and_widths_missing_fails(self):
        self.assertIn("Responsive only needs probe lines at 320, 375, 768, 1024 and 1280", lint(**{"run.json": run("yes")}))
    def test_asked_and_done_passes(self):
        self.assertNotIn("Responsive only", lint(**{"run.json": run("yes"), "evidence/main/actions.log": LOG + EXTRA}))
    def test_asked_and_not_verified_passes(self):
        rep = REPORT.replace("Stopped before", "Sizes: Not verified: the browser tool cannot resize below 375\nStopped before")
        self.assertNotIn("Responsive only", lint(**{"run.json": run("yes"), "report.md": rep}))
    def test_run_state_takes_the_answer(self):
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "local", "all", True, None); run_state.answer(d, "responsive_only", "yes")
            self.assertEqual(json.load(open(os.path.join(d, "run.json")))["answers"]["responsive_only"], "yes")
    def test_the_skip_ratio_rule_does_not_apply_in_this_mode(self):
        import re
        log = re.sub(r"(T-\d+ s\d+ )(?!resize)(\S+) -> .*", r"\1skipped \2: responsive only", LOG + EXTRA)
        out = lint(**{"run.json": run("yes"), "evidence/main/actions.log": log})
        self.assertNotIn("a Deep run runs most of them", out)
        self.assertIn("a Deep run runs most of them", lint(**{"evidence/main/actions.log": log}))
