"""The user may name the word that marks test records."""
import tempfile, unittest
import helpers  # noqa: F401
import ledger, run_state

class CustomTag(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); run_state.init(self.d, "local", "all", True)
    def test_records_are_accepted_with_the_users_word(self):
        run_state.set_tag(self.d, "demo-test-01")
        self.assertEqual(run_state.load(self.d)["tag"], "demo-test-01")
        ledger.add(self.d, "T-01", "s1", "Leave demo-test-01", "Leave History", "Cancel it")
        with self.assertRaises(ValueError): ledger.add(self.d, "T-01", "s1", "Leave with no tag", "list", "remove")
    def test_a_tag_too_vague_to_find_is_refused(self):
        for bad in ("", "a", "de mo", "x|y-z"):
            with self.assertRaises(ValueError): run_state.set_tag(self.d, bad)
