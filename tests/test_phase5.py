import csv, io, json, os, sys, tempfile, unittest, contextlib
import helpers
from helpers import make_report
import lint_report, readability_pack, probe_page, run_state, compare_styles as cs
from test_compare_styles import style, checks
from datetime import datetime

D = helpers.DEFAULTS; LOG = D["evidence/main/actions.log"]; REPORT = D["report.md"]; COV = D["coverage.md"]
BASIC4 = ("back-next", "refresh", "invalid", "result")
NOT_BASIC = "measure, cancel, empty-long, double-click, loading, keyboard, search-back, resize"

def lint(**files):
    with tempfile.TemporaryDirectory() as d: return "\n".join(lint_report.lint(make_report(d, **files)))

def only(log, keep):  # keep the open/probe lines and only the named checks
    return "".join(l for l in log.splitlines(True) if " T-01 " not in l or any(" %s " % k in l for k in keep))

def with_run(word): return REPORT.replace("live app only · Deep", "live app only · " + word)

class DepthWords(unittest.TestCase):
    def test_deep_is_clean(self): self.assertEqual(lint(), "")
    def test_old_words_rejected(self):
        for old in ("fast pass", "deep pass"): self.assertIn("Run line must end with Basic, Deep or Deep Drill", lint(**{"report.md": with_run(old)}))
    def test_basic_with_four_checks_and_the_list_of_skipped(self):
        rep = with_run("Basic").replace("Stopped before", "Basic did not run: %s\nStopped before" % NOT_BASIC).replace("Checks skipped: 0 of 24", "Checks skipped: 0 of 8")
        self.assertEqual(lint(**{"report.md": rep, "evidence/main/actions.log": only(LOG, BASIC4)}), "")
    def test_basic_must_list_what_it_skipped(self):
        out = lint(**{"report.md": with_run("Basic"), "evidence/main/actions.log": only(LOG, BASIC4)})
        self.assertIn("Basic run needs the line 'Basic did not run: <checks>'", out)
    def test_basic_still_needs_its_four(self):
        rep = with_run("Basic").replace("Stopped before", "Basic did not run: %s\nStopped before" % NOT_BASIC)
        out = lint(**{"report.md": rep, "evidence/main/actions.log": only(LOG, ("back-next", "invalid", "result"))})
        self.assertIn("no line for: refresh", out)
    def test_deep_needs_all_twelve(self):
        self.assertIn("no line for:", lint(**{"evidence/main/actions.log": only(LOG, BASIC4)}))
    def test_deep_drill_needs_extra_views(self):
        self.assertIn("Deep Drill needs views at 1920px, dark and 200% zoom", lint(**{"report.md": with_run("Deep Drill")}))
    def test_deep_drill_with_the_views(self):
        log = LOG + "10:03:00 open http://localhost:3000/ at 1920px light\n10:03:01 open http://localhost:3000/ at 375px dark\n10:03:02 open http://localhost:3000/ at 640px light-zoom200\n"
        self.assertEqual(lint(**{"report.md": with_run("Deep Drill"), "evidence/main/actions.log": log}), "")
    def test_deep_drill_with_a_reason(self):
        rep = with_run("Deep Drill").replace("Stopped before", "Deep Drill views: Not verified: the browser tool cannot set dark mode\nStopped before")
        self.assertEqual(lint(**{"report.md": rep}), "")

class Capability(unittest.TestCase):
    def test_coverage_needs_the_browser_line(self):
        self.assertIn("coverage.md: add 'Browser can: <what the browser can do>'", lint(**{"coverage.md": COV.replace("Browser can: resize to 375, 768 and 1280, hover, keyboard, screenshots; cannot: dark mode, zoom\n\n", "")}))

class QuotedText(unittest.TestCase):
    def test_banned_word_inside_quotes_is_the_apps_own_text(self):
        rep = REPORT + '\nThe button hint reads "Please ensure you save" and the app says `leverage`.\n'
        self.assertNotIn("banned phrase", lint(**{"report.md": rep}))
    def test_banned_word_outside_quotes_still_flagged(self):
        self.assertIn("banned phrase 'ensure'", lint(**{"report.md": REPORT + "\nEnsure you save.\n"}))

class Destructive(unittest.TestCase):
    def test_red_delete_is_not_a_style_fault(self):
        sc = {}
        for i in range(5):
            btn = style("button", text="Delete", radius="0px") if i == 4 else style("button", text="Save", radius="4px")
            sc["m/s%d" % i] = {1280: checks([btn])}
        self.assertEqual(cs.style_mismatches(sc), [])
    def test_a_real_odd_button_still_flagged(self):
        sc = {}
        for i in range(5):
            sc["m/s%d" % i] = {1280: checks([style("button", text="Save", radius="0px" if i == 4 else "4px")])}
        self.assertTrue(cs.style_mismatches(sc))

class LogClean(unittest.TestCase):
    def test_query_and_tokens_removed(self):
        s = probe_page.clean("response 404 https://x.test/a/b?token=abc123&id=7 key eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9abcdef0123456789")
        self.assertNotIn("abc123", s); self.assertNotIn("eyJhbGci", s); self.assertIn("https://x.test/a/b", s)
    def test_plain_text_kept(self):
        self.assertEqual(probe_page.clean("console error: TypeError x of null"), "console error: TypeError x of null")

class ColdRead(unittest.TestCase):
    IDS = ["G-001", "G-002"]
    def test_every_card_answered_once(self): self.assertEqual(readability_pack.answer_problems("G-001: fix the save\nG-002: wrong total", self.IDS), [])
    def test_missing_answer(self): self.assertEqual(readability_pack.answer_problems("G-001: fix the save", self.IDS), ["G-002: no answer"])
    def test_two_answers(self): self.assertEqual(readability_pack.answer_problems("G-001: a\nG-001: b\nG-002: c", self.IDS), ["G-001: 2 answers"])
    def test_cant_tell_on_the_same_line(self): self.assertIn("G-001", readability_pack.flagged("G-001: CAN'T TELL: no steps"))

class Regressed(unittest.TestCase):
    def test_regressed_is_a_result(self):
        out = lint(**{"previous-findings.csv": "id,title\nG-001,Old\n", "evidence/main/actions.log": LOG + "10:09:00 replay G-001 -> bug is back\n",
                      "findings-ledger.csv": "round,run_id,id,title,kind,status\n1,a,G-001,Old,full,found\n2,b,G-001,Old,full,fixed\n",
                      "report.md": REPORT + "\n## Earlier findings\n| Earlier ID | Title | Result |\n|---|---|---|\n| G-001 | Old | Regressed |\n\nRound 2: the bug is back\nNext round: run again\n"})
        self.assertEqual(out, "")
    def test_message_names_regressed(self):
        self.assertIn("Regressed", lint(**{"previous-findings.csv": "id,title\nG-001,Old\n", "report.md": REPORT + "\n## Earlier findings\n| Earlier ID | Title | Result |\n|---|---|---|\n| G-001 | Old | Maybe |\n"}))

class History(unittest.TestCase):
    def test_old_report_is_copied(self):
        d = tempfile.mkdtemp(); run_state.init(d, "local", "all", True, None, datetime(2026, 12, 20, 7, 0, 0))
        open(os.path.join(d, "report.md"), "w").write("old report"); run_state.end(d, "finished")
        run_state.init(d, "local", "all", True, None, datetime(2026, 12, 20, 7, 5, 0))
        self.assertEqual(open(os.path.join(d, "history", "20261220-070000", "report.md")).read(), "old report")

if __name__ == "__main__": unittest.main()
