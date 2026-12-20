import os, tempfile, unittest
import helpers  # noqa: F401
import rounds, run_state
from datetime import datetime

def findings(d, ids):
    open(os.path.join(d, "findings.csv"), "w").write("id,title\n" + "".join("%s,Title %s\n" % (i, i) for i in ids))

class Rounds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name
    def tearDown(self): self.tmp.cleanup()

    def run_round(self, ids, minute):
        run_state.init(self.d, "local", "all", True, now=datetime(2026, 12, 20, 10, minute, 0)); findings(self.d, ids)
        r = rounds.update(self.d); run_state.end(self.d, "finished"); return r

    def test_first_round(self):
        r = self.run_round(["G-001", "G-002"], 1)
        self.assertEqual((r["round"], r["new"], r["stop"]), (1, 2, False))

    def test_same_run_twice_adds_one_round(self):
        run_state.init(self.d, "local", "all", True); findings(self.d, ["G-001"])
        rounds.update(self.d); self.assertEqual(rounds.update(self.d)["round"], 1)

    def test_no_bugs_left_guess(self):
        self.run_round(["G-001", "G-002", "G-003", "G-004"], 1)
        r = self.run_round(["G-001", "G-002", "G-005", "G-006"], 2)  # 4 and 4, 2 shared: N=8, known 6
        self.assertEqual((r["round"], r["new"], r["total"]), (2, 2, 6))
        self.assertNotIn("left", r); self.assertFalse(any("Bugs left" in l for l in rounds.lines(r)))

    def test_stop_after_two_rounds_with_nothing_new(self):
        self.run_round(["G-001", "G-002"], 1)
        r2 = self.run_round(["G-001", "G-002"], 2); self.assertFalse(r2["stop"])
        r3 = self.run_round(["G-001", "G-002"], 3); self.assertTrue(r3["stop"])

    def test_new_finding_resets_stop(self):
        self.run_round(["G-001"], 1); self.run_round(["G-001"], 2)
        self.assertFalse(self.run_round(["G-001", "G-002"], 3)["stop"])

    def test_lines_have_round_and_next(self):
        out = "\n".join(rounds.lines(self.run_round(["G-001"], 1)))
        self.assertIn("Round 1", out); self.assertIn("Next round:", out)

if __name__ == "__main__": unittest.main()
