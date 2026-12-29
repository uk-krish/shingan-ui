"""2.16.0: the user signs in by hand and the session is kept; a fixed bug is proven by running its check again."""
import csv, json, os, stat, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import helpers
try: import playwright, login, replay, drive_checks
except ImportError as e:
    if "playwright" in str(e): raise unittest.SkipTest("Playwright not installed")
    raise
from test_drive_checks import Server, PAGES

PAGES["/signin"] = "<script>document.cookie='session=abc'</script><p>Signed in</p>"

class Login(Server):
    def test_the_session_is_saved_for_the_owner_only_and_kept_out_of_git(self):
        path = login.login(self.base + "/signin", "front-desk", self.out, seconds=10, headless=True, on_open=lambda page: page.close())
        self.assertEqual(path, os.path.join(self.out, "auth", "front-desk.json"))
        self.assertEqual(json.load(open(path))["cookies"][0]["name"], "session")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(open(os.path.join(self.out, "auth", ".gitignore")).read(), "*\n")
    def test_a_host_that_is_not_allowed_is_refused(self):
        self.assertIsNone(login.login("http://example.com/", "a", self.out, headless=True))
        self.assertFalse(os.path.exists(os.path.join(self.out, "auth")))
    def test_a_role_name_cannot_leave_the_folder(self):
        with self.assertRaises(ValueError): login.login(self.base + "/signin", "../x", self.out, headless=True)

class Replay(Server):
    def earlier(self, path, found_by):
        ev = os.path.join(self.out, "evidence", "main")
        PAGES["/replay"] = PAGES[path]
        drive_checks.run(self.base + "/replay", ev, "T-01", 1)
        with open(os.path.join(self.out, "previous-findings.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "found_by"]); w.writerow(["G-001", found_by]); w.writerow(["G-002", "UX pass"])
        self.log_path = os.path.join(ev, "actions.log")
    def result(self, now):
        PAGES["/replay"] = PAGES[now]
        return replay.replay(self.out)
    def test_a_bug_still_there(self):
        self.earlier("/bad", "drive double-click T-01 s1")
        self.assertEqual(self.result("/bad"), [("G-001", "Still open")])
        self.assertIn("replay G-001 -> Still open", open(self.log_path).read())
    def test_a_fixed_bug(self):
        self.earlier("/bad", "drive double-click T-01 s1")
        self.assertEqual(self.result("/good"), [("G-001", "Fixed")])
    def test_a_check_that_cannot_run_is_never_called_fixed(self):
        self.earlier("/bad", "drive double-click T-01 s1")
        (gid, res), = self.result("/plain")
        self.assertTrue(res.startswith("Not replayed: "), res)
        self.assertNotIn("replay G-001", open(self.log_path).read())
    def test_a_finding_with_no_kept_call_is_not_called_fixed(self):
        self.earlier("/bad", "drive double-click T-09 s1")
        (gid, res), = self.result("/good")
        self.assertTrue(res.startswith("Not replayed: "), res)

if __name__ == "__main__": unittest.main()
