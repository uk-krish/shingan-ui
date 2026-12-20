import csv, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "benchmark"))
try:
    import score
except Exception: score = None

@unittest.skipIf(score is None, "playwright not installed")
class Benchmark(unittest.TestCase):
    def app_copy(self, edit=None):
        d = tempfile.mkdtemp(); shutil.copytree(os.path.join(HERE, "..", "benchmark", "app"), d, dirs_exist_ok=True)
        if edit:
            f, a, b = edit; p = os.path.join(d, f); t = open(p).read(); assert a in t; open(p, "w").write(t.replace(a, b))
        return d

    def test_all_script_bugs_found_with_no_false_alarm(self):
        out, _ = score.run_once(); found, false, hits, m = score.score(score.flags(out))
        self.assertEqual((len(found), m, false, hits), (12, 12, [], []))

    def test_a_fixed_bug_is_not_counted(self):  # the scorer must drop B01 when the heading jump is fixed
        out, _ = score.run_once(self.app_copy(("index.html", "<h3>Today</h3>", "<h2>Today</h2>")))
        found, false, _, _ = score.score(score.flags(out))
        self.assertNotIn("B01", found); self.assertEqual(len(found), 11); self.assertEqual(false, [])

    def test_a_new_bug_is_a_false_alarm(self):  # a flag that is not planted must show up as a false alarm
        out, _ = score.run_once(self.app_copy(("form.html", "</body>", "<script>console.error('Boom: new');</script></body>")))
        self.assertEqual([k for k, _ in score.score(score.flags(out))[1]], ["console:Boom"])

    def test_agent_scoring(self):
        f = os.path.join(tempfile.mkdtemp(), "findings.csv")
        with open(f, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["id", "title"]); w.writerow(["G-001", "Order total is wrong: quantity added, 50 x 3 shows 153"]); w.writerow(["G-002", "Tax total 118 looks wrong"])
        import io, contextlib
        b = io.StringIO()
        with contextlib.redirect_stdout(b): score.agent(f)
        self.assertIn("1 of 4", b.getvalue()); self.assertIn("C02", b.getvalue())

if __name__ == "__main__": unittest.main()
