"""2.14.0 S5: Android evidence carries the role, and compare_styles.py lists what each role can open and see."""
import builtins, json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base, node
from test_android_safety import ALOG, lint, run_json
import helpers, compare_styles as cs, android_device as ad
OK = {"run.json": run_json(answers={"backend_confirmed": "yes"})}
def dump(*names): return "<hierarchy>%s</hierarchy>" % "".join(node(n, (0, i * 60, 200, i * 60 + 50), "true") for i, n in enumerate(names))

class Names(Base):
    def test_the_role_goes_in_the_probe_file_name(self):
        self.d.as_role("Team Lead"); self.d.probe("employees")
        self.assertTrue(os.path.exists(os.path.join(self.d.out, "employees@team-lead-411dp.xml")))
        self.assertIn("role team-lead", open(os.path.join(self.d.out, "actions.log")).read())
        self.assertRegex(open(os.path.join(self.d.out, "actions.log")).read(), r"probe employees 411dp: ")
    def test_without_a_role_the_name_is_the_old_one(self):
        self.d.probe("employees"); self.assertTrue(os.path.exists(os.path.join(self.d.out, "employees-411dp.xml")))
    def test_an_empty_role_is_refused(self):
        with self.assertRaises(ad.NotVerified): self.d.as_role(" / ")
    def test_variants_work_without_playwright(self):  # a phone-only computer may not have it
        real = builtins.__import__
        def no_pw(name, *a, **k):
            if name.startswith("playwright"): raise ImportError(name)
            return real(name, *a, **k)
        sys.modules.pop("variants", None); sys.modules.pop("probe_page", None)
        with mock.patch.object(builtins, "__import__", no_pw):
            import variants
            self.assertEqual(variants.gaps({"A": {"x"}, "B": set()})[0]["field"], "x")

class Compare(unittest.TestCase):
    def run_with(self, files):
        d = tempfile.mkdtemp(); ev = os.path.join(d, "evidence", "android"); os.makedirs(ev)
        for n, t in files.items(): open(os.path.join(ev, n), "w").write(t)
        return cs.compare(d)
    def test_one_role_gives_nothing(self):
        self.assertEqual(self.run_with({"home@manager-411dp.xml": dump("Save")})["role_gaps"], [])
        self.assertEqual(self.run_with({"home-411dp.xml": dump("Save")})["role_gaps"], [])
    def test_every_screen_says_who_opened_it_and_controls_that_differ_are_listed(self):
        r = self.run_with({"team@manager-411dp.xml": dump("Export", "Open"), "team@manager-360dp.xml": dump("Open"), "team@team-lead-411dp.xml": dump("Open"),
                           "payroll@manager-411dp.xml": dump("Run")})
        self.assertEqual(r["role_gaps"], [
            {"screen": "payroll", "what": "screen", "text": "payroll", "has": ["manager"], "lacks": ["team-lead"]},
            {"screen": "team", "what": "screen", "text": "team", "has": ["manager", "team-lead"], "lacks": []},
            {"screen": "team", "what": "control", "text": "Export", "has": ["manager"], "lacks": ["team-lead"]}])
        text = "\n".join(cs.lines(r))
        self.assertIn("screen 'team' was opened by every role (manager, team-lead)", text)
        self.assertIn("control 'Export' on 'team': manager, not team-lead", text)

class Lint(unittest.TestCase):
    TWO = {"evidence/main/home@a-411dp.xml": dump("x"), "evidence/main/home@b-411dp.xml": dump("x")}
    def test_two_roles_must_be_compared(self):
        self.assertIn("two or more roles", lint(**dict(OK, **self.TWO)))
        self.assertNotIn("two or more roles", lint(**dict(OK, **{"evidence/main/home@a-411dp.xml": dump("x")})))
    def test_the_result_needs_a_card_or_a_reason(self):
        f = dict(OK, **self.TWO); f["evidence/consistency.json"] = json.dumps({"role_gaps": [{"screen": "home"}]})
        self.assertIn("consistency.json has role_gaps results", lint(**f))
        self.assertEqual(lint(**dict(f, **{"coverage.md": helpers.DEFAULTS["coverage.md"] + "\nConsistency role_gaps: checked, fine: both roles share Home\n"})), "")

if __name__ == "__main__": unittest.main()
