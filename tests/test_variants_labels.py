"""2.13.0: open every option and compare the form (variants), and list labels that start in lowercase (labels)."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers
from helpers import make_report
import lint_report, variants, compare_styles as cs
import android_checks as ck
from test_compare_styles import style, checks
from test_android_drive import Base, node
from test_android_runtime import OK, ALOG, lint as alint
from test_lint_consistency import CHECKS, COV, lint

class Gaps(unittest.TestCase):
    def test_a_field_only_some_options_show_is_a_gap(self):
        g = variants.gaps({"Casual": {"Reason", "Attach document"}, "Sick": {"Reason"}, "Earned": {"Reason", "Attach document"}})
        self.assertEqual(g, [{"field": "Attach document", "has": ["Casual", "Earned"], "lacks": ["Sick"]}])
    def test_same_fields_in_every_option_is_no_gap(self):
        self.assertEqual(variants.gaps({"A": {"x", "y"}, "B": {"x", "y"}}), [])
    def test_one_option_is_nothing_to_compare(self):
        self.assertEqual(variants.gaps({"A": {"x"}}), [])

class Compare(unittest.TestCase):
    def test_variant_files_become_variant_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "evidence", "leave"))
            json.dump([{"chooser": "Leave type", "field": "Attach document", "has": ["Casual"], "lacks": ["Sick"]}], open(os.path.join(d, "evidence", "leave", "apply-variants.json"), "w"))
            r = cs.compare(d)
            self.assertEqual(r["variant_gaps"][0]["field"], "Attach document"); self.assertEqual(r["variant_gaps"][0]["screens"], ["leave/apply"])
            self.assertIn("Attach document", "\n".join(cs.lines(r)))
    def test_lowercase_labels_are_listed(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "evidence", "m"))
            json.dump(checks([style("button", text="Save")], labels=[{"text": "reason for leave"}, {"text": "iPhone model"}, {"text": "Name"}, {"text": "e-mail"}, {"text": "2nd name"}]),
                      open(os.path.join(d, "evidence", "m", "a-checks-1280.json"), "w"))
            self.assertEqual([x["text"] for x in cs.compare(d)["lowercase_labels"]], ["e-mail", "reason for leave"])

class LintGates(unittest.TestCase):
    def files(self, res): return {"evidence/main/home-checks-1280.json": CHECKS, "evidence/consistency.json": json.dumps(res), "coverage.md": COV}
    def test_new_results_need_a_card_or_a_line(self):
        for key in ("variant_gaps", "lowercase_labels"):
            self.assertIn("consistency.json has %s results" % key, lint(**self.files({key: [{"text": "x"}]})))

class AndroidPure(unittest.TestCase):
    def test_lowercase_labels_in_a_dump(self):
        xml = "<hierarchy>%s</hierarchy>" % "".join(node(t, (0, 0, 100, 50)) for t in ("reason for leave", "Name", "ravi@x.com", "iPhone", "12 days", "ok"))
        self.assertEqual([x["text"] for x in ck.lowercase_labels(xml)], ["reason for leave"])
    def test_texts_lists_every_visible_text(self):
        xml = "<hierarchy>%s%s</hierarchy>" % (node("Reason", (0, 0, 9, 9)), node("Attach document", (0, 0, 9, 9)))
        self.assertEqual(ck.texts(xml), {"Reason", "Attach document"})

class AndroidDevice(Base):
    def test_variants_opens_each_option_and_logs_the_gap(self):
        def dump_for(i):
            fields = ["Casual", "Sick", "Reason"] + (["Attach document"] if i == 0 else [])
            open(os.environ["FAKE_DUMP"], "w").write("<hierarchy>%s</hierarchy>" % "".join(node(t, (0, i + 1, 90, i + 50), "true") for t in fields))
        n = [0]
        def before(): dump_for(n[0]); n[0] += 1
        gaps = self.d.variants("leave type", ["Casual", "Sick"], before=before)
        self.assertEqual([g["field"] for g in gaps], ["Attach document"])
        self.assertIn("variants leave type: 2 options, 1 differ", open(os.path.join(self.d.out, "actions.log")).read())
    def test_the_probe_line_counts_lowercase_labels(self):
        open(os.environ["FAKE_DUMP"], "w").write("<hierarchy>%s</hierarchy>" % node("reason for leave", (40, 100, 500, 180)))
        self.d.probe("apply")
        self.assertRegex(open(os.path.join(self.d.out, "actions.log")).read(), r"probe apply \d+dp: \d+ small targets, \d+ unlabeled controls, 1 lowercase labels")

class AndroidGates(unittest.TestCase):
    def log(self, tail): return ALOG.replace("0 small targets, 0 unlabeled controls", "0 small targets, 0 unlabeled controls" + tail, 1)
    def test_lowercase_labels_need_a_card_or_a_reason(self):
        self.assertIn("lowercase labels", alint(self.log(", 2 lowercase labels"), **OK))
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Labels: checked, fine: they are hints\nStopped before")
        self.assertNotIn("lowercase labels", alint(self.log(", 2 lowercase labels"), **dict(OK, **{"report.md": rep})))
    def test_variants_that_differ_need_a_card_or_a_reason(self):
        log = ALOG + "10:00:09 variants leave type: 3 options, 1 differ\n"
        self.assertIn("variants", alint(log, **OK).split("\n")[0].lower() if alint(log, **OK) else "")
        rep = helpers.DEFAULTS["report.md"].replace("Stopped before", "Variants: checked, fine: Sick leave needs no document\nStopped before")
        self.assertEqual(alint(log, **dict(OK, **{"report.md": rep})), "")
