"""Phase A2: an Android drive gets the same gates as web (final press, answers, ledger, depth), plus the staging answer."""
import json, os, tempfile, unittest, sys
import helpers
from helpers import make_report
import lint_report, run_state
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "scripts"))
import android_device as ad

LOG = helpers.DEFAULTS["evidence/main/actions.log"]
DP = "".join("10:00:03 probe /patients/new %ddp: 0 small targets, 0 unlabeled controls\n" % w for w in (360, 411, 800))
LC = "10:00:04 logcat 0 error lines\n"
ALOG = LC + LOG.replace("open http://localhost:3000/patients/new at 1280px light", "adb shell am start -n com.acme.pms/.MainActivity") + DP
RUN = json.loads(helpers.DEFAULTS["run.json"])

def run_json(**kw):
    r = dict(RUN, site="android:com.acme.pms"); r["answers"] = dict(kw.pop("answers", {})); r.update(kw)
    return json.dumps(r)

def lint(log=ALOG, **files):
    with tempfile.TemporaryDirectory() as d:
        files.setdefault("evidence/main/actions.log", log)
        files = dict(helpers.ANDROID_MAP, **files)
        return "\n".join(lint_report.lint(make_report(d, **files)))

class Gates(unittest.TestCase):
    def test_android_run_is_recognised_and_clean_with_the_staging_answer(self):
        self.assertEqual(lint(**{"run.json": run_json(answers={"backend_confirmed": "yes"})}), "")
    def test_missing_staging_answer_fails(self):
        out = lint(**{"run.json": run_json()})
        self.assertIn("backend_confirmed", out)
    def test_a_driven_stage_without_checks_now_fails_on_android_too(self):
        log = "10:00:00 adb shell am start -n com.acme.pms/.MainActivity\n10:00:05 T-01 s1 result -> ok\n"
        out = lint(log, **{"run.json": run_json(answers={"backend_confirmed": "yes"})})
        self.assertIn("is Driven but the log has no line for", out)
    def test_final_press_needs_the_check_screen_answers_on_android(self):
        log = ALOG + "10:09:00 T-01 s2 final -> pressed Save\n"
        out = lint(log, **{"run.json": run_json(answers={"backend_confirmed": "yes"})})
        self.assertIn("final button pressed without the check-screen answer (disposable: yes)", out)

class RunState(unittest.TestCase):
    def test_package_site_is_kept_and_compared_whole(self):
        self.assertEqual(run_state.origin("android:com.acme.pms"), "android:com.acme.pms")
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "staging", "all", "yes", "android:com.acme.pms")
            with self.assertRaises(ValueError): run_state.init(d, "staging", "all", "yes", "android:com.other.app")
    def test_backend_confirmed_is_an_answer_key(self):
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "staging", "all", "yes", "android:com.acme.pms")
            run_state.answer(d, "backend_confirmed", "yes")
            self.assertEqual(json.load(open(os.path.join(d, "run.json")))["answers"]["backend_confirmed"], "yes")

class DeviceFromRun(unittest.TestCase):
    def test_device_takes_the_staging_sentence_from_run_json_only(self):
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "staging", "all", "yes", "android:com.acme.pms")
            self.assertFalse(ad.Device.for_run(d).staging)
            run_state.answer(d, "backend_confirmed", "yes")
            self.assertTrue(ad.Device.for_run(d).staging)
    def test_for_run_without_a_run_file_is_not_staging(self):
        with tempfile.TemporaryDirectory() as d: self.assertFalse(ad.Device.for_run(d).staging)

if __name__ == "__main__": unittest.main()
