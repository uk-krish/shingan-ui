import functools, http.server, json, os, tempfile, threading, unittest
import helpers  # noqa: F401
try:
    import probe_page
except ImportError:
    probe_page = None

SITE = {"/": b"""<html><body><h1>Home</h1>
<style>.a:hover{background:#eee} .b:focus{outline:none} a:focus-visible{outline:2px solid blue}</style>
<button class="a">Save</button><button class="b">Plain</button>
<a href="/ok">Fine</a><a class="u" href="/ok">Colour</a><a href="/missing">Broken</a><a href="/logout">Log out</a>
<style>.t{transition:background .3s} .t:hover{background:#ccc} a.u{text-decoration:none} a.u:focus-visible{outline:none} .u:focus{text-decoration:underline}</style>
<button class="t">Slow</button>
<img src="http://127.0.0.2:9/pixel.png" width="1" height="1"><script>fetch("http://127.0.0.2:9/api/save").catch(()=>0)</script>
<a href="/approve?id=1">Approve</a><a href="/api/items">Items</a><a href="/go">Jump</a></body></html>""",
        "/ok": b"<html><body>ok</body></html>"}
REDIRECT = "/go"

class Handler(http.server.BaseHTTPRequestHandler):
    hits = []
    def do_GET(self):
        Handler.hits.append(self.path); body = SITE.get(self.path)
        if self.path == REDIRECT:
            self.send_response(302); self.send_header("Location", "http://example.org/away"); self.end_headers(); return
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

    def test_hover_with_transition_counts(self):
        rows = {r["text"]: r for r in json.load(open(os.path.join(self.out, "home-states.json")))}
        self.assertTrue(rows["Slow"]["hover_changed"])

    def test_focus_by_text_colour_counts(self):
        rows = {r["text"]: r for r in json.load(open(os.path.join(self.out, "home-states.json")))}
        self.assertTrue(rows["Colour"]["focus_visible"])

    def test_requests_to_other_hosts_are_logged_not_blocked(self):
        log = open(os.path.join(self.out, "home-console-network.log")).read()
        self.assertIn("otherhost http://127.0.0.2:9/pixel.png", log)
        self.assertIn("otherhost http://127.0.0.2:9/api/save", log)
        self.assertNotIn("otherhost http://127.0.0.1", log)

    def test_state_changing_and_api_links_not_fetched_and_no_redirect_followed(self):
        for p in ("/approve?id=1", "/api/items"): self.assertNotIn(p, Handler.hits)
        log = open(os.path.join(self.out, "home-console-network.log")).read()
        self.assertNotIn("/away", log)

if __name__ == "__main__":
    unittest.main()

class HostRules(unittest.TestCase):
    def test_env_one_trusts_no_host(self):
        self.assertFalse(probe_page.host_ok("https://app.example.com/", {"SHINGAN_STAGING": "1"}))

    def test_named_hosts_and_intake_host(self):
        self.assertTrue(probe_page.host_ok("https://a.example.com/x", {"SHINGAN_STAGING": "a.example.com, b.example.com"}))
        self.assertFalse(probe_page.host_ok("https://c.example.com/", {"SHINGAN_STAGING": "a.example.com"}))
        self.assertTrue(probe_page.host_ok("https://stg.example.com/", {}, {"stg.example.com"}))
        self.assertFalse(probe_page.host_ok("https://evil.com\\@stg.example.com/", {}, {"stg.example.com"}))

    def test_intake_host_read_from_run_json_only_for_staging(self):
        import json, os, tempfile
        with tempfile.TemporaryDirectory() as d:
            ev = os.path.join(d, "evidence", "main"); os.makedirs(ev)
            json.dump({"host": "staging", "site": "https://stg.example.com/app"}, open(os.path.join(d, "run.json"), "w"))
            self.assertEqual(probe_page.intake_hosts(ev), {"stg.example.com"})
            json.dump({"host": "local", "site": "https://stg.example.com/app"}, open(os.path.join(d, "run.json"), "w"))
            self.assertEqual(probe_page.intake_hosts(ev), set())
