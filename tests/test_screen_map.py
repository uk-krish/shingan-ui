"""2.18.0: screen map, module plan and approval."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers
import android_device as ad
import screen_map as sm

def node(desc="", click=True, y=100, cls="android.view.View", hint=""):
    return '<node class="%s" text="" content-desc="%s" hint="%s" clickable="%s" bounds="[0,%d][400,%d]"/>' % (cls, desc, hint, "true" if click else "false", y, y + 60)
HOME = "<hierarchy>%s%s%s%s</hierarchy>" % (node("Leave"), node("Sign out", y=200), node("", y=300), node("Reason", y=400, cls="android.widget.EditText"))

class Phone(ad.Device):
    def __init__(self, out, xml=HOME):
        super().__init__(out=out, staging_confirmed=True); self.page, self.taps = xml, []
    def screenshot(self, name):
        p = os.path.join(self.out, name + ".png"); open(p, "wb").write(b"x"); return p
    def ui_dump(self, name):
        p = os.path.join(self.out, name + ".xml"); open(p, "w").write(self.page); return p
    def tap(self, x, y, label=""): self.taps.append(label)

class Base(unittest.TestCase):
    def setUp(self):
        self.f = os.path.join(tempfile.mkdtemp(), "shingan-ui"); os.makedirs(self.f)
        self.run_file(True)
    def run_file(self, attended):
        json.dump({"run_id": "r1", "attended": attended, "answers": {"backend_confirmed": "yes"}}, open(os.path.join(self.f, "run.json"), "w"))
    def see(self, name, xml=HOME, role=None):
        return sm.see(Phone(os.path.join(self.f, "evidence", "map"), xml), self.f, name, role)
    def map(self): return sm.load(self.f)

class See(Base):
    def test_records_controls_and_evidence_without_tapping(self):
        os.makedirs(os.path.join(self.f, "evidence", "map"))
        d = Phone(os.path.join(self.f, "evidence", "map")); sm.see(d, self.f, "Home", "Manager")
        s = self.map()["screens"]["Home"]
        self.assertEqual(sorted(s["controls"]), ["Leave", "Sign out", "unnamed at 200,330"])
        self.assertEqual(s["roles"], ["Manager"]); self.assertTrue(os.path.exists(os.path.join(self.f, s["dump"]))); self.assertEqual(d.taps, [])
    def test_a_final_button_is_marked_not_pressed(self):
        self.see("Home"); self.assertIn("final button", self.map()["screens"]["Home"]["controls"]["Sign out"]["skipped"])
    def test_a_second_role_adds_and_keeps_links(self):
        self.see("Home", role="Developer"); sm.link(self.f, "Home", "Leave", to="Leave list")
        self.see("Home", role="Manager")
        s = self.map()["screens"]["Home"]
        self.assertEqual(s["roles"], ["Developer", "Manager"]); self.assertEqual(s["controls"]["Leave"], {"to": "Leave list"})

class Link(Base):
    def test_unknown_screen_or_control_is_refused(self):
        self.see("Home")
        with self.assertRaises(ValueError): sm.link(self.f, "Nope", "Leave", to="X")
        with self.assertRaises(ValueError): sm.link(self.f, "Home", "Nope", to="X")
        with self.assertRaises(ValueError): sm.link(self.f, "Home", "Leave")
        with self.assertRaises(ValueError): sm.link(self.f, "Home", "Leave", skip="  ")
    def test_counts(self):
        self.see("Home"); sm.link(self.f, "Home", "Leave", to="Leave list")
        self.assertEqual(sm.counts(self.map()), (1, 2, ["Home: unnamed at 200,330"]))
    def test_everywhere_covers_later_screens_too(self):
        self.see("Home"); sm.link(self.f, "Home", "Leave", to="Home", everywhere=True); self.see("Other")
        self.assertEqual(self.map()["screens"]["Other"]["controls"]["Leave"], {"to": "Home"})

class Plan(Base):
    def build(self):
        self.see("Home"); self.see("Payslip")
        sm.module(self.f, "Home", "Leave"); sm.module(self.f, "Payslip", "Payslips")
        sm.risk(self.f, "Leave", "high", True)
    def test_compares_the_user_list_with_the_app(self):
        self.build(); open(os.path.join(self.f, "modules.txt"), "w").write("leave - apply and approve\nRecruitment: interviews\n")
        t = sm.plan(self.f)
        self.assertRegex(t, r"\| Leave \| 1 \| app and your list \| High \|.*\| yes \|")
        self.assertRegex(t, r"\| Payslips \| 1 \| app only \| not set \|")
        self.assertRegex(t, r"\| Recruitment \| 0 \| your list only \|")
        self.assertIn("Opened 2 of 2 screens", t)
        self.assertEqual(open(os.path.join(self.f, "modules-plan.md")).read(), t)
    def test_approval_keeps_order_and_lists_the_skipped(self):
        self.build(); sm.risk(self.f, "Payslips", "low", False); sm.approve(self.f, ["payslips"])
        a = json.load(open(os.path.join(self.f, "modules.json")))
        self.assertEqual((a["approved"], a["skipped"]), (["Payslips"], ["Leave"]))
    def test_approval_needs_risk_a_known_name_and_a_person(self):
        self.build()
        with self.assertRaises(ValueError): sm.approve(self.f, ["Payslips"])  # no risk set
        with self.assertRaises(ValueError): sm.approve(self.f, ["Nope"])
        with self.assertRaises(ValueError): sm.approve(self.f, [])
        self.run_file(False)
        with self.assertRaises(ValueError): sm.approve(self.f, ["Leave"])
    def test_the_next_plan_shows_only_what_changed(self):
        self.build(); sm.approve(self.f, ["Leave"]); self.see("Attendance"); sm.module(self.f, "Attendance", "Attendance")
        t = sm.plan(self.f)
        self.assertIn("Changes since the approved plan", t); self.assertIn("new screen: Attendance", t); self.assertNotIn("new screen: Home", t)

class Cli(Base):
    def test_bad_input_exits_with_a_message(self):
        self.assertEqual(sm.main(["link", self.f, "Nope", "x", "--to", "y"]), 3)

if __name__ == "__main__": unittest.main()
