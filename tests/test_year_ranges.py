"""2.14.0 S2: scripts report the first and last year of a year list; no limit is built in, the agent judges."""
import json, os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
from test_android_drive import Base, node
from test_android_safety import ALOG, lint as alint, run_json
from test_compare_styles import style, checks
from test_lint_consistency import CHECKS, COV, lint
import helpers, compare_styles as cs, lint_report
import android_checks as ck, android_device as ad

def years(*ys, y0=300): return "<hierarchy>%s</hierarchy>" % "".join(node(str(y), (0, y0 + i * 100, 200, y0 + 90 + i * 100), "true") for i, y in enumerate(ys))

class Compare(unittest.TestCase):
    def test_a_year_list_becomes_one_result_with_its_screens(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "evidence", "m"))
            for w in (375, 1280):
                json.dump(dict(checks([style("button")], yearLists=[{"label": "Year", "first": 2000, "last": 2100}]), viewport=[w, 900]), open(os.path.join(d, "evidence", "m", "att-checks-%d.json" % w), "w"))
            r = cs.compare(d)
            self.assertEqual(r["year_ranges"], [{"label": "Year", "first": 2000, "last": 2100, "screens": ["m/att"]}])
            self.assertIn("year list 'Year': 2000 to 2100 on m/att", "\n".join(cs.lines(r)))
    def test_the_lint_wants_a_card_or_a_reason(self):
        f = {"evidence/main/home-checks-1280.json": CHECKS, "evidence/consistency.json": json.dumps({"year_ranges": [{"label": "Year"}]}), "coverage.md": COV}
        self.assertIn("consistency.json has year_ranges results", lint(**f))
        self.assertNotIn("year_ranges", lint(**dict(f, **{"coverage.md": COV + "\nConsistency year_ranges: checked, fine: expiry dates run 20 years\n"})))

class Page(unittest.TestCase):
    def test_page_checks_reads_only_year_lists(self):
        try: from playwright.sync_api import sync_playwright
        except ImportError: self.skipTest("playwright not installed")
        import probe_page
        opts = lambda r: "".join("<option>%s</option>" % x for x in r)
        html = "<label>Year<select><option>Choose</option>%s</select></label><label>Size<select>%s</select></label><label>Port<select>%s</select></label>" % (opts(range(2000, 2101)), opts(["S", "M", "L"]), opts([8080, 9090, 3000]))
        src = open(os.path.join(helpers.SCRIPTS, "page-checks.js"), encoding="utf-8").read()
        with sync_playwright() as p:
            b = probe_page.launch(p); pg = b.new_page(); pg.set_content(html); pg.evaluate("window.tellsProbe = () => ({})")
            got = pg.evaluate(src)["yearLists"]; b.close()
        self.assertEqual(got, [{"label": "Year", "first": 2000, "last": 2100}])

class Dump(unittest.TestCase):
    def test_years_in_a_dump(self):
        self.assertEqual(ck.years(years(2098, 2099, 2100))[0], {2098, 2099, 2100})
    def test_a_date_and_an_id_are_not_a_year_list(self):
        self.assertEqual(ck.years("<hierarchy>%s%s</hierarchy>" % (node("2026", (0, 0, 9, 9)), node("8080", (0, 0, 9, 9))))[0], set())

class Phone(Base):
    PAGES = [years(2000, 2001, 2002), years(2025, 2026, 2027), years(2098, 2099, 2100)]
    def play(self, at):
        """A list of three pages: a swipe up goes one page down, a swipe down goes one page up."""
        pos = [at]; show = lambda: open(os.environ["FAKE_DUMP"], "w").write(self.PAGES[pos[0]]); show()
        def swipe(x1, y1, x2, y2, ms=300): pos[0] = max(0, min(2, pos[0] + (1 if y2 < y1 else -1))); show()
        self.d.swipe = swipe
    def log(self): return open(os.path.join(self.d.out, "actions.log")).read()
    def test_it_scrolls_to_both_ends(self):
        self.play(1); self.assertEqual(self.d.year_range("attendance"), (2000, 2100))
        self.assertIn("years attendance: 2000 to 2100", self.log())
    def test_no_year_list_is_not_verified(self):
        with self.assertRaisesRegex(ad.NotVerified, "no list of years"): self.d.year_range("attendance")
    def test_a_list_that_never_ends_says_so(self):
        n = [2000]
        def swipe(*a, **k): n[0] += 5; open(os.environ["FAKE_DUMP"], "w").write(years(n[0], n[0] + 1, n[0] + 2))
        swipe(); self.d.swipe = swipe
        with self.assertRaisesRegex(ad.NotVerified, "did not reach the end"): self.d.year_range("x", limit=5)
    def test_the_lint_wants_a_card_or_a_reason(self):
        ok = {"run.json": run_json(answers={"backend_confirmed": "yes"})}; log = ALOG + "10:00:09 years attendance: 2000 to 2100\n"
        self.assertIn("Found by: years", alint(log, **ok))
        self.assertEqual(alint(log, **dict(ok, **{"coverage.md": helpers.DEFAULTS["coverage.md"] + "\nYears: checked, fine: birth dates\n"})), "")

if __name__ == "__main__": unittest.main()
