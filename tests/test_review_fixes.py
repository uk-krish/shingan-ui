"""Faults found by the review of 2.16.0: ways a write reached the server, and false results."""
import json, os, sys, tempfile, threading, time, unittest, csv
sys.path.insert(0, os.path.dirname(__file__))
import helpers
try: import playwright, drive_checks, variants, login, replay
except ImportError as e:
    if "playwright" in str(e): raise unittest.SkipTest("Playwright not installed")
    raise
from test_drive_checks import H, Server, PAGES, HITS, ThreadingHTTPServer

GOOD = '<form id="f" novalidate><input aria-label="Name" id="n" required><button id="b">Save</button></form><p id="m"></p>'
def js(body): return "<script>%s</script>" % body
SAVE = "f.onsubmit=async v=>{v.preventDefault();if(!f.checkValidity()){m.textContent='Check the fields';return}b.disabled=true;m.textContent='Saving';%sconst r=await fetch('/api/save',{method:'POST'});b.disabled=false;m.textContent=r.ok?'Saved':'Could not save'}"

PAGES.update({
  "/shared": GOOD + js("const u=URL.createObjectURL(new Blob([\"fetch('\"+location.origin+\"/api/shared',{method:'POST'})\"]));try{new SharedWorker(u)}catch(e){}" + SAVE % ""),
  "/workerws": GOOD + js("const u=URL.createObjectURL(new Blob([\"new WebSocket('\"+location.origin.replace('http','ws')+\"/api/ws')\"]));try{new Worker(u)}catch(e){}" + SAVE % ""),
  "/csrf": GOOD + js(SAVE % "await fetch('/api/csrf');"),
  "/search": '<header><form role="search"><input type="search" aria-label="Find"><button>Go</button></form></header><main>' + GOOD + js(SAVE % "") + "</main>",
  "/gated-button": '<form id="f"><input aria-label="Name" id="n"><button id="b" disabled>Save</button></form>' + js("n.oninput=()=>b.disabled=!n.value;f.onsubmit=e=>e.preventDefault()"),
  "/hidden-button": GOOD.replace('<button id="b">', '<button style="display:none">Old</button><button id="b">') + js(SAVE % ""),
  "/number": '<form><input type="number" aria-label="Qty"><button>Save</button></form>',
  "/welcome": GOOD + js(SAVE % ""),
})
OUTSIDE = []

class R(H):
    def do_GET(self):
        if self.headers.get("Host", "").startswith("127.0.0.2"): OUTSIDE.append(self.path)
        if self.headers.get("Upgrade", "").lower() == "websocket": HITS.append(self.path)
        for path, to in (("/out", "http://127.0.0.2:%d/welcome" % self.server.server_port), ("/moved", "/welcome"), ("/leak", "/leak2")):
            if self.path == path:
                self.send_response(302); self.send_header("Location", to); self.end_headers(); return
        if self.path == "/leak2":
            self.send_response(302); self.send_header("Location", "http://127.0.0.2:%d/x" % self.server.server_port); self.end_headers(); return
        if self.path == "/img": PAGES["/img"] = '<img src="/leak">' + GOOD + js(SAVE % "")
        return super().do_GET()

class Base(Server):
    @classmethod
    def setUpClass(cls):
        cls.s = ThreadingHTTPServer(("0.0.0.0", 0), R); threading.Thread(target=cls.s.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.s.server_port
    def setUp(self): super().setUp(); OUTSIDE.clear()
    def run_on(self, path): return drive_checks.run(self.base + path, self.out, "T-01", 1)
    def problems(self, r): return sorted(k for k, v in r.items() if v.get("problem"))

class Writes(Base):
    def test_a_shared_worker_cannot_save(self): self.run_on("/shared"); time.sleep(0.3); self.assertEqual(HITS, [])
    def test_a_worker_cannot_open_a_socket(self): self.run_on("/workerws"); time.sleep(0.3); self.assertEqual(HITS, [])

class Hosts(Base):
    def test_a_redirect_off_the_hosts_is_never_requested(self):
        self.assertIsNone(self.run_on("/out")); self.assertIsNone(variants.capture(self.base + "/out", self.out, "x")); self.assertEqual(OUTSIDE, [])
    def test_an_image_redirect_off_the_hosts_is_never_requested(self):
        self.run_on("/img"); self.assertEqual(OUTSIDE, [])

class Results(Base):
    def test_a_redirect_to_another_screen_is_not_checked_as_this_one(self):
        self.assertIsNone(self.run_on("/moved")); self.assertEqual(drive_checks.run.code, 3)
    def test_a_token_read_before_the_save_is_not_a_fault(self):
        r = self.run_on("/csrf"); self.assertEqual(self.problems(r), ["refresh"], self.log()); self.assertEqual(r["double-click"]["writes"], 1)
    def test_the_header_search_is_not_the_form(self):
        self.assertEqual(self.problems(self.run_on("/search")), ["refresh"], self.log())
    def test_a_button_disabled_until_filled_is_feedback(self):
        self.assertNotIn("empty-long", self.problems(self.run_on("/gated-button")), self.log())
    def test_a_hidden_button_is_not_clicked(self):
        self.assertEqual(self.run_on("/hidden-button")["double-click"]["writes"], 1)
    def test_long_text_is_not_claimed_when_there_is_no_text_field(self):
        self.run_on("/number"); self.assertIn("5000 characters: not tried", self.log())

class Session(Base):
    def test_only_cookies_of_allowed_hosts_are_kept(self):
        state = {"cookies": [{"domain": "127.0.0.1", "name": "a"}, {"domain": ".example.com", "name": "prod"}],
                 "origins": [{"origin": "https://example.com"}, {"origin": "http://localhost:3000"}]}
        got = login.allowed_only(state, set())
        self.assertEqual([c["name"] for c in got["cookies"]], ["a"]); self.assertEqual([o["origin"] for o in got["origins"]], ["http://localhost:3000"])
    def test_a_missing_session_file_does_not_stop_the_replay(self):
        with open(os.path.join(self.out, "drive-commands.jsonl"), "w") as f:
            f.write(json.dumps({"url": self.base + "/welcome", "out": "evidence/main", "task": "T-01", "stage": "1", "state": "/nowhere.json", "form": "form"}) + "\n")
        with open(os.path.join(self.out, "previous-findings.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "found_by"]); w.writerow(["G-001", "drive refresh T-01 s1"])
        (gid, res), = replay.replay(self.out); self.assertTrue(res.startswith("Not replayed: "), res)

if __name__ == "__main__": unittest.main()
