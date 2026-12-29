"""2.15.0: axe-core runs on each captured page and its violations reach consistency.json."""
import json, os, sys, tempfile, threading, unittest, functools, http.server
sys.path.insert(0, os.path.dirname(__file__))
import helpers, lint_report, compare_styles as cs, prune_evidence
try: import playwright, probe_page
except ImportError: raise unittest.SkipTest("Playwright not installed")

HEAD = '<!doctype html><html lang="en"><head><title>T</title></head><body><main><h1>T</h1>%s</main></body></html>'

class Axe(unittest.TestCase):
    def capture(self, body):
        site, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        open(os.path.join(site, "p.html"), "w").write(HEAD % body)
        handler = functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=site)
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler); threading.Thread(target=s.serve_forever, daemon=True).start()
        ev = os.path.join(out, "evidence", "main")
        try: probe_page.capture("http://127.0.0.1:%d/p.html" % s.server_port, ev, "p")
        finally: s.shutdown(); s.server_close()
        return out
    def test_a_nameless_list_box_is_a_violation_and_survives_the_prune(self):
        out = self.capture('<select><option>A</option></select>')
        got = cs.compare(out)["axe_violations"]
        self.assertEqual([x["text"] for x in got], ["select-name"])
        self.assertIn("select-name", "\n".join(cs.lines(cs.compare(out))))
        prune_evidence.prune(out)
        self.assertTrue(os.path.exists(os.path.join(out, "evidence", "main", "p-axe.json")))
    def test_a_named_list_box_is_not(self):
        self.assertEqual(cs.compare(self.capture('<label>Size <select><option>A</option></select></label>'))["axe_violations"], [])
    def test_the_lint_asks_for_a_card_or_a_line(self):
        self.assertIn("axe_violations", lint_report.RESULT_KEYS)

if __name__ == "__main__": unittest.main()
