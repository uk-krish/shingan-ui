"""2.14.0 S1 and S3: every reviewed screen has a line that says which actions it has, which are missing, what looks needless."""
import sys, os, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers
from test_android_safety import ALOG, lint, run_json
WEB = helpers.DEFAULTS["evidence/main/actions.log"]
COV, REP = helpers.DEFAULTS["coverage.md"], helpers.DEFAULTS["report.md"]
OK = "Actions New patient: has save, cancel; missing none; needless none"

def web(**f): return lint(WEB, **f)
def cov(line): return COV.replace(OK, line)
def card(found_by, conf="Suspected"):
    r = REP.replace("workflow pass, data-lost", found_by)
    if conf == "Suspected": r = r.replace("· Confirmed ·", "· Suspected ·").replace("**Confidence:** Confirmed", "**Confidence:** Suspected").replace("Seen running in the app", "Needs investigation")
    return r

class Actions(unittest.TestCase):
    def test_the_line_is_in_the_clean_report(self):
        self.assertIn(OK, COV); self.assertEqual(web(), "")
    def test_a_reviewed_screen_without_the_line_fails_on_web_and_android(self):
        for out in (web(**{"coverage.md": cov("")}), lint(ALOG, **{"coverage.md": cov(""), "run.json": run_json(answers={"backend_confirmed": "yes"})})):
            self.assertIn("New patient has no 'Actions New patient:' line", out)
    def test_a_screen_that_was_only_opened_needs_no_line(self):
        c = cov("").replace("| Reviewed | probe at 375 and 1280, states default and error, controls inspected, source: not given, tasks driven |", "| Opened only | say nothing more |")
        self.assertNotIn("Actions New patient", web(**{"coverage.md": c}))
    def test_a_focused_run_needs_no_line(self):
        self.assertNotIn("Actions New patient", web(**{"coverage.md": cov(""), "report.md": REP.replace("Stopped before", "Charter: replay of earlier findings\nStopped before")}))
    def test_every_part_must_be_there(self):
        self.assertIn("needs 'needless", web(**{"coverage.md": cov("Actions New patient: has save; missing none")}))
        self.assertIn("needs 'has", web(**{"coverage.md": cov("Actions New patient: has ; missing none; needless none")}))
    def test_not_verified_with_a_reason_is_accepted(self):
        self.assertEqual(web(**{"coverage.md": cov("Actions New patient: Not verified: the list never loaded")}), "")
    BAD = "Actions New patient: has open; missing bulk: Mark all as read (signal: unread badge); needless none"
    def test_a_missing_action_needs_a_card_for_that_screen(self):
        self.assertIn("missing-capability", web(**{"coverage.md": cov(self.BAD)}))
        self.assertEqual(web(**{"coverage.md": cov(self.BAD), "report.md": card("workflow pass, missing-capability bulk")}), "")
    def test_a_missing_action_names_its_kind_and_signal(self):
        out = web(**{"coverage.md": cov("Actions New patient: has open; missing Mark all as read; needless none"), "report.md": card("workflow pass, missing-capability bulk")})
        self.assertIn("kind", out); self.assertIn("signal:", out)
    def test_on_purpose_with_a_reason_needs_no_card(self):
        self.assertEqual(web(**{"coverage.md": cov("Actions New patient: has open; missing bulk: Mark all as read (signal: unread badge), fine: at most 3 items; needless Draft field, fine: saved drafts exist")}), "")
    def test_a_needless_element_needs_a_card(self):
        line = "Actions New patient: has save; missing none; needless Draft field"
        self.assertIn("needless-element", web(**{"coverage.md": cov(line)}))
        self.assertEqual(web(**{"coverage.md": cov(line), "report.md": card("workflow pass, needless-element")}), "")
    def test_these_cards_are_suspected_unless_an_owner_rule_is_cited(self):
        self.assertIn("must be Suspected", web(**{"report.md": card("workflow pass, missing-capability bulk", "Confirmed")}))
    def test_the_card_names_one_of_the_six_kinds(self):
        self.assertIn("one of: bulk, recovery, freshness, on behalf, export, find", web(**{"report.md": card("workflow pass, missing-capability")}))

LOOK = "Look New patient: colours 0; colour problem none; required fields marked"
class Look(unittest.TestCase):
    def cov(self, line): return COV.replace(LOOK, line)
    def test_the_line_is_in_the_clean_report(self): self.assertIn(LOOK, COV)
    def test_a_reviewed_screen_without_it_fails(self):
        self.assertIn("New patient has no 'Look New patient:' line", web(**{"coverage.md": self.cov("")}))
    def test_colours_is_a_number(self):
        self.assertIn("colours", web(**{"coverage.md": self.cov("Look New patient: colours many; colour problem none; required fields marked")}))
    def test_a_colour_problem_or_an_unmarked_field_needs_a_card(self):
        for line, typ in (("Look New patient: colours 7; colour problem late and absent look the same; required fields marked", "colour-meaning"),
                          ("Look New patient: colours 0; colour problem none; required fields not marked: Phone", "required-mark")):
            self.assertIn(typ, web(**{"coverage.md": self.cov(line)}))
            self.assertEqual(web(**{"coverage.md": self.cov(line), "report.md": card("ux pass, " + typ, "Confirmed")}), "")
    def test_a_screen_with_no_form(self):
        self.assertEqual(web(**{"coverage.md": self.cov(LOOK.replace("marked", "no form"))}), "")

if __name__ == "__main__": unittest.main()
