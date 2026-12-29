import json, os, unittest
import helpers, lint_report

ROOT = os.path.abspath(os.path.join(helpers.SCRIPTS, "..", "..", ".."))
def stamp_problems(d): return [p for p in lint_report.lint(d) if "Skill:" in p]

class Stamp(unittest.TestCase):
    def test_version_file_matches_both_plugin_manifests(self):
        v = open(os.path.join(helpers.SCRIPTS, "..", "VERSION")).read().strip()
        for m in (".claude-plugin", ".codex-plugin"):
            self.assertEqual(json.load(open(os.path.join(ROOT, m, "plugin.json")))["version"], v, m)

    def test_version_is_the_same_in_all_five_places(self):
        import re
        v = open(os.path.join(helpers.SCRIPTS, "..", "VERSION")).read().strip()
        skill = open(os.path.join(helpers.SCRIPTS, "..", "SKILL.md"), encoding="utf-8").read()
        readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
        found = {"SKILL.md": re.search(r"^version: (\S+)", skill, re.M).group(1),
                 "README badge": re.search(r"badge/version-([\d.]+)-", readme).group(1),
                 "README table": re.search(r"^\| \*\*([\d.]+)\*\* \|", readme, re.M).group(1),
                 "report-format example": re.search(r"for example ([\d.]+)>", open(os.path.join(helpers.SCRIPTS, "..", "references", "report-format.md"), encoding="utf-8").read()).group(1)}
        for name, got in found.items(): self.assertEqual(got, v, name)

    def test_the_old_report_is_copied_before_the_new_one_is_written(self):
        skill = open(os.path.join(helpers.SCRIPTS, "..", "SKILL.md"), encoding="utf-8").read()
        self.assertNotIn("bugs left", skill)
        self.assertLess(skill.index("previous/report.md"), skill.index("Write `report.md`"))

    def test_report_with_current_version_passes(self):
        d = helpers.make_report(self.id() and __import__("tempfile").mkdtemp())
        self.assertEqual(stamp_problems(d), [])

    def test_missing_line_flagged(self):
        d = helpers.make_report(__import__("tempfile").mkdtemp(), **{"report.md": helpers.DEFAULTS["report.md"].replace("Skill: shingan-ui %s\n" % lint_report.VERSION, "")})
        self.assertTrue(stamp_problems(d))

    def test_old_version_flagged(self):
        d = helpers.make_report(__import__("tempfile").mkdtemp(), **{"report.md": helpers.DEFAULTS["report.md"].replace("Skill: shingan-ui %s" % lint_report.VERSION, "Skill: shingan-ui 2.4.0")})
        self.assertTrue(any("2.4.0" in p for p in stamp_problems(d)))

if __name__ == "__main__": unittest.main()
