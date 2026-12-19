import functools, http.server, json, os, tempfile, threading, unittest
import helpers  # noqa: F401
try:
    import probe_page
except ImportError:
    probe_page = None

SITE = {"/": b"""<html><body><h1>Home</h1>
<style>.a:hover{background:#eee} .b:focus{outline:none} a:focus-visible{outline:2px solid blue}</style>
<button class="a">Save</button><button class="b">Plain</button>
<a href="/ok">Fine</a><a href="/missing">Broken</a><a href="/logout">Log out</a></body></html>""",
        "/ok": b"<html><body>ok</body></html>"}

class Handler(http.server.BaseHTTPRequestHandler):
    hits = []
    def do_GET(self):
        Handler.hits.append(self.path); body = SITE.get(self.path)
        self.send_response(200 if body else 404); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body or b"no")
    def log_message(self, *a): pass

@unittest.skipIf(probe_page is None, "playwright not installed")
class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.tmp = tempfile.TemporaryDirectory(); cls.out = os.path.join(cls.tmp.name, "home")
        cls.ok = probe_page.capture("http://127.0.0.1:%d/" % cls.srv.server_port, cls.out, "home")
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.tmp.cleanup()

    def test_three_widths_by_default(self):
        self.assertTrue(self.ok)
        for w in (375, 768, 1280): self.assertTrue(os.path.exists(os.path.join(self.out, "home-checks-%d.json" % w)), w)
        log = open(os.path.join(self.out, "actions.log")).read()
        self.assertIn("at 768px light", log)

    def test_states_recorded(self):
        rows = {r["text"]: r for r in json.load(open(os.path.join(self.out, "home-states.json")))}
        self.assertTrue(rows["Save"]["hover_changed"]); self.assertFalse(rows["Plain"]["hover_changed"])
        self.assertFalse(rows["Plain"]["focus_visible"]); self.assertTrue(rows["Fine"]["focus_visible"])

    def test_dead_link_logged_and_logout_skipped(self):
        log = open(os.path.join(self.out, "home-console-network.log")).read()
        self.assertRegex(log, r"deadlink 404 http://127.0.0.1:\d+/missing")
        self.assertNotIn("/logout", Handler.hits)

if __name__ == "__main__":
    unittest.main()
