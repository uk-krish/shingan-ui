"""200% zoom or text is never part of Deep or Deep Drill. It runs only when the user asks (run.json answers.big_text = yes)."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers, probe_page, run_state
from helpers import make_report
import lint_report
from test_android_safety import ALOG, run_json
LOG, REPORT = helpers.DEFAULTS["evidence/main/actions.log"], helpers.DEFAULTS["report.md"]
DRILL = REPORT.replace("live app only · Deep", "live app only · Deep Drill")
WEB_VIEWS = "10:03:00 open http://localhost:3000/ at 1920px light\n10:03:01 open http://localhost:3000/ at 375px dark\n"
REF = os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui")

def lint(**files):
    files = dict(helpers.ANDROID_MAP, **files)
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))
def web_run(big):
    r = json.loads(helpers.DEFAULTS["run.json"]); r["answers"] = dict(r.get("answers") or {}, big_text=big); return json.dumps(r)

class DeepDrillHasNoZoom(unittest.TestCase):
    def test_web_deep_drill_needs_only_1920_and_dark(self):
        self.assertEqual(lint(**{"report.md": DRILL, "evidence/main/actions.log": LOG + WEB_VIEWS}), "")
    def test_web_message_does_not_ask_for_zoom(self):
        out = lint(**{"report.md": DRILL}); self.assertIn("Deep Drill needs views at 1920px and dark", out); self.assertNotIn("zoom", out)
    def test_android_deep_drill_needs_only_dark(self):
        log = ALOG + "10:20:00 view /patients/new dark\n"
        ok = {"run.json": run_json(answers={"backend_confirmed": "yes"}), "report.md": DRILL}
        with tempfile.TemporaryDirectory() as d: self.assertEqual("\n".join(lint_report.lint(make_report(d, **dict(helpers.ANDROID_MAP, **ok, **{"evidence/main/actions.log": log})))), "")

class OnlyWhenAsked(unittest.TestCase):
    def test_not_asked_means_not_required(self):
        for big in (None, "no"): self.assertNotIn("Big text", lint(**{"run.json": web_run(big)}))
    def test_asked_and_missing_fails(self):
        self.assertIn("Big text", lint(**{"run.json": web_run("yes")}))
    def test_asked_and_done_passes(self):
        log = LOG + "10:03:02 open http://localhost:3000/ at 640px light-zoom200\n"
        self.assertNotIn("Big text", lint(**{"run.json": web_run("yes"), "evidence/main/actions.log": log}))
    def test_asked_and_not_verified_passes(self):
        rep = REPORT.replace("Stopped before", "Big text: Not verified: the browser tool cannot zoom\nStopped before")
        self.assertNotIn("Big text", lint(**{"run.json": web_run("yes"), "report.md": rep}))
    def test_android_asked_needs_font200(self):
        ok = {"run.json": run_json(answers={"backend_confirmed": "yes", "big_text": "yes"})}
        with tempfile.TemporaryDirectory() as d: self.assertIn("font200", "\n".join(lint_report.lint(make_report(d, **dict(ok, **{"evidence/main/actions.log": ALOG})))))
        with tempfile.TemporaryDirectory() as d: self.assertNotIn("Big text", "\n".join(lint_report.lint(make_report(d, **dict(ok, **{"evidence/main/actions.log": ALOG + "10:21:00 view /x font200\n"})))))
    def test_run_state_takes_the_answer(self):
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "local", "all", True, None); run_state.answer(d, "big_text", "yes")
            self.assertEqual(json.load(open(os.path.join(d, "run.json")))["answers"]["big_text"], "yes")

class Probe(unittest.TestCase):
    def test_deep_views_have_no_zoom_by_default(self):
        self.assertFalse(any("zoom" in s for _, s in probe_page.shots(True)))
    def test_big_text_adds_the_zoom_view_at_any_depth(self):
        self.assertTrue(any("zoom200" in s for _, s in probe_page.shots(False, big_text=True)))
        self.assertTrue(any("zoom200" in s for _, s in probe_page.shots(True, big_text=True)))

class Docs(unittest.TestCase):
    def test_depth_tables_do_not_promise_zoom_in_deep_drill(self):
        for rel in ("README.md", "skills/shingan-ui/references/drill-android.md"):
            for l in open(os.path.join(REF, "..", "..", rel), encoding="utf-8"):
                if l.startswith("| **Deep Drill**") or l.startswith("| Deep Drill |"): self.assertNotIn("200", l, rel)

class NoGuideAsksForZoomInDeepDrill(unittest.TestCase):
    def test_no_reference_or_skill_text_puts_zoom_in_deep_drill(self):
        import glob, re
        for f in glob.glob(os.path.join(REF, "*.md")) + glob.glob(os.path.join(REF, "references", "*.md")):
            for m in re.finditer(r"(?i)deep drill[^.\n]{0,120}(200% zoom|zoom200|font200|200% text)", open(f, encoding="utf-8").read()):
                self.assertIn("only when", m.group(0).lower() + " only when", f)  # the sentence may name it only to say it is opt-in
                self.assertRegex(open(f, encoding="utf-8").read()[m.start(): m.end() + 160].lower(), r"only when|never part|opt-in|asked", f)

if __name__ == "__main__": unittest.main()
