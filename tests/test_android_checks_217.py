"""2.17.0: Android checks a script can prove, and report lines the agent cannot skip."""
import json, os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers, lint_report
import android_checks as ck
import android_device as ad
import android_drive as drv

def node(text="", desc="", hint="", click=False, y=100):
    return '<node text="%s" content-desc="%s" hint="%s" clickable="%s" bounds="[0,%d][400,%d]"/>' % (text, desc, hint, "true" if click else "false", y, y + 60)
def xml(*nodes): return "<hierarchy>%s</hierarchy>" % "".join(nodes)

class Phone(ad.Device):
    """A form reached from a list by "Apply". `back` says what the app does with an edited form."""
    def __init__(self, out, back="lose", keyboard=True, reopen=True, items="same"):
        super().__init__(out=out, staging_confirmed=True)
        self.mode, self.keyboard, self.reopen, self.items = back, keyboard, reopen, items
        self.screen, self.typed, self.draft, self.shown, self.taps, self.query = "form", "", "", False, [], ""
    def _xml(self):
        if self.screen == "form": return xml(node(desc="Apply Leave"), node(text=self.typed, hint="Reason", click=True, y=200), node(desc="Cancel", click=True, y=300), node(desc="Submit leave request", click=True, y=400))
        if self.screen == "dialog": return xml(node(desc="Discard changes?"), node(desc="Keep editing", click=True, y=200))
        if self.screen == "tickets":
            empty = "No tickets match" if self.query and self.items == "says" else "Your support requests will appear here"
            return xml(node(desc="IT Support"), node(text=self.query, hint="Search", click=True, y=200), node(desc=empty, y=300))
        return xml(node(desc="Leave"), node(desc="Apply", click=True, y=200))
    def ui_dump(self, name):
        p = os.path.join(self.out, name + ".xml")
        with open(p, "w") as f: f.write(self._xml())
        return p
    def tap(self, x, y, label=""):
        self.taps.append(label); self.log("tap %d %d %s" % (x, y, label))
        if label == "Apply" and self.reopen: self.screen, self.typed = "form", self.draft
        if label in ("Reason", "Search"): self.shown = self.keyboard
    def type_text(self, text, dump_path=None):
        if self.screen == "form": self.typed = text
        else: self.query = text
    def keyboard_shown(self): return self.shown
    def back(self):
        if self.shown: self.shown = False
        elif self.screen == "dialog": self.screen = "form"
        elif self.screen == "form":
            if self.mode == "warn": self.screen = "dialog"
            elif self.mode != "stay":
                self.draft = self.typed if self.mode == "keep" else ""; self.screen = "list"

class Base(unittest.TestCase):
    def setUp(self): self.out = tempfile.mkdtemp()
    def log(self): return open(os.path.join(self.out, "actions.log")).read()

class BackDraft(Base):
    def go(self, **kw):
        self.d = Phone(self.out, **kw); return drv.back_draft(self.d, "Reason", ["Apply"], "T-01", "1", text="demo draft")
    def test_a_lost_draft_is_a_problem(self):
        self.assertEqual(self.go(), "problem"); self.assertRegex(self.log(), r"T-01 s1 browser-back -> .*lost.*\[problem\]")
    def test_a_kept_draft_is_fine(self):
        self.assertEqual(self.go(back="keep"), "ok"); self.assertNotIn("[problem]", self.log())
    def test_a_warning_is_fine(self): self.assertEqual(self.go(back="warn"), "ok"); self.assertEqual(self.d.screen, "form")
    def test_a_form_that_stays_is_fine(self): self.assertEqual(self.go(back="stay"), "ok")
    def test_no_keyboard_needs_one_back(self): self.assertEqual(self.go(back="keep", keyboard=False), "ok")
    def test_a_form_that_does_not_reopen_is_skipped_not_passed(self):
        self.assertEqual(self.go(reopen=False), "skipped"); self.assertIn("skipped browser-back:", self.log())
    def test_a_missing_field_is_skipped(self):
        self.assertEqual(drv.back_draft(Phone(self.out), "Nope", ["Apply"], "T-01", "1"), "skipped")
    def test_it_never_taps_a_final_button(self):
        with self.assertRaises(ValueError): drv.back_draft(Phone(self.out), "Reason", ["Submit leave request"], "T-01", "1")

class Search(Base):
    def go(self, items):
        d = Phone(self.out, items=items); d.screen = "tickets"; return drv.search_empty(d, "Search", "T-02", "1")
    def test_the_same_empty_text_is_a_problem(self): self.assertEqual(self.go("same"), "problem")
    def test_its_own_message_is_fine(self): self.assertEqual(self.go("says"), "ok")

class MainButton(Base):
    def test_on_screen(self): self.assertEqual(drv.main_button(Phone(self.out), "Submit leave request", "T-01", "1"), "ok")
    def test_off_screen(self):
        self.assertEqual(drv.main_button(Phone(self.out), "Save", "T-01", "1"), "problem"); self.assertRegex(self.log(), r"main-button -> .*\[problem\]")

class Raw(unittest.TestCase):
    def test_machine_values_are_found(self):
        got = [h["text"] for h in ck.raw_values(xml(node(desc="2026-12-29T10:00:00Z"), node(text="APPLIED"), node(desc="MANUAL_FALLBACK"), node(desc="Casual Leave"), node(desc="SUBMIT", click=True), node(desc="HRMS")))]
        self.assertEqual(sorted(got), ["2026-12-29T10:00:00Z", "APPLIED", "MANUAL_FALLBACK"])

COV = ("| Module | Screen | Status | Note |\n|---|---|---|---|\n| Leave | Apply Leave | Partly reviewed | missing: probe |\n")

class Gates(unittest.TestCase):
    def forms(self, line, cards=(), dates=False):
        d = tempfile.mkdtemp()
        if dates:
            os.makedirs(os.path.join(d, "evidence")); open(os.path.join(d, "evidence", "a.xml"), "w").write(xml(node(desc="From date"), node(desc="To date")))
        return lint_report.android_form_problems(d, COV + line, "## Questions for the owner\nNone\n", list(cards))
    def test_every_reviewed_screen_needs_a_form_line(self): self.assertIn("Form Apply Leave:", self.forms("")[0])
    def test_a_full_line_passes(self): self.assertEqual(self.forms("Form Apply Leave: date order ok; after expand ok; heading Not verified: one view only\n"), [])
    def test_a_missing_part_fails(self): self.assertIn("heading", self.forms("Form Apply Leave: date order ok; after expand ok\n")[0])
    def test_a_problem_needs_its_card(self):
        line = "Form Apply Leave: date order problem G-002; after expand ok; heading ok\n"
        self.assertIn("G-002", self.forms(line)[0]); self.assertEqual(self.forms(line, [("G-002", "", "")]), [])
    def test_date_fields_on_screen_refuse_none(self):
        self.assertIn("date", self.forms("Form Apply Leave: date order none; after expand none; heading ok\n", dates=True)[0])
    def test_the_owner_questions_section_is_required(self):
        self.assertIn("Questions for the owner", lint_report.android_form_problems(tempfile.mkdtemp(), "", "# r\n", [])[0])
    def test_a_probe_with_raw_values_needs_a_card(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "evidence")); open(os.path.join(d, "evidence", "actions.log"), "w").write("10:00:00 probe x 388dp: 0 small targets, 0 unlabeled controls, 2 raw values\n")
        self.assertTrue(lint_report.layout_problems(d, [""], [])); self.assertEqual(lint_report.layout_problems(d, ["Raw values: checked, fine: codes are intended"], []), [])
