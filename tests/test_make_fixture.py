import csv, io, os, tempfile, unittest
import helpers  # noqa: F401  (puts scripts on sys.path)
import make_fixture

TAG = "SHINGAN-TEST-20261219-1805"

def read(kind, tag=None):
    with tempfile.TemporaryDirectory() as d:
        p = make_fixture.make(kind, "valid", d) if tag is None else make_fixture.make(kind, "valid", d, tag)
        return open(p, "rb").read()

class Tag(unittest.TestCase):
    def test_default_tag_unchanged(self):
        self.assertIn(b"shingan-test Person 1", read("csv"))

    def test_custom_tag_in_csv(self):
        data = read("csv", TAG).decode()
        names = [r[0] for r in csv.reader(io.StringIO(data))][1:]
        self.assertTrue(names and all(n.startswith(TAG) for n in names))
        self.assertNotIn("shingan-test", data)

    def test_custom_tag_in_txt_and_pdf(self):
        self.assertIn(TAG.encode(), read("txt", TAG))
        self.assertIn(TAG.encode(), read("pdf", TAG))

if __name__ == "__main__":
    unittest.main()
