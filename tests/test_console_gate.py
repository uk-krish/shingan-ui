import unittest
import helpers
from helpers import make_report
import tempfile, lint_report

D = helpers.DEFAULTS; REPORT = D["report.md"]; COV = D["coverage.md"]
ERR = "console error: TypeError: cannot read property 'name' of null\n"
NET = "response 500 http://localhost:3000/api/patients\n"

def lint(**files):
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))

class ConsoleGate(unittest.TestCase):
    def test_clean_without_errors(self): self.assertEqual(lint(**{"evidence/main/home-console-network.log": "\n"}), "")

    def test_console_error_needs_a_card_or_a_note(self):
        out = lint(**{"evidence/main/home-console-network.log": ERR})
        self.assertIn("the page logged console errors; write a card (Found by: console)", out)

    def test_card_found_by_console_clears_it(self):
        rep = REPORT.replace("workflow pass, data-lost", "UI pass, console error")
        self.assertNotIn("console errors", lint(**{"evidence/main/home-console-network.log": ERR, "report.md": rep}))

    def test_note_clears_it(self):
        cov = COV + "\nConsole errors: checked, fine: the app logs this on purpose in the test build\n"
        self.assertNotIn("console errors", lint(**{"evidence/main/home-console-network.log": ERR, "coverage.md": cov}))

    def test_note_needs_a_reason(self):
        cov = COV + "\nConsole errors: ignored\n"
        self.assertIn("console errors", lint(**{"evidence/main/home-console-network.log": ERR, "coverage.md": cov}))

    def test_failed_load_line_alone_is_not_a_console_error(self):  # the matching `response` line names the file
        self.assertNotIn("console errors", lint(**{"evidence/main/home-console-network.log": "console error: Failed to load resource: the server responded with a status of 404\n"}))

    def test_failed_request_needs_a_card_or_a_note(self):
        self.assertIn("a request failed; write a card (Found by: network)", lint(**{"evidence/main/home-console-network.log": NET}))

    def test_failed_request_note(self):
        cov = COV + "\nFailed requests: checked, fine: the test server has no /api\n"
        self.assertNotIn("a request failed", lint(**{"evidence/main/home-console-network.log": NET, "coverage.md": cov}))

if __name__ == "__main__": unittest.main()
