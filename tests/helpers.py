"""Test helpers: the scripts path and a minimal lint-clean report folder."""
import json, os, sys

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
    "report.md": "# Gap report: Demo\nRun: 2026-12-19 · http://localhost:3000 · live app only · Deep\nSkill: shingan-ui " + lint_report.VERSION + "\n\n## Summary\n1 findings: 0 Blocker, 1 Major, 0 Minor\nDriven to the end: 1 of 1 tasks\nStopped before the final button: 0\nChecks skipped: 0 of 24\n\n## Questions for the owner\nNone\n\n" + CARD,
    "run.json": '{"run_id": "20261219-1805", "tag": "SHINGAN-TEST-20261219-1805", "scope": "all", "host": "local", "attended": true, "answers": {}, "timings": [], "ended": "finished"}',
    "coverage.md": "# Coverage\n\nBrowser can: resize to 375, 768 and 1280, hover, keyboard, screenshots; cannot: dark mode, zoom\n\n| Module | Screen | Status | Note |\n|---|---|---|---|\n| Patients | New patient | Reviewed | probe at 375 and 1280, states default and error, controls inspected, source: not given, tasks driven |\n\nActions New patient: has save, cancel; missing none; needless none\nLook New patient: colours 0; colour problem none; required fields marked\nForm New patient: date order none; after expand none; heading ok\n\nConsistency: Not verified: demo fixture has no style data\n",
    "findings.csv": "id,type,module,severity,confidence,title,where,source_file,evidence,found_by\nG-001,workflow,Patients,Major,Confirmed,%s,/patients/new,,evidence/main/actions.log,workflow pass\n" % TITLE,
    "workflows.md": "# Tasks\n\n## T-01 Register a patient (role: Front desk, entry: /patients/new)\n| Stage | Status | Evidence | Note |\n|---|---|---|---|\n| 1 Fill the form | Driven | evidence/main/actions.log | name, phone |\n| 2 Save | Driven | evidence/main/actions.log | saved |\n",
    "evidence/main/actions.log": "10:00:00 open http://localhost:3000/patients/new at 1280px light\n10:00:01 probe /patients/new 375px: 0 small targets, 0 unlabeled controls, ok\n10:00:02 probe /patients/new 768px: 0 small targets, 0 unlabeled controls, ok\n10:00:02 probe /patients/new 1280px: 0 small targets, 0 unlabeled controls, ok\n10:00:10 T-01 s1 measure -> ok\n10:00:11 T-01 s1 back-next -> ok\n10:00:12 T-01 s1 refresh -> ok\n10:00:13 T-01 s1 cancel-button -> ok\n10:00:14 T-01 s1 invalid -> ok\n10:00:15 T-01 s1 empty-long -> ok\n10:00:16 T-01 s1 double-click -> ok\n10:00:17 T-01 s1 loading -> ok\n10:00:18 T-01 s1 keyboard -> ok\n10:00:19 T-01 s1 result -> ok\n10:00:10 T-01 s1 search-back -> ok\n10:00:11 T-01 s1 resize -> ok\n10:00:20 T-01 s2 measure -> ok\n10:00:21 T-01 s2 back-next -> ok\n10:00:22 T-01 s2 refresh -> ok\n10:00:23 T-01 s2 cancel-button -> ok\n10:00:24 T-01 s2 invalid -> ok\n10:00:25 T-01 s2 empty-long -> ok\n10:00:26 T-01 s2 double-click -> ok\n10:00:27 T-01 s2 loading -> ok\n10:00:28 T-01 s2 keyboard -> ok\n10:00:29 T-01 s2 result -> ok\n10:00:20 T-01 s2 search-back -> ok\n10:00:21 T-01 s2 resize -> ok\n",
}

# the screen map and approved plan an Android report needs (lint_report.map_problems)
ANDROID_MAP = {"evidence/map/a.xml": "<hierarchy/>",
    "screens.json": json.dumps({"screens": {"New patient": {"module": "Patients", "roles": [], "dump": "evidence/map/a.xml", "controls": {}}}, "risks": {}, "everywhere": {}}),
    "modules.json": json.dumps({"approved": ["Patients"], "skipped": [], "screens": {"Patients": ["New patient"]}})}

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
