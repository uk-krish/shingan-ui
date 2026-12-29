"""2.15.0: scripted drill checks write their own log lines and never let a save reach the server."""
import os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(__file__))
import helpers, lint_report, variants
try: import playwright
except ImportError: raise unittest.SkipTest("Playwright not installed")

FIELDS = '<input id="n" name="n" aria-label="Name"><input id="e" type="email" name="e" aria-label="Email">'
PAGES = {
  # sends on every click, no validation, loses typed text, says nothing
  "/bad": '<form id="f">%s<button>Save</button></form><script>f.onsubmit=e=>{e.preventDefault();fetch("/api/save",{method:"POST",body:"x"})}</script>' % FIELDS,
  # validates, disables the button, keeps a draft, shows the server's answer
  "/good": '''<form id="f" novalidate><input id="n" name="n" aria-label="Name" required><input id="e" type="email" name="e" aria-label="Email" required><button id="b">Save</button></form><p id="m"></p>
<script>for(const i of [n,e]){i.value=sessionStorage[i.id]||"";i.oninput=()=>sessionStorage[i.id]=i.value}
f.onsubmit=async v=>{v.preventDefault();if(!f.checkValidity()){m.textContent="Check the fields";return}b.disabled=true;m.textContent="Saving";
const r=await fetch("/api/save",{method:"POST"});b.disabled=false;m.textContent=r.ok?"Saved":"Could not save"}</script>''',
  "/native": '<form action="/api/save" method="get">%s<button>Save</button></form>' % FIELDS,
  "/plain": "<p>No form here</p>",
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

if __name__ == "__main__": unittest.main()
