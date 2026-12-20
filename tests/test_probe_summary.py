import unittest
import helpers  # noqa: F401
try:
    import probe_page
except Exception: probe_page = None

@unittest.skipIf(probe_page is None, "playwright not installed")
class Summary(unittest.TestCase):
    # a labelled input has no visible text, so the old count (controls with no text) said "unlabeled" for it
    CONTROLS = [{"text": "Save", "w": 80, "h": 44}, {"text": "", "w": 200, "h": 44}]

    def test_unlabeled_comes_from_the_name_check_not_from_empty_text(self):
        s = probe_page.summarize("/form", 375, self.CONTROLS, [{"level": 1}], [])
        self.assertIn("0 unlabeled controls", s)

    def test_a_control_with_no_name_is_counted(self):
        s = probe_page.summarize("/home", 375, self.CONTROLS, [{"level": 1}], ['<input placeholder="Quick note">'])
        self.assertIn("1 unlabeled control,", s)

if __name__ == "__main__": unittest.main()
