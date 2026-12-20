import json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "scripts"))
import ledger, run_state, prune_evidence

T0 = datetime(2026, 12, 20, 7, 0, 0)

class Ledger(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.rid = run_state.init(self.d, "local", "all", True, None, T0)
        self.tag = run_state.load(self.d)["tag"]
    def add(self, what="x " , **k): return ledger.add(self.d, "T-01", "s1", what + self.tag, "list", "Delete", **k)

    def test_newline_in_a_cell_keeps_the_record(self):
        self.add("two\nlines "); self.add("b ")
        self.assertEqual([r["ID"] for r in ledger.rows(self.d)], ["D-01", "D-02"])

    def test_bad_row_fails_loud(self):
        self.add()
        with open(os.path.join(self.d, "created-records.md"), "a") as f: f.write("| D-02 | only | three |\n")
        with self.assertRaises(ValueError): ledger.rows(self.d)

    def test_id_is_not_the_row_count(self):
        self.add(); self.add(); self.add()
        p = os.path.join(self.d, "created-records.md"); lines = open(p).read().splitlines(True)
        open(p, "w").write("".join(l for l in lines if not l.startswith("| D-02")))  # row 2 gone, rows 1 and 3 stay
        self.assertEqual(self.add(), "D-04")

class RunState(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); run_state.init(self.d, "local", "all", True, None, T0)
    def cli(self, *a):
        import subprocess
        return subprocess.run([sys.executable, "-I", run_state.__file__, *a], capture_output=True, text=True)

    def test_attended_must_be_yes_or_no(self):
        r = self.cli("init", tempfile.mkdtemp(), "local", "all", "maybe")
        self.assertNotEqual(r.returncode, 0); self.assertIn("yes or no", r.stderr)

    def test_bad_timings_rejected(self):
        for bad in ("-5", "nan", "inf", "0", "abc"):
            with self.assertRaises(ValueError, msg=bad): run_state.add_timing(self.d, bad)
        run_state.add_timing(self.d, "42.5"); self.assertEqual(run_state.load(self.d)["timings"], [42.5])

    def test_an_ended_run_cannot_be_ended_again(self):
        run_state.end(self.d, "finished")
        with self.assertRaises(ValueError): run_state.end(self.d, "interrupted")

    def test_interrupted_can_be_finished_later(self):
        run_state.end(self.d, "interrupted"); run_state.end(self.d, "finished")
        self.assertEqual(run_state.load(self.d)["ended"], "finished")

    def test_same_second_run_gets_its_own_id(self):
        run_state.end(self.d, "finished")
        self.assertEqual(run_state.init(self.d, "local", "all", True, None, T0), "20261220-070000-2")
        run_state.end(self.d, "finished")
        self.assertEqual(run_state.init(self.d, "local", "all", True, None, T0), "20261220-070000-3")

    def test_old_run_is_kept_in_history(self):
        open(os.path.join(self.d, "findings.csv"), "w").write("a,b\n1,2\n")
        run_state.end(self.d, "finished")
        run_state.init(self.d, "local", "all", True, None, T0)  # same second on purpose
        h = os.path.join(self.d, "history", "20261220-070000")
        self.assertEqual(open(os.path.join(h, "findings.csv")).read(), "a,b\n1,2\n")
        self.assertEqual(json.load(open(os.path.join(h, "run.json")))["ended"], "finished")
        self.assertTrue(os.path.exists(os.path.join(self.d, "previous-findings.csv")))

    def test_no_tmp_file_left(self):
        run_state.answer(self.d, "shared", "no"); self.assertNotIn("run.json.tmp", os.listdir(self.d))

class Prune(unittest.TestCase):
    def test_keeps_data_files_the_lint_needs(self):
        d = tempfile.mkdtemp(); ev = os.path.join(d, "evidence"); os.makedirs(os.path.join(ev, "main"))
        keep = ["consistency.json", "main/home-checks-375.json", "main/home-states.json", "main/actions.log"]
        for f in keep + ["main/old.png"]: open(os.path.join(ev, f), "w").write("x")
        open(os.path.join(d, "report.md"), "w").write("nothing cited")
        self.assertEqual(prune_evidence.prune(d), ["evidence/main/old.png"])
        for f in keep: self.assertTrue(os.path.exists(os.path.join(ev, f)), f)

    def test_symlinked_evidence_is_refused(self):
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp(); open(os.path.join(out, "mine.png"), "w").write("x")
        os.symlink(out, os.path.join(d, "evidence"))
        self.assertEqual(prune_evidence.prune(d), []); self.assertTrue(os.path.exists(os.path.join(out, "mine.png")))

    def test_symlinked_file_is_left_alone(self):
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp(); open(os.path.join(out, "mine.png"), "w").write("x")
        os.makedirs(os.path.join(d, "evidence")); os.symlink(os.path.join(out, "mine.png"), os.path.join(d, "evidence", "l.png"))
        prune_evidence.prune(d); self.assertTrue(os.path.exists(os.path.join(out, "mine.png")))

if __name__ == "__main__": unittest.main()
