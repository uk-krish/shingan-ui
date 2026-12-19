import json, os, re, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")

class Version(unittest.TestCase):
    def test_skill_and_both_plugins_agree(self):
        skill = open(os.path.join(ROOT, "skills", "shingan-ui", "SKILL.md"), encoding="utf-8").read()
        v = re.search(r"^version: (\S+)$", skill, re.M).group(1)
        for p in (".claude-plugin", ".codex-plugin"):
            self.assertEqual(json.load(open(os.path.join(ROOT, p, "plugin.json")))["version"], v, p)

if __name__ == "__main__":
    unittest.main()
