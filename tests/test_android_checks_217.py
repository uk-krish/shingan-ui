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
        if label == "Keep editing": self.screen = "form"
        if label == "Apply" and self.reopen: self.screen, self.typed = "form", self.draft
        if label in ("Reason", "Search"): self.shown = self.keyboard
    def key(self, name): pass
    def swipe(self, x1, y1, x2, y2, ms=300): self.scrolled = y2 < y1
    def _size(self): return 400, 800, None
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
    def test_a_name_that_is_nowhere_is_skipped_not_a_bug(self):
        self.assertEqual(drv.main_button(Phone(self.out), "Save", "T-01", "1"), "skipped"); self.assertIn("skipped main-button:", self.log())

class Shaped(Phone):
    """One dump per screen, given as XML: before typing, after Back, after scrolling."""
    def __init__(self, out, form, after="", scrolled_to=""):
        super().__init__(out); self.a, self.b, self.c, self.scrolled, self.state = form, after, scrolled_to, False, "form"
    def _xml(self):
        if self.scrolled: return self.c or self.a
        if self.state == "back": return self.b
        return self.a.replace('text=""', 'text="%s"' % (self.typed or self.query), 1)
    def type_text(self, text, dump_path=None): self.typed = self.query = text
    def back(self):
        if self.shown: self.shown = False
        else: self.state = "back"

FORM = xml(node(desc="Apply Leave"), node(hint="Reason", click=True, y=200), node(desc="Submit leave request", click=True, y=400))
SEARCH = lambda *extra: xml(node(desc="IT Support"), node(hint="Search", click=True, y=200), node(desc="Your requests will appear here", y=300), *extra)

class Review(Base):
    def test_only_a_text_field_is_ever_tapped_by_field(self):
        for call in (lambda d: drv.search_empty(d, "Submit leave request", "T-01", "1"), lambda d: drv.back_draft(d, "Submit leave request", ["Apply"], "T-01", "1")):
            d = Phone(self.out); self.assertEqual(call(d), "skipped"); self.assertEqual(d.taps, [])
    def test_search_empty_only_types_into_a_search_box(self):
        d = Phone(self.out); self.assertEqual(drv.search_empty(d, "Reason", "T-01", "1"), "skipped"); self.assertEqual(d.taps, [])
    def test_a_list_that_mentions_unsaved_drafts_is_not_a_warning(self):
        d = Shaped(self.out, FORM, xml(node(desc="Leave"), node(desc="Unsaved drafts", y=200), node(desc="Apply", click=True, y=300)))
        self.assertNotEqual(drv.back_draft(d, "Reason", ["Apply"], "T-01", "1"), "ok")
    def test_a_differently_worded_warning_counts_and_keep_is_tapped(self):
        d = Shaped(self.out, FORM, xml(node(desc="Leave page? Your changes will be lost."), node(desc="Stay", click=True, y=200), node(desc="Leave", click=True, y=300)))
        self.assertEqual(drv.back_draft(d, "Reason", ["Apply"], "T-01", "1"), "ok"); self.assertEqual(d.taps[-1], "Stay")
    def test_a_cleared_form_is_a_problem_and_nothing_more_is_tapped(self):
        d = Shaped(self.out, FORM, FORM); self.assertEqual(drv.back_draft(d, "Reason", ["Apply"], "T-01", "1"), "problem"); self.assertEqual(d.taps, ["Reason"])
    def test_a_clear_button_is_not_an_empty_message(self):
        d = Shaped(self.out, SEARCH()); d.a = SEARCH()
        d._xml = lambda: (SEARCH() if not d.query else SEARCH(node(desc="Clear text", click=True, y=400)).replace('text=""', 'text="%s"' % d.query, 1)).replace('text=""', 'text="%s"' % d.query, 1)
        self.assertEqual(drv.search_empty(d, "Search", "T-02", "1"), "problem")
    def test_a_title_is_not_the_main_button(self):
        d = Shaped(self.out, xml(node(desc="Apply Leave"), node(desc="Cancel", click=True, y=200)))
        self.assertEqual(drv.main_button(d, "Apply Leave", "T-01", "1"), "skipped")
    def test_a_button_found_only_by_scrolling_is_off_screen(self):
        d = Shaped(self.out, xml(node(desc="Cancel", click=True)), scrolled_to=xml(node(desc="Submit&#10;request", click=True)))
        self.assertEqual(drv.main_button(d, "Submit request", "T-01", "1"), "problem")
    def test_an_escaped_name_matches(self):
        self.assertEqual(drv.main_button(Shaped(self.out, xml(node(desc="Save &amp; continue", click=True))), "Save & continue", "T-01", "1"), "ok")

class Replay(Base):
    def test_android_findings_are_left_to_the_agent(self):
        import replay
        open(os.path.join(self.out, "previous-findings.csv"), "w").write("id,found_by\nG-001,drive browser-back T-01 s1\n")
        self.assertEqual(replay.replay(self.out), [])

class Raw(unittest.TestCase):
    def test_merged_rows_are_read_line_by_line(self):
        got = [h["text"] for h in ck.raw_values(xml(node(desc="Casual Leave&#10;12 Jan&#10;PENDING", click=True), node(desc="LEAVE_APPLIED&#10;Today")))]
        self.assertEqual(sorted(got), ["LEAVE_APPLIED", "PENDING"])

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
