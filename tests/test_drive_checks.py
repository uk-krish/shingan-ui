"""2.15.0: scripted drill checks write their own log lines and never let a save reach the server."""
import os, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(__file__))
import helpers, lint_report, variants
try: import playwright, drive_checks
except ImportError as e:
    if "playwright" in str(e): raise unittest.SkipTest("Playwright not installed")
    drive_checks = None

FIELDS = '<input id="n" name="n" aria-label="Name"><input id="e" type="email" name="e" aria-label="Email">'
PAGES = {
  # sends on every click, no validation, loses typed text, says nothing
  "/bad": '<form id="f"><input id="n" aria-label="Name"><input id="e" inputmode="email" aria-label="Email"><button>Save</button></form><script>f.onsubmit=e=>{e.preventDefault();fetch("/api/save",{method:"POST",body:"x"})}</script>',
  # validates, disables the button, keeps a draft, shows the server's answer
  "/good": '''<form id="f" novalidate><input id="n" name="n" aria-label="Name" required><input id="e" type="email" name="e" aria-label="Email" required><button id="b">Save</button></form><p id="m"></p>
<script>for(const i of [n,e]){i.value=sessionStorage[i.id]||"";i.oninput=()=>sessionStorage[i.id]=i.value}
f.onsubmit=async v=>{v.preventDefault();if(!f.checkValidity()){m.textContent="Check the fields";return}b.disabled=true;m.textContent="Saving";
const r=await fetch("/api/save",{method:"POST"});b.disabled=false;m.textContent=r.ok?"Saved":"Could not save"}</script>''',
  "/native": '<form action="/api/save" method="get">%s<button>Save</button></form>' % FIELDS,
  "/plain": "<p>No form here</p>",
  # saves by itself on load and on a timer, and by beacon
  "/auto": '<form><input aria-label="Name"><button type="button">x</button><button>Save</button></form><script>const s=()=>{fetch("/api/auto",{method:"POST"});navigator.sendBeacon("/api/beacon","x")};s();setInterval(s,100)</script>',
  # saves while the page is being left, the way draft autosave often does
  "/unload": '<form><input aria-label="Name"><button>Save</button></form><script>addEventListener("pagehide",()=>{navigator.sendBeacon("/api/bye","x");fetch("/api/bye2",{method:"POST",keepalive:true})});addEventListener("visibilitychange",()=>navigator.sendBeacon("/api/hidden","x"))</script>',
  "/password": '<form action="/api/in" method="post"><input aria-label="User"><input type="password" aria-label="Password"><button>Sign in</button></form>',
  "/list": '<ul id="u"></ul><script>fetch("/api/items").then(r=>r.json()).then(d=>u.innerHTML=d.map(x=>"<li>"+x).join(""))</script>',
  "/list-ok": '<ul id="u"></ul><p id="m">Loading</p><script>fetch("/api/items").then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{m.textContent=d.length?"":"No items yet";u.innerHTML=d.map(x=>"<li>"+x).join("")}).catch(()=>m.textContent="Could not load items")</script>',
  "/login": "<p>Sign in</p>",
  "/to-login": "<script>location.href='/login'</script>",
  "/jump": '<select aria-label="Type" onchange="location.href=\'/login\'"><option value="a">A</option><option value="b">B</option></select>',
}
HITS = []

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/api"): HITS.append(self.path)
        if path == "/api/items":
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b'["Alpha","Beta"]'); return
        if path == "/away":
            self.send_response(302); self.send_header("Location", "http://127.0.0.2:%d/bad" % self.server.server_port); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGES.get(path, "ok").encode())
    def do_POST(self): HITS.append(self.path); self.send_response(200); self.end_headers()

