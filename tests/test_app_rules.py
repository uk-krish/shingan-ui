"""2.14.0 S4: the owner's rules for the whole app live in rules.md under '## App rules', and each one gets a result."""
import sys, os, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_proof_lines import web, COV, card
RULES = "# Rules\n\n## App rules\n- IT Support shows Category before Description (yours)\n- A user can raise a ticket for another person (yours)\n\n## T-01 Register a patient\n- Phone is needed (guessed)\n"
HELD = COV + "\nApp rule #1: held: evidence/main/actions.log\nApp rule #2: held: evidence/main/actions.log\n"

class AppRules(unittest.TestCase):
    def test_no_app_rules_means_nothing_to_do(self):
        self.assertEqual(web(**{"rules.md": "# Rules\n\n## T-01 Register a patient\n- Phone is needed (guessed)\n"}), "")
    def test_every_rule_needs_a_result(self):
        out = web(**{"rules.md": RULES, "coverage.md": HELD.replace("App rule #2", "App rule x")})
        self.assertIn("App rule #2", out); self.assertNotIn("App rule #1", out)
    def test_all_held_is_clean(self): self.assertEqual(web(**{"rules.md": RULES, "coverage.md": HELD}), "")
    def test_not_verified_needs_a_reason(self):
        self.assertEqual(web(**{"rules.md": RULES, "coverage.md": HELD.replace("#2: held: evidence/main/actions.log", "#2: Not verified: no IT Support login")}), "")
        self.assertIn("App rule #2", web(**{"rules.md": RULES, "coverage.md": HELD.replace("#2: held: evidence/main/actions.log", "#2: Not verified")}))
    def test_a_broken_rule_needs_a_card_that_cites_it_and_may_be_confirmed(self):
        c = HELD.replace("#2: held: evidence/main/actions.log", "#2: broken: no field for another person")
        self.assertIn("rule APP #2", web(**{"rules.md": RULES, "coverage.md": c}))
        self.assertEqual(web(**{"rules.md": RULES, "coverage.md": c, "report.md": card("workflow pass, missing-capability on behalf, rule APP #2", "Confirmed")}), "")
    def test_an_app_rule_that_does_not_exist_cannot_be_cited(self):
        self.assertIn("rule APP #9 is not in rules.md", web(**{"rules.md": RULES, "coverage.md": HELD, "report.md": card("workflow pass, needless-element, rule APP #9", "Confirmed")}))
    def test_app_rules_are_the_owners_only(self):
        self.assertIn("(yours)", web(**{"rules.md": RULES.replace("Description (yours)", "Description (guessed)"), "coverage.md": HELD}))
    def test_a_wrong_result_card_may_cite_an_app_rule(self):
        self.assertEqual(web(**{"rules.md": RULES, "coverage.md": HELD.replace("#1: held: evidence/main/actions.log", "#1: broken: Description comes first"), "report.md": card("workflow pass, wrong-result, rule APP #1", "Confirmed")}), "")

if __name__ == "__main__": unittest.main()
