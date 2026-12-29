"""Choosing an option in variants.py never saves, and still reads what the option needs."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers
try: import playwright, variants
except ImportError as e:
    if "playwright" in str(e): raise unittest.SkipTest("Playwright not installed")
    raise
from test_drive_checks import Server, PAGES, HITS

SEL = '<select id="s" aria-label="Type"><option value="a">A</option><option value="b">B</option></select><div id="d"></div>'
PAGES.update({
  # saves on every choice in every way, and needs a real read to show the option's fields
  "/autosave": SEL + """<script>s.onchange=async()=>{fetch("/api/pref",{method:"POST"});navigator.sendBeacon("/api/beacon","x");
const x=new XMLHttpRequest();x.open("PUT","/api/put");x.send();try{new WebSocket(location.origin.replace("http","ws")+"/api/ws")}catch(e){}
fetch("/api/delete-draft");const r=await fetch("/api/items");const n=await r.json();d.innerHTML=s.value=="b"?"<label>"+n[0]+"<input></label>":""}</script>""",
  "/postform": '<form method="post" action="/api/form">' + SEL.replace('id="s"', 'id="s" onchange="this.form.submit()"') + "</form>",
})

class Saves(Server):
    def test_no_choice_writes_to_the_server_and_reads_still_work(self):
        found = variants.capture(self.base + "/autosave", self.out, "x"); time.sleep(0.3)
        self.assertEqual(sorted(set(HITS)), ["/api/items"])
        self.assertEqual([g["field"] for g in found], ["Alpha"], self.log())
        self.assertIn("writes blocked", self.log())
    def test_a_choice_that_posts_the_form_saves_nothing(self):
        self.assertIsNotNone(variants.capture(self.base + "/postform", self.out, "x"), self.log()); self.assertEqual(HITS, [])
