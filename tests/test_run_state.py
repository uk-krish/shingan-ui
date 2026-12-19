import os, tempfile, unittest
from datetime import datetime
import helpers  # noqa: F401
import run_state

T1, T2 = datetime(2026, 12, 19, 18, 5), datetime(2026, 12, 20, 9, 30)

class RunState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name
    def tearDown(self): self.tmp.cleanup()

    def test_init_writes_in_progress_and_tag(self):
        self.assertEqual(run_state.init(self.d, "local", "all", True, now=T1), "20261219-1805")
        r = run_state.load(self.d)
        self.assertEqual((r["tag"], r["ended"], r["host"], r["attended"]), ("SHINGAN-TEST-20261219-1805", "in progress", "local", True))

    def test_init_resumes_unfinished_run(self):
        run_state.init(self.d, "local", "all", True, now=T1)
        self.assertEqual(run_state.init(self.d, "local", "all", True, now=T2), "20261219-1805")

    def test_init_after_finished_starts_new(self):
        run_state.init(self.d, "local", "all", True, now=T1); run_state.end(self.d, "finished")
        self.assertEqual(run_state.init(self.d, "staging", "Invoice", False, now=T2), "20261220-0930")

    def test_new_run_keeps_earlier_findings_for_replay(self):
        os.makedirs(self.d, exist_ok=True)
        open(os.path.join(self.d, "findings.csv"), "w").write("id,title\nG-001,Old bug\n")
        run_state.init(self.d, "local", "all", True)
        self.assertEqual(open(os.path.join(self.d, "previous-findings.csv")).read(), "id,title\nG-001,Old bug\n")

    def test_resume_does_not_overwrite_previous_findings(self):
        run_state.init(self.d, "local", "all", True)
        open(os.path.join(self.d, "previous-findings.csv"), "w").write("keep")
        open(os.path.join(self.d, "findings.csv"), "w").write("new")
        run_state.init(self.d, "local", "all", True)
        self.assertEqual(open(os.path.join(self.d, "previous-findings.csv")).read(), "keep")

    def test_first_run_has_no_previous_findings(self):
        run_state.init(self.d, "local", "all", True)
        self.assertFalse(os.path.exists(os.path.join(self.d, "previous-findings.csv")))

    def test_bad_host_rejected(self):
        with self.assertRaises(ValueError): run_state.init(self.d, "production", "all", True, now=T1)

    def test_answer_and_timing_saved(self):
        run_state.init(self.d, "local", "all", True, now=T1)
        run_state.answer(self.d, "disposable", "yes"); run_state.add_timing(self.d, 42)
        r = run_state.load(self.d)
        self.assertEqual((r["answers"], r["timings"]), ({"disposable": "yes"}, [42.0]))

    def test_estimate_no_timings(self): self.assertEqual(run_state.estimate(10, []), (15, 40))
    def test_estimate_with_timings(self): self.assertEqual(run_state.estimate(10, [60, 60]), (8, 15))
    def test_estimate_zero(self): self.assertEqual(run_state.estimate(0, [60]), (0, 0))

    def test_end_bad_value(self):
        run_state.init(self.d, "local", "all", True, now=T1)
        with self.assertRaises(ValueError): run_state.end(self.d, "done")

if __name__ == "__main__":
    unittest.main()

class ReviewFixes(unittest.TestCase):
    def test_unfinished_run_with_other_host_refused(self):  # I3
        with tempfile.TemporaryDirectory() as d:
            run_state.init(d, "local", "all", True, now=T1)
            with self.assertRaises(ValueError) as e: run_state.init(d, "staging", "all", True, now=T2)
            self.assertIn("unfinished run 20261219-1805 on local", str(e.exception))
