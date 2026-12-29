"""Phase A5: one end-to-end Android drive against the fake adb. The Device code writes the log; the lint must pass it.
This proves the rules can be met. It does not prove a real phone answers the same way."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base
from test_android_safety import LOG, run_json
import helpers, lint_report, run_state
import android_device as ad

class EndToEnd(Base):
    def test_a_driven_android_run_lints_clean(self):
        d = self.d; d.staging = True
        d.connect(); d.start("com.acme.pms/.MainActivity")
        for dp in (360, 411, 800): d.with_width_dp(dp, lambda: d.probe("/patients/new"))
        dump = d.ui_dump("s1"); d.tap_label("Save", dump); d.type_text("SHINGAN-TEST-20261219-1805 Ann", dump)
        d.back(); d.restart("com.acme.pms", "com.acme.pms/.MainActivity"); d.double_tap(5, 5, "Next"); d.with_rotation(lambda: d.screenshot("land"))
        d.home_and_return("com.acme.pms", wait=0); d.permissions("com.acme.pms") if os.environ.get("FAKE_PKG") else None; d.logcat_errors("com.acme.pms")
        drive = open(os.path.join(d.out, "actions.log")).read()
        checks = "".join(l + "\n" for l in LOG.splitlines() if " T-" in l)      # the agent's own check lines
        with tempfile.TemporaryDirectory() as t:
            folder = helpers.make_report(t, **{**helpers.ANDROID_MAP, "evidence/main/actions.log": drive + checks, "run.json": run_json(answers={"backend_confirmed": "yes"})})
            self.assertEqual(lint_report.lint(folder), [])
            self.assertEqual(lint_report.platform(folder), "android")

if __name__ == "__main__": unittest.main()
