"""2.11.0: Android runtime errors (logcat gate), Home and return, read-only permission list, readback, and docs that agree with the lint."""
import os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base
from test_android_safety import ALOG, LC, lint, run_json
import helpers, lint_report
import android_device as ad

OK = {"run.json": run_json(answers={"backend_confirmed": "yes"})}
CRASH = ("E/AndroidRuntime( 123): FATAL EXCEPTION: main\nE/AndroidRuntime( 123): Process: com.acme.pms, PID: 123\n"
         "E/ActivityManager( 99): ANR in com.acme.pms\nE/Other( 5): noise from another app\n")
REF = os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "references")

class Logcat(Base):
    def test_reads_only_error_lines_that_matter_and_logs_them(self):
        open(os.path.join(self.t, "lc"), "w").write(CRASH); os.environ["FAKE_LOGCAT"] = os.path.join(self.t, "lc")
        self.addCleanup(os.environ.pop, "FAKE_LOGCAT", None)
        self.d.connect(); got = self.d.logcat_errors("com.acme.pms")
        self.assertEqual(len(got), 3); self.assertFalse(any("noise" in g for g in got))
        log = open(os.path.join(self.d.out, "actions.log")).read()
        self.assertIn("logcat 3 error lines", log); self.assertIn("logcat error: E/AndroidRuntime( 123): FATAL EXCEPTION: main", log)
    def test_it_only_reads_since_the_run_started_and_never_clears(self):
        self.d.connect(); self.d.logcat_errors()
        c = [x for x in self.calls() if x.startswith("logcat")][0]
        self.assertIn("-d", c); self.assertIn("-T 12-20 10:00:00.000", c); self.assertNotIn("-c", c.split())
    def test_a_quiet_log_gives_zero_lines(self):
        self.assertEqual(self.d.logcat_errors(), []); self.assertIn("logcat 0 error lines", open(os.path.join(self.d.out, "actions.log")).read())
    def test_needs_the_staging_sentence(self):
        with self.assertRaisesRegex(ad.NotVerified, "staging"): ad.Device(adb=self.adb, serial="EMU1", out=self.d.out).logcat_errors()

class Lifecycle(Base):
    def test_home_and_return_presses_home_then_brings_the_app_back(self):
        self.d.home_and_return("com.acme.pms", wait=0)
        c = self.calls()
        self.assertEqual(c[0], "shell input keyevent KEYCODE_HOME")
        self.assertTrue(any(x.startswith("shell monkey -p com.acme.pms -c android.intent.category.LAUNCHER 1") for x in c))
    def test_home_alone_is_still_refused(self):
        with self.assertRaises(ad.NotVerified): self.d.key("HOME")
    def test_package_name_is_checked_and_staging_is_needed(self):
        with self.assertRaises(ad.NotVerified): self.d.home_and_return("bad; name")
        with self.assertRaisesRegex(ad.NotVerified, "staging"): ad.Device(adb=self.adb, serial="EMU1", out=self.d.out).home_and_return("com.a.b")

class Sleep(Base):
    def policy(self, text): os.environ["FAKE_POLICY"] = text; self.addCleanup(os.environ.pop, "FAKE_POLICY", None)
    def test_a_phone_with_no_pin_sleeps_and_wakes(self):
        self.policy("KeyguardServiceDelegate\n  showing=false\n  secure=false")
        self.d.sleep_and_wake(wait=0); c = self.calls()
        self.assertEqual(c[-3:], ["shell input keyevent KEYCODE_SLEEP", "shell input keyevent KEYCODE_WAKEUP", "shell wm dismiss-keyguard"])
        self.assertIn("sleep and wake", open(os.path.join(self.d.out, "actions.log")).read())
    def test_a_phone_with_a_pin_or_an_unknown_lock_is_never_put_to_sleep(self):  # it would stay locked and stop the run
        for p in ("  secure=true", "", "  secure=false\n  secure=true"):
            self.policy(p)
            with self.assertRaisesRegex(ad.NotVerified, "PIN"): self.d.sleep_and_wake(wait=0)
        self.assertFalse(any("SLEEP" in x for x in self.calls()))
    def test_the_phone_is_woken_even_when_the_wait_fails(self):
        from unittest import mock
        self.policy("secure=false")
        with mock.patch.object(ad.time, "sleep", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt): self.d.sleep_and_wake()
        self.assertIn("shell input keyevent KEYCODE_WAKEUP", self.calls())
    def test_needs_the_staging_sentence(self):
        with self.assertRaisesRegex(ad.NotVerified, "staging"): ad.Device(adb=self.adb, serial="EMU1", out=self.d.out).sleep_and_wake()

