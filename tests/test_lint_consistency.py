import json, tempfile, unittest
import helpers
from helpers import make_report
import lint_report

COV = helpers.DEFAULTS["coverage.md"]
CHECKS = '{"viewport": [1280, 900], "styles": []}'
RUN = lambda ended="finished": json.dumps({"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": "local",
                                           "attended": True, "answers": {}, "timings": [], "ended": ended})
TITLE = helpers.TITLE

def lint(**files):
    with tempfile.TemporaryDirectory() as d:
        return "\n".join(lint_report.lint(make_report(d, **files)))

class Consistency(unittest.TestCase):
    def test_style_data_without_comparison_is_rejected(self):
        self.assertIn("compare_styles.py", lint(**{"evidence/main/home-checks-1280.json": CHECKS, "coverage.md": COV.split("\n\nConsistency")[0]}))

    def test_style_data_with_comparison_is_clean(self):
        out = lint(**{"evidence/main/home-checks-1280.json": CHECKS, "evidence/consistency.json": "{}", "coverage.md": COV.split("\n\nConsistency")[0]})
        self.assertNotIn("compare_styles", out)

    def test_no_style_data_needs_honest_line(self):
        out = lint(**{"coverage.md": COV.split("\n\nConsistency")[0]})
        self.assertIn("Consistency: Not verified:", out)

    def test_missing_coverage_file_does_not_crash(self):
        self.assertIn("missing file: coverage.md", lint(**{"coverage.md": None}))

    def test_honest_line_is_enough(self):
        self.assertNotIn("Consistency", lint())

class Replay(unittest.TestCase):
    PREV = "id,type,module,severity,confidence,title,where,source_file,evidence,found_by\nG-009,ux,Patients,Minor,Confirmed,Back clears the search,/patients,,x,ux\n"
    LOG = helpers.DEFAULTS["evidence/main/actions.log"]
    def report(self, rows):
        base = helpers.DEFAULTS["report.md"]
        return base.replace("## Summary", "## Summary", 1) + "\n## Earlier findings\n\n| Earlier ID | Title | Result |\n|---|---|---|\n" + rows

    def test_missing_table_is_rejected(self):
        self.assertIn("G-009", lint(**{"previous-findings.csv": self.PREV}))

    def test_still_open_with_replay_line_is_clean(self):
        out = lint(**self.open_files())
        self.assertNotIn("G-009", out)

    def open_files(self):
        card = helpers.CARD.replace("G-001", "G-009").replace(helpers.TITLE, "Back clears the search box on the patient list")
        csv_ = helpers.DEFAULTS["findings.csv"] + "G-009,ux,Patients,Minor,Confirmed,Back clears the search box on the patient list,/patients,,x,ux\n"
        return {"previous-findings.csv": self.PREV, "findings.csv": csv_,
                "report.md": self.report("| G-009 | Back clears the search | Still open |\n") + "\n" + card,
                "evidence/main/actions.log": self.LOG + "10:00:30 replay G-009 -> search still blank after Back\n"}

    def test_still_open_needs_card_and_csv_row(self):
        f = self.open_files(); f["findings.csv"] = helpers.DEFAULTS["findings.csv"]
        self.assertIn("G-009 is Still open but has no row", lint(**f))
        f = self.open_files(); f["report.md"] = self.report("| G-009 | Back clears the search | Still open |\n")
        self.assertIn("has no card", lint(**f))

    def test_result_without_replay_line_is_rejected(self):
        out = lint(**{"previous-findings.csv": self.PREV, "report.md": self.report("| G-009 | Back clears the search | Fixed |\n")})
        self.assertIn("replay G-009", out)

    def test_not_replayed_rejected_when_run_finished(self):
        out = lint(**{"previous-findings.csv": self.PREV, "report.md": self.report("| G-009 | Back clears the search | Not replayed: no time |\n")})
        self.assertIn("G-009", out); self.assertIn("finished", out)

    def test_not_replayed_allowed_when_run_interrupted(self):
        out = lint(**{"previous-findings.csv": self.PREV, "run.json": RUN("interrupted"),
                      "report.md": self.report("| G-009 | Back clears the search | Not replayed: run stopped |\n")})
        self.assertNotIn("G-009", out)

    def test_no_previous_file_means_no_gate(self):
        self.assertNotIn("Earlier findings", lint())

