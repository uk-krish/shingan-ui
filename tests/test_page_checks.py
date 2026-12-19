import os, unittest
import helpers
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PROBE = os.path.join(helpers.SCRIPTS, "..", "references", "sources", "generic-ui-tells", "scripts", "dom-probe.js")
CHECKS = open(os.path.join(helpers.SCRIPTS, "page-checks.js")).read()
PAGE = """<html><head><style>body{font-family:Arial} .alt{font-family:'Courier New'} button{height:40px;border-radius:6px}</style></head><body>
<h1>Patients</h1><h2 class="alt">Recent</h2>
<p>Total: undefined</p><p>Age NaN years</p><p>Hello {{name}}</p><p>Lorem ipsum dolor</p><p>A normal sentence with nullable words.</p>
<p>Seen on 19/12/2026 and 2026-12-20 and Dec 21, 2026</p><p>Fee ₹1,200.00 or Rs 500</p>
<img id="broken" src="data:image/png;base64,AAAA" width="40" height="40" alt="x">
<img id="stretched" src="data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='100' height='50'></svg>" style="width:100px;height:100px" alt="y">
<pre>if (x === null) return undefined; // TODO</pre><p>Version 1.4.12 call 06.12.34.56.78</p>
<img id="lazy" data-src="/x.png" width="40" height="40" alt="z">
<a href="/patients">Patients</a><a href="https://other.example.com/x">Other</a>
<button>Save Changes</button><button>Delete patient</button><label>Name <input type="text"></label>
</body></html>"""

@unittest.skipIf(sync_playwright is None, "playwright not installed")
class PageChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
            pg.route("http://localhost.test/**", lambda r: r.fulfill(body=PAGE, content_type="text/html; charset=utf-8"))
            pg.goto("http://localhost.test/"); pg.wait_for_timeout(300)
            pg.add_script_tag(path=PROBE)
            cls.r = pg.evaluate(CHECKS); b.close()

    def test_old_fields_kept(self):
        for k in ("url", "viewport", "probe", "headings", "controls"): self.assertIn(k, self.r)

    def test_leftovers_found(self):
        hits = {l["match"] for l in self.r["leftovers"]}
        self.assertTrue({"undefined", "NaN", "{{name}}", "Lorem ipsum"} <= hits, hits)
        self.assertFalse(any("nullable" in l["text"] for l in self.r["leftovers"]))

    def test_code_blocks_not_leftovers(self):
        self.assertFalse(any("x === null" in l["text"] for l in self.r["leftovers"]))

    def test_version_and_phone_not_dates(self):
        self.assertFalse(any("1.4" in d or "06.12" in d for d in self.r["formats"]["dates"]), self.r["formats"]["dates"])

    def test_lazy_placeholder_not_broken(self):
        self.assertNotIn("lazy", [i["id"] for i in self.r["images"]["broken"]])

    def test_broken_and_stretched_images(self):
        self.assertIn("broken", [i["id"] for i in self.r["images"]["broken"]])
        self.assertIn("stretched", [i["id"] for i in self.r["images"]["stretched"]])

    def test_styles_by_role(self):
        roles = {s["role"] for s in self.r["styles"]}
        self.assertTrue({"h1", "h2", "body", "button", "input", "link", "label"} <= roles, roles)
        h2 = next(s for s in self.r["styles"] if s["role"] == "h2")
        self.assertEqual(h2["fontFamily"], "Courier New")
        btn = next(s for s in self.r["styles"] if s["role"] == "button")
        self.assertEqual((btn["height"], btn["radius"]), (40, "6px"))

    def test_same_origin_links_only(self):
        self.assertEqual(self.r["links"], ["http://localhost.test/patients"])

    def test_date_and_money_samples(self):
        self.assertEqual(len(self.r["formats"]["dates"]), 3)
        self.assertEqual(len(self.r["formats"]["money"]), 2)

    def test_fonts_field(self):
        self.assertIn("failed", self.r["fonts"]); self.assertIn("Arial", self.r["fonts"]["used"])

if __name__ == "__main__":
    unittest.main()
