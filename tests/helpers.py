"""Test helpers: the scripts path and a minimal lint-clean report folder."""
import os, sys

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "scripts"))
sys.path.insert(0, SCRIPTS)
import lint_report

TITLE = "Patient form loses typed details after pressing Back on the review step"

CARD = """## G-001 · Major · Confirmed · Workflow · %s
**Type:** Workflow · **Module:** Patients · **Severity:** Major · **Confidence:** Confirmed
**Problem:** The patient form collects details over two steps. After pressing Back on the review step, every field is empty again.
**Impact:** Front desk staff must type every detail again, which slows down registration.
**Where:**
- Page: Patients > New patient, /patients/new
- Element: "Back" button, bottom left
**Steps to verify:**
Start state: Front desk account, Patients page.
1. Fill in the name and phone, then press "Next".
2. Press "Back" and look at the fields.
**Expected:** The fields still show what was typed.
**Actual:** All fields are empty.
**Fix idea:** Keep the typed values when the user goes back a step.
**Done when:** After pressing Back, the name and phone fields still show the typed values.
**Status:** Seen running in the app
**Evidence:** evidence/main/actions.log
**Source:** not read
**Environment:** Chromium, 1280px, light, http://localhost:3000/patients/new
**Found by:** workflow pass, data-lost
""" % TITLE

DEFAULTS = {
    "report.md": "# Gap report: Demo\nRun: 2026-12-19 · http://localhost:3000 · live app only · deep pass\nSkill: shingan-ui " + lint_report.VERSION + "\n\n## Summary\n1 findings: 0 Blocker, 1 Major, 0 Minor\nDriven to the end: 1 of 1 tasks\n\n" + CARD,
    "run.json": '{"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": "local", "attended": true, "answers": {}, "timings": [], "ended": "finished"}',
    "coverage.md": "# Coverage\n\n| Module | Screen | Status | Note |\n|---|---|---|---|\n| Patients | New patient | Reviewed | probe at 375 and 1280, states default and error, controls inspected, source: not given, tasks driven |\n\nConsistency: Not verified: demo fixture has no style data\n",
    "findings.csv": "id,type,module,severity,confidence,title,where,source_file,evidence,found_by\nG-001,workflow,Patients,Major,Confirmed,%s,/patients/new,,evidence/main/actions.log,workflow pass\n" % TITLE,
    "workflows.md": "# Tasks\n\n## T-01 Register a patient (role: Front desk, entry: /patients/new)\n| Stage | Status | Evidence | Note |\n|---|---|---|---|\n| 1 Fill the form | Driven | evidence/main/actions.log | name, phone |\n| 2 Save | Driven | evidence/main/actions.log | saved |\n",
    "evidence/main/actions.log": "10:00:00 open http://localhost:3000/patients/new at 1280px light\n10:00:05 T-01 s1 back-next -> fields empty after Back\n10:00:09 T-01 s2 result -> saved message shown\n",
}

def make_report(root, **overrides):
    """Write a lint-clean shingan-ui folder under root. An override value str replaces a file, None deletes it."""
    folder = os.path.join(root, "shingan-ui")
    files = dict(DEFAULTS); files.update(overrides)
    for rel, text in files.items():
        if text is None: continue
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(text)
    return folder
