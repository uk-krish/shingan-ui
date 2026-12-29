"""2.18.0: holes found by the independent review."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers as H
import lint_report, android_checks as ck, screen_map as sm
from test_map_gate import run, charter, screen
from test_screen_map import Base, node

class Gate(unittest.TestCase):
    def test_a_charter_that_names_no_module_still_needs_every_screen(self):
        for c in ("Leave module", "Apply leave", "Patients, Pay"):
            self.assertIn("needs a row", run(report=charter(c), cov=H.DEFAULTS["coverage.md"].replace("| Reviewed |", "| Not started |")), c)
    def test_screens_must_be_the_ones_the_user_approved(self):
        two = screen(); two["Extra"] = dict(two["New patient"])
        saved = {"approved": ["Patients"], "skipped": [], "screens": {"Patients": ["New patient"]}}
        self.assertIn("'Extra' under Patients was not in the approved plan", run(screens=two, saved=saved))
    def test_replay_needs_earlier_findings(self):
        self.assertIn("screen_map.py", run(report=charter("replay of earlier findings"), screens={}))
        self.assertIn("screen_map.py", run(report=charter("Replay bookings"), screens={}, previous=True))
    def test_a_pipe_in_a_screen_name(self):
        two = {"Home | Admin": screen()["New patient"]}
        self.assertEqual(run(screens=two, cov=H.DEFAULTS["coverage.md"].replace("New patient", "Home \\| Admin")), "")

class Map(Base):
    def test_a_menu_entry_with_a_final_word_is_not_skipped_for_the_agent(self):
        self.see("Menu", "<hierarchy>%s%s%s%s</hierarchy>" % (node("Pay slips"), node("Approve requests", y=200), node("Submit", y=300), node("Log out", y=400)))
        c = self.map()["screens"]["Menu"]["controls"]
        self.assertEqual((c["Pay slips"], c["Approve requests"]), ({}, {}))
        self.assertIn("skipped", c["Submit"]); self.assertIn("skipped", c["Log out"])
    def test_same_name_twice_is_two_controls(self):
        self.see("List", "<hierarchy>%s%s</hierarchy>" % (node("Edit"), node("Edit", y=200)))
        self.assertEqual(sorted(self.map()["screens"]["List"]["controls"]), ["Edit", "Edit (2)"])
    def test_tap_label_finds_every_listed_name(self):
        x = "<hierarchy>%s%s%s</hierarchy>" % (node("Attendance&#10;Tab 2 of 4"), node("Terms &amp; Conditions", y=200), node("A very long label that goes well past the forty character cut", y=300))
        for name in sm.controls(x): self.assertIsNotNone(ck.find_label(x, name), name)
    def test_common_list_formats(self):
        open(os.path.join(self.f, "modules.txt"), "w").write("1. Payslips - view\n2) Leave — apply\n")
        self.assertEqual(sm.user_list(self.f), ["Payslips", "Leave"])
    def test_a_moved_screen_is_listed_as_a_change(self):
        self.see("Home"); sm.module(self.f, "Home", "Leave"); sm.risk(self.f, "Leave", "low", False); sm.approve(self.f, ["Leave"])
        sm.module(self.f, "Home", "Pay")
        self.assertIn("moved: Home, from Leave to Pay", sm.plan(self.f))

if __name__ == "__main__": unittest.main()