class Permissions(Base):
    PKG = ("  requested permissions:\n    android.permission.INTERNET\n    android.permission.CAMERA\n    android.permission.ACCESS_FINE_LOCATION\n"
           "  install permissions:\n    android.permission.INTERNET: granted=true\n  User 0: ceDataInode=1\n    runtime permissions:\n"
           "      android.permission.CAMERA: granted=true, flags=[ USER_SET]\n      android.permission.ACCESS_FINE_LOCATION: granted=false, flags=[ ]\n")
    def test_lists_requested_and_granted_without_changing_anything(self):
        open(os.path.join(self.t, "pkg"), "w").write(self.PKG); os.environ["FAKE_PKG"] = os.path.join(self.t, "pkg")
        self.addCleanup(os.environ.pop, "FAKE_PKG", None)
        p = self.d.permissions("com.acme.pms")
        self.assertEqual(p["requested"], ["android.permission.INTERNET", "android.permission.CAMERA", "android.permission.ACCESS_FINE_LOCATION"])
        self.assertEqual(p["granted"], ["android.permission.CAMERA"]); self.assertEqual(p["denied"], ["android.permission.ACCESS_FINE_LOCATION"])
        self.assertFalse(any(re.search(r"\b(pm|grant|revoke)\b", x) and "dumpsys" not in x for x in self.calls()))
        self.assertIn("permissions com.acme.pms: 3 requested, 1 granted, 1 denied", open(os.path.join(self.d.out, "actions.log")).read())

class LogcatGate(unittest.TestCase):
    NOLC = ALOG.replace(LC, "")
    def test_android_run_must_read_logcat(self):
        self.assertIn("no logcat line", lint(self.NOLC, **OK))
    def test_logcat_not_verified_line_is_accepted(self):
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Logcat: Not verified: the phone hides logcat\nStopped before")
        self.assertNotIn("no logcat line", lint(self.NOLC, **dict(OK, **{"report.md": rep})))
    def test_error_lines_need_a_card_or_a_reason(self):
        log = ALOG + "10:00:05 logcat error: E/AndroidRuntime( 1): FATAL EXCEPTION: main\n"
        self.assertIn("logcat showed errors", lint(log, **OK))
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Logcat: checked, fine: the crash is the test that kills the app\nStopped before")
        self.assertNotIn("logcat showed errors", lint(log, **dict(OK, **{"report.md": rep})))
    def test_a_found_by_logcat_card_counts(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "evidence", "m")); open(os.path.join(d, "evidence", "m", "actions.log"), "w").write("10:00:05 logcat 1 error lines\n10:00:06 logcat error: FATAL EXCEPTION\n")
            self.assertEqual(lint_report.logcat_problems(d, ["x"], ["**Found by:** logcat, workflow pass"]), [])
            self.assertTrue(lint_report.logcat_problems(d, ["x"], ["**Found by:** workflow pass"]))

class LayoutGate(unittest.TestCase):
    BAD = ALOG.replace("0 small targets, 0 unlabeled controls", "0 small targets, 0 unlabeled controls, 2 cut-off, 1 double titles", 1)
    def test_cut_off_text_or_a_double_title_needs_a_card_or_a_reason(self):
        self.assertIn("a probe line counts cut-off text", lint(self.BAD, **OK))
    def test_a_reason_line_is_enough(self):
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Layout: checked, fine: the chip row is meant to scroll\nStopped before")
        self.assertNotIn("a probe line counts cut-off text", lint(self.BAD, **dict(OK, **{"report.md": rep})))
    def test_a_found_by_layout_card_counts(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "evidence", "m")); open(os.path.join(d, "evidence", "m", "actions.log"), "w").write("10:00:03 probe a 360dp: 0 small targets, 0 unlabeled controls, 1 cut-off\n")
            self.assertEqual(lint_report.layout_problems(d, ["x"], ["**Found by:** layout, workflow pass"]), [])
            self.assertTrue(lint_report.layout_problems(d, ["x"], ["**Found by:** workflow pass"]))
    def test_a_clean_probe_needs_nothing(self):
        self.assertNotIn("cut-off", lint(**OK))

class Names(unittest.TestCase):
    def test_background_and_readback_are_accepted_names(self):
        log = re.sub(r"( T-\d+ s\d+ )refresh\b", r"\1background", ALOG); log = re.sub(r"( T-\d+ s\d+ )result\b", r"\1readback", log)
        self.assertEqual(lint(log, **OK), "")

class DocsAgree(unittest.TestCase):
    ALIASES = {a for v in lint_report.CHECKS.values() for a in v}
    def test_every_check_name_in_drill_md_is_a_real_name_and_every_name_is_listed(self):
        t = open(os.path.join(REF, "drill.md"), encoding="utf-8").read()
        line = next(l for l in t.splitlines() if "The check names are exactly:" in l)
        names = set(re.findall(r"`([a-z-]+)`", line.split("A check that cannot apply", 1)[0])) - {"cancel", "open"}  # `cancel` names the family, `open` is another log verb
        self.assertTrue(set(lint_report.CHECKS) - {"cancel"} <= names, set(lint_report.CHECKS) - names)
        self.assertEqual(names - self.ALIASES, set())
    def test_android_guide_uses_only_real_names(self):
        t = open(os.path.join(REF, "drill-android.md"), encoding="utf-8").read()
        rows = [l for l in t.splitlines() if re.match(r"\| (measure|back-next|refresh|cancel|invalid|empty-long|double-click|loading|keyboard|result|search-back|resize) \|", l)]
        self.assertEqual(len(rows), 12)
        for r in rows: self.assertTrue(set(re.findall(r"`([a-z-]+)`", r.split("|")[-2])) <= self.ALIASES, r)

if __name__ == "__main__": unittest.main()