class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = ThreadingHTTPServer(("0.0.0.0", 0), H); threading.Thread(target=cls.s.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.s.server_port
    @classmethod
    def tearDownClass(cls): cls.s.shutdown(); cls.s.server_close()
    def setUp(self): HITS.clear(); self.out = tempfile.mkdtemp()
    def log(self):
        p = os.path.join(self.out, "actions.log")
        return open(p).read() if os.path.exists(p) else ""

class Variants(Server):
    def test_a_redirect_off_the_allowed_hosts_is_not_used(self):
        self.assertIsNone(variants.capture(self.base + "/away", self.out, "x"))
        self.assertIn("NOT VERIFIED", self.log()); self.assertNotIn("variants x:", self.log())
    def test_a_login_redirect_is_not_used(self):
        self.assertIsNone(variants.capture(self.base + "/to-login", self.out, "x"))
        self.assertNotIn("variants x:", self.log())
    def test_an_option_that_leaves_for_a_login_page_stops_the_capture(self):
        self.assertIsNone(variants.capture(self.base + "/jump", self.out, "x"))
        self.assertIn("NOT VERIFIED", self.log()); self.assertNotIn("variants x:", self.log())

class Drive(Server):
    def run_on(self, path): return drive_checks.run(self.base + path, self.out, "T-01", 1)
    def problems(self, r): return sorted(k for k, v in r.items() if v.get("problem"))
    def test_a_weak_form_is_reported_and_nothing_reaches_the_server(self):
        r = self.run_on("/bad")
        self.assertEqual(HITS, [])
        self.assertEqual(r["double-click"]["writes"], 2)
        self.assertEqual(self.problems(r), ["double-click", "empty-long", "loading", "refresh", "server-error"])
        self.assertIn("skipped", r["invalid"])
    def test_a_sound_form_is_not_reported(self):
        r = self.run_on("/good")
        self.assertEqual(HITS, [])
        self.assertEqual(self.problems(r), [], self.log())
        self.assertEqual(r["double-click"]["writes"], 1)
    def test_a_native_get_form_is_also_held_back(self):
        r = self.run_on("/native")
        self.assertEqual(HITS, []); self.assertGreaterEqual(r["double-click"]["writes"], 1); self.assertIn("skipped", r["loading"])
    def test_saves_the_page_makes_on_its_own_never_reach_the_server(self):
        self.run_on("/auto"); self.assertEqual(HITS, [])
    def test_saves_sent_while_the_page_is_left_never_reach_the_server(self):
        self.run_on("/unload"); time.sleep(0.5); self.assertEqual(HITS, [])
    def test_a_password_form_is_never_filled(self):
        self.assertIsNone(self.run_on("/password")); self.assertEqual(HITS, []); self.assertEqual(drive_checks.run.code, 5)
    def test_a_list_with_no_empty_or_error_message_is_reported(self):
        self.assertEqual(self.problems(self.run_on("/list")), ["state-empty", "state-error"])
    def test_a_list_with_both_messages_is_not_reported(self):
        self.assertEqual(self.problems(self.run_on("/list-ok")), [], self.log())
    def test_the_log_lines_count_for_the_lint_but_result_is_not_claimed(self):
        self.run_on("/bad")
        for c in ("refresh", "empty-long", "double-click", "loading"):
            self.assertEqual(lint_report.check_state(self.log(), "T-01", "1", c), "ran", c)
        self.assertEqual(lint_report.check_state(self.log(), "T-01", "1", "invalid"), "skipped")
        self.assertEqual(lint_report.check_state(self.log(), "T-01", "1", "result"), "missing")
    def test_the_call_is_kept_for_a_replay(self):
        self.run_on("/bad"); self.assertIn('"task": "T-01"', open(os.path.join(self.out, "drive-commands.jsonl")).read())
    def test_no_form_logs_nothing_as_run(self):
        self.assertIsNone(self.run_on("/plain")); self.assertNotIn("T-01 s1", self.log())
    def test_a_redirect_off_the_allowed_hosts_is_refused(self):
        self.assertIsNone(self.run_on("/away")); self.assertIn("NOT VERIFIED", self.log())
    def test_a_host_that_is_not_allowed_is_refused(self):
        self.assertIsNone(drive_checks.run("http://example.com/", self.out, "T-01", 1)); self.assertEqual(drive_checks.run.code, 4)

class Gate(unittest.TestCase):
    LOG = "10:01:00 T-01 s1 double-click -> 2 save requests for two clicks (scripted, server reply faked) [problem]\n"
    def lint(self, extra_cov="", found_by="workflow pass, data-lost"):
        files = {"evidence/main/actions.log": helpers.DEFAULTS["evidence/main/actions.log"] + self.LOG,
                 "coverage.md": helpers.DEFAULTS["coverage.md"] + extra_cov,
                 "report.md": helpers.DEFAULTS["report.md"].replace("workflow pass, data-lost", found_by)}
        return "\n".join(lint_report.lint(helpers.make_report(tempfile.mkdtemp(), **files)))
    def test_a_scripted_problem_needs_a_card_or_a_reason(self):
        self.assertIn("drive double-click", self.lint())
    def test_a_card_or_a_reason_satisfies_it(self):
        self.assertNotIn("drive double-click", self.lint(found_by="drive double-click T-01 s1"))
        self.assertNotIn("drive double-click", self.lint("\nDrive double-click: ignored, fine: the server drops the second request\n"))

if __name__ == "__main__": unittest.main()
