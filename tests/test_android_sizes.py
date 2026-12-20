"""Phase A4: phone, small phone and tablet widths (in dp), dark and large text for Deep Drill, on Android."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base
from test_android_safety import ALOG, DP, lint, run_json
import helpers
import android_device as ad

OK = {"run.json": run_json(answers={"backend_confirmed": "yes"})}
NO_DP = ALOG.replace(DP, "")
REPORT = helpers.DEFAULTS["report.md"]

class Width(Base):
    def test_width_is_set_in_dp_and_reset_after(self):
        self.d.with_width_dp(360, lambda: None)
        c = self.calls()
        self.assertIn("shell wm size 945x2400", c)          # 360 dp x 2.625 px per dp
        self.assertEqual(c[-1], "shell wm size reset")
    def test_reset_runs_when_the_step_fails(self):
        with self.assertRaises(RuntimeError): self.d.with_width_dp(800, lambda: (_ for _ in ()).throw(RuntimeError("x")))
        self.assertEqual(self.calls()[-1], "shell wm size reset")
    def test_an_earlier_override_is_put_back_not_reset(self):
        os.environ["FAKE_OVERRIDE"] = "\nOverride size: 900x2000"
        try: self.d.with_width_dp(360, lambda: None)
        finally: del os.environ["FAKE_OVERRIDE"]
        self.assertEqual(self.calls()[-1], "shell wm size 900x2000")
    def test_probe_logs_width_and_counts(self):
        self.d.probe("home")
        self.assertRegex(open(os.path.join(self.d.out, "actions.log")).read(), r"probe home 411dp: \d+ small targets, \d+ unlabeled controls")

class Lint(unittest.TestCase):
    def test_deep_android_needs_the_three_widths(self):
        self.assertIn("Deep needs probe lines at 360, 411 and 800 dp", lint(NO_DP, **OK))
    def test_sizes_not_verified_line_is_accepted(self):
        rep = REPORT.replace("Stopped before", "Sizes: Not verified: the emulator has no tablet size\nStopped before")
        self.assertNotIn("Deep needs probe lines", lint(NO_DP, **dict(OK, **{"report.md": rep})))
    def test_a_charter_run_is_exempt(self):
        rep = REPORT.replace("Run:", "Charter: replay of earlier findings\nRun:", 1)
        self.assertNotIn("Deep needs probe lines", lint(NO_DP, **dict(OK, **{"report.md": rep})))
    def test_deep_drill_android_needs_dark_and_font200(self):
        rep = REPORT.replace("live app only · Deep", "live app only · Deep Drill")
        self.assertIn("Deep Drill needs views", lint(ALOG, **dict(OK, **{"report.md": rep})))
    def test_deep_drill_android_views_pass_with_the_lines(self):
        rep = REPORT.replace("live app only · Deep", "live app only · Deep Drill")
        log = ALOG + "10:20:00 view /patients/new dark\n10:20:01 view /patients/new font200\n"
        self.assertNotIn("Deep Drill needs", lint(log, **dict(OK, **{"report.md": rep})))

if __name__ == "__main__": unittest.main()
