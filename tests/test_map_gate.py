"""2.18.0: an Android report needs the screen map and the approved module plan."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers, lint_report

H = helpers
COV = H.DEFAULTS["coverage.md"]
REP = H.DEFAULTS["report.md"]
LOG = "10:00:00 adb shell am start -n com.demo/.Main\n"

def run(report=REP, cov=COV, screens=None, approved=("Patients",), skipped=(), saved=None, previous=False):
    screens = screens if screens is not None else {"New patient": {"module": "Patients", "roles": [], "dump": "evidence/map/a.xml", "controls": {"Back": {"to": "New patient"}}}}
    f = H.make_report(tempfile.mkdtemp(), **{"report.md": report, "coverage.md": cov, "evidence/map/a.xml": "<hierarchy/>",
        "screens.json": json.dumps({"screens": screens, "risks": {}, "everywhere": {}}) if screens else None,
        "modules.json": json.dumps({"approved": list(approved), "skipped": list(skipped), "screens": {m: [n for n, s in screens.items() if s["module"] == m] for m in list(approved) + list(skipped)}}) if approved and screens else None})
    if saved: open(os.path.join(f, "modules.json"), "w").write(json.dumps(saved))
    if previous: open(os.path.join(f, "previous-findings.csv"), "w").write("ID\n")
    return "\n".join(lint_report.map_problems(f, cov, report, {"answers": {}}))

def charter(t): return REP.replace("Skill:", "Charter: %s\nSkill:" % t, 1)
def screen(**kw): return {"New patient": dict({"module": "Patients", "roles": [], "dump": "evidence/map/a.xml", "controls": {}}, **kw)}

class Gate(unittest.TestCase):
    def test_a_complete_map_passes(self): self.assertEqual(run(), "")
    def test_no_map(self): self.assertIn("screen_map.py", run(screens={}))
    def test_no_approval(self): self.assertIn("approve", run(approved=()))
    def test_a_screen_with_no_dump(self): self.assertIn("no saved UI tree", run(screens=screen(dump="evidence/map/gone.xml")))
    def test_a_screen_with_no_module(self): self.assertIn("no module", run(screens=screen(module="")))
    def test_a_control_with_no_result(self): self.assertIn("'Help' has no result", run(screens=screen(controls={"Help": {}})))
    def test_a_target_never_recorded(self): self.assertIn("leads to 'Settings'", run(screens=screen(controls={"Gear": {"to": "Settings"}})))
    def test_a_screen_of_an_approved_module_needs_a_coverage_row(self):
        self.assertIn("'New patient' of the approved module Patients", run(cov=COV.replace("| Reviewed |", "| Not started |")))
    def test_not_verified_is_an_answer(self): self.assertEqual(run(cov=COV.replace("| Reviewed |", "| Not verified |")), "")
    def test_a_module_run_checks_only_that_module(self):
        two = screen(); two["Payslip"] = dict(two["New patient"], module="Payslips")
        self.assertIn("Payslip", run(screens=two, approved=("Patients", "Payslips")))
        self.assertEqual(run(report=charter("patients"), screens=two, approved=("Patients", "Payslips")), "")
    def test_a_module_the_user_skipped_cannot_be_run(self):
        self.assertIn("did not approve", run(report=charter("Payslips"), skipped=("Payslips",)))
    def test_a_module_found_after_approval_is_not_approved(self):
        two = screen(); two["Attendance"] = dict(two["New patient"], module="Attendance")
        self.assertIn("Attendance was not in the approved plan", run(screens=two, report=charter("Patients")))
    def test_a_replay_is_exempt(self): self.assertEqual(run(report=charter("replay of earlier findings"), screens={}, previous=True), "")

class Lint(unittest.TestCase):
    def test_android_reports_are_gated_and_web_reports_are_not(self):
        a = H.make_report(tempfile.mkdtemp(), **{"evidence/main/actions.log": LOG})
        self.assertIn("screen_map.py", "\n".join(lint_report.lint(a)))
        self.assertNotIn("screen_map.py", "\n".join(lint_report.lint(H.make_report(tempfile.mkdtemp()))))
    def test_a_module_run_needs_the_missing_and_colour_lines_on_android(self):
        cov = "\n".join(l for l in COV.splitlines() if not l.startswith(("Actions ", "Look "))) + "\n"
        a = H.make_report(tempfile.mkdtemp(), **{"evidence/main/actions.log": LOG, "report.md": charter("Patients"), "coverage.md": cov})
        self.assertIn("Actions New patient", "\n".join(lint_report.lint(a)))
        r = H.make_report(tempfile.mkdtemp(), **{"evidence/main/actions.log": LOG, "report.md": charter("replay of earlier findings"), "coverage.md": cov, "previous-findings.csv": "ID\n"})
        self.assertNotIn("Actions New patient", "\n".join(lint_report.lint(r)))

class Prune(unittest.TestCase):
    def test_the_screen_map_evidence_survives_the_prune(self):
        import prune_evidence
        f = H.make_report(tempfile.mkdtemp(), **dict(H.ANDROID_MAP, **{"evidence/map/a.png": "x"}))
        self.assertEqual([x for x in prune_evidence.prune(f) if x.startswith("evidence/map/")], [])

if __name__ == "__main__": unittest.main()