if __name__ == "__main__":
    unittest.main()

class Results(unittest.TestCase):
    COV = COV.split("\n\nConsistency")[0]
    def files(self, cons, extra_cov="", log_extra="", states=True):
        f = {"evidence/main/home-checks-1280.json": CHECKS, "evidence/consistency.json": json.dumps(cons),
             "coverage.md": self.COV + "\n" + extra_cov, "evidence/main/actions.log": helpers.DEFAULTS["evidence/main/actions.log"] + log_extra}
        if states: f["evidence/main/home-states.json"] = "[]"
        return f
    LINKS = "10:00:20 links /: 5 same-host links checked, 0 dead\n"

    def test_result_without_card_or_line_is_rejected(self):
        out = lint(**self.files({"near_colors": [["a", "b"]]}, log_extra=self.LINKS))
        self.assertIn("consistency.json has near_colors", out)

    def test_result_with_ignore_line_is_clean(self):
        out = lint(**self.files({"near_colors": [["a", "b"]]}, "Consistency near_colors: ignored, fine: both are the brand blue", self.LINKS))
        self.assertNotIn("near_colors", out)

    def test_result_with_card_is_clean(self):
        card = helpers.CARD.replace("workflow pass, data-lost", "consistency scale")
        rep = helpers.DEFAULTS["report.md"].replace(helpers.CARD, card)
        out = lint(**dict(self.files({"scale": [{"kind": "text sizes"}]}, log_extra=self.LINKS), **{"report.md": rep}))
        self.assertNotIn("consistency.json has scale", out)

    def test_hover_and_dead_links_not_run_need_honest_lines(self):
        out = lint(**self.files({}, states=False))
        self.assertIn("Hover and focus: Not verified:", out); self.assertIn("Dead links: Not verified:", out)
        ok = lint(**self.files({}, "Hover and focus: Not verified: browser tool cannot hover\nDead links: Not verified: no script run", states=False))
        self.assertNotIn("Hover and focus", ok); self.assertNotIn("Dead links", ok)

class RoundLines(unittest.TestCase):
    LEDGER = "round,run_id,id,title\n2,20261220-100000,G-001,x\n"
    def test_ledger_needs_round_and_next_lines(self):
        out = lint(**{"findings-ledger.csv": self.LEDGER})
        self.assertIn("missing 'Round 2:", out); self.assertIn("missing 'Next round:", out)

    def test_round_must_match_ledger(self):
        rep = helpers.DEFAULTS["report.md"].replace("\n## Summary", "\nRound 1: 1 finding\nNext round: stop\n\n## Summary", 1)
        self.assertIn("says Round 1 but findings-ledger.csv is at round 2", lint(**{"findings-ledger.csv": self.LEDGER, "report.md": rep}))

    def test_matching_lines_are_clean(self):
        rep = helpers.DEFAULTS["report.md"].replace("\n## Summary", "\nRound 2: 1 finding, 0 new\nNext round: run once more\n\n## Summary", 1)
        self.assertNotIn("Round", lint(**{"findings-ledger.csv": self.LEDGER, "report.md": rep}))

    def test_no_ledger_no_lines_needed(self):
        self.assertNotIn("Round", lint())

class OtherHosts(unittest.TestCase):
    NET = {"evidence/main/home-console-network.log": "otherhost http://api.example.com/v1/save\notherhost http://api.example.com/v1/list\n"}

    def test_other_host_without_note_is_rejected_once_per_host(self):
        out = lint(**self.NET)
        self.assertEqual(len([l for l in out.splitlines() if "api.example.com" in l]), 1)
        self.assertIn("Other host api.example.com:", out)

    def test_note_clears_it(self):
        cov = helpers.DEFAULTS["coverage.md"] + "Other host api.example.com: checked, fine: this is the staging API the user named\n"
        self.assertNotIn("api.example.com", lint(**dict(self.NET, **{"coverage.md": cov})))

    def test_no_other_host_no_note(self):
        self.assertNotIn("Other host", lint())
