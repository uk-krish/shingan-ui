import tempfile, unittest
from datetime import datetime
import helpers  # noqa: F401
import ledger, run_state

class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name
        run_state.init(self.d, "local", "all", True, now=datetime(2026, 12, 19, 18, 5))
    def tearDown(self): self.tmp.cleanup()

    def add(self, what="Invoice SHINGAN-TEST-20261219-180500 A"):
        return ledger.add(self.d, "T-03", "s3", what, "Invoices list", "open it and press Delete")

    def test_add_creates_file_with_tag(self):
        self.assertEqual(self.add(), "D-01")
        self.assertEqual(ledger.rows(self.d)[0], {"ID": "D-01", "Task": "T-03", "Stage": "s3", "What": "Invoice SHINGAN-TEST-20261219-180500 A",
            "Where it shows": "Invoices list", "Tag": "SHINGAN-TEST-20261219-180500", "How to remove": "open it and press Delete", "Deleted by run": "no"})

    def test_ids_increment(self):
        self.add(); self.assertEqual(self.add(), "D-02")

    def test_pipe_escaped(self):
        self.add("a|b"); self.assertEqual(ledger.rows(self.d)[0]["What"], "a|b")

    def test_mark_deleted(self):
        self.add(); ledger.mark_deleted(self.d, "D-01")
        self.assertEqual(ledger.rows(self.d)[0]["Deleted by run"], "yes (app Delete)")

    def test_mark_deleted_unknown(self):
        self.add()
        with self.assertRaises(KeyError): ledger.mark_deleted(self.d, "D-09")

if __name__ == "__main__":
    unittest.main()
