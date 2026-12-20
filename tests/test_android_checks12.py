"""Phase A3: the 12 drill checks on Android. Same check names in actions.log; Android names are accepted as aliases."""
import json, os, re, sys, tempfile, unittest
import helpers
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base
from test_android_safety import ALOG, lint, run_json
import android_device as ad

OK = {"run.json": run_json(answers={"backend_confirmed": "yes"})}

def rename(log, old, new): return re.sub(r"( T-\d+ s\d+ )%s\b" % re.escape(old), r"\1" + new, log)

class Aliases(unittest.TestCase):
    def test_android_names_pass_for_their_checks(self):
        log = ALOG
        for old, new in (("cancel-button", "system-back"), ("refresh", "restart"), ("resize", "rotate"), ("double-click", "double-tap")):
            self.assertIn(" " + old, log); log = rename(log, old, new)
        self.assertEqual(lint(log, **OK), "")
    def test_a_missing_android_check_is_still_named(self):
        out = lint("".join(l for l in ALOG.splitlines(True) if " T-01 s2 keyboard " not in l), **OK)
        self.assertIn("keyboard", out)

class Actions(Base):
    def test_restart_force_stops_then_starts_and_never_clears_data(self):
        self.d.restart("com.acme.pms", "com.acme.pms/.MainActivity")
        c = self.calls()
        self.assertIn("shell am force-stop com.acme.pms", c)
        self.assertTrue(any(x.startswith("shell am start -n com.acme.pms/.MainActivity") for x in c))
        self.assertFalse(any("pm clear" in x for x in c))
    def test_restart_needs_a_package_name(self):
        with self.assertRaises(ad.NotVerified): self.d.restart("bad name; rm", "x/.Y")
    def test_double_tap_is_two_taps(self):
        self.d.double_tap(5, 6, "Save")
        self.assertEqual(self.calls().count("shell input tap 5 6"), 2)
    def test_keyboard_shown_reads_the_input_method_state(self):
        self.assertIs(self.d.keyboard_shown(), False)
    def test_every_new_action_needs_the_staging_sentence(self):
        d = ad.Device(adb=self.adb, serial="EMU1", out=self.d.out)
        for fn in (lambda: d.restart("com.a.b", "com.a.b/.M"), lambda: d.double_tap(1, 1), d.keyboard_shown):
            with self.assertRaisesRegex(ad.NotVerified, "staging"): fn()

if __name__ == "__main__": unittest.main()
