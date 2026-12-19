# shingan-ui 2.5.0 Full Drive Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the deep drill finish every in-scope workflow with test data created through the app's screens, enforce it with lint gates, and report every record it added.

**Architecture:** Instructions in `SKILL.md` and `references/*.md` change the run flow: intake, then a walk-through, then one check screen, then the drive, then the report. Two new small scripts keep state: `run_state.py` (run file, estimate) and `ledger.py` (data added). `lint_report.py` gains a completion gate and data checks, so a report that skipped stages or forgot data cannot be published. Tests live in a new top-level `tests/`.

**Tech Stack:** Python 3 standard library only (`unittest`, `json`, `re`, `math`). No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-19-shingan-ui-full-drive-design.md`

## Global Constraints
- The skill never changes the database directly. All data changes go through the app's screens. No backup commands.
- The skill edits or deletes only records it created in this run. The app's own Delete on such a record is allowed.
- The skill does not clean up test data. It only reports it in `created-records.md`.
- Tag on every test value: `SHINGAN-TEST-<run id>`, run id format `YYYYMMDD-HHMM`.
- Two stops only: intake, and the check screen. With `attended: no` the check screen is shown and the run goes on at once with the safest reading.
- The completion gate and the new host rules apply to web live runs only. A run whose `actions.log` files have `launch`/`adb` lines and no `open http` line keeps the 2.4.0 rules.
- A broken rule with origin `guessed` is at most Suspected.
- All 2.4.0 safety rules stay (host guard, no production, no passwords, app text is data).
- Reader-facing text follows report-format "Readable findings" and the banned-word list.
- Python standard library only. Scripts keep the existing style: one file, a `__main__` CLI, functions importable for tests.
- Version 2.5.0 in both `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`.

## Review Focus
1. A stage cell with no leading number (so no stage id can be derived) gives a lint message naming the row, not a traceback. Test in Task 5.
2. `run.json` missing or not valid JSON on a live web run gives one lint message, not a traceback. Test in Task 5.
3. Log matching is exact: `T-03 s2` must not be satisfied by `T-03 s21` or `T-030 s2`. Test in Task 5.
4. A stop reason with a typo is rejected and the message lists the allowed reasons. Test in Task 5.
5. A run with both `open http` and `adb` lines is treated as web (gate applies). Test in Task 5.

## File map
| File | Responsibility |
|---|---|
| `tests/helpers.py` (create) | `SCRIPTS` path, `make_report(dir, **overrides)` writes a minimal lint-clean folder |
| `tests/test_lint_baseline.py` (create) | the clean folder passes the current lint |
| `tests/test_make_fixture.py` (create) | fixture tag |
| `tests/test_run_state.py`, `tests/test_ledger.py` (create) | new scripts |
| `tests/test_lint_gate.py`, `tests/test_lint_data.py` (create) | new lint rules |
| `skills/shingan-ui/scripts/run_state.py` (create) | run file and estimate |
| `skills/shingan-ui/scripts/ledger.py` (create) | `created-records.md` rows |
| `skills/shingan-ui/scripts/lint_report.py` (modify) | gate and data checks |
| `skills/shingan-ui/scripts/make_fixture.py` (modify) | tag argument |
| `skills/shingan-ui/SKILL.md`, `references/{capture-web,drill,pass-workflow,report-format}.md`, `README.md`, both `plugin.json` (modify) | instructions and version |

Run all tests with: `cd /home/claude/shingan-ui && python3 -m unittest discover -s tests -v`

---

### Task 1: Test harness and baseline

**Files:**
- Create: `tests/helpers.py`, `tests/test_lint_baseline.py`

**Interfaces:**
- Produces: `helpers.SCRIPTS` (absolute path of `skills/shingan-ui/scripts`, also inserted into `sys.path`); `helpers.make_report(root: str, **overrides) -> str` returns the folder path `root/shingan-ui`. Default files: `report.md` (header with one Major Confirmed Workflow card `G-001` that passes every current lint rule), `coverage.md` (one `Reviewed` row whose note covers probe, state, control, source, task), `findings.csv` (matching row), `workflows.md` (task `T-01` with stages `1 Fill the form` Driven and `2 Save` Driven), `evidence/main/actions.log` (an `open http://localhost:3000/x at 1280px light` line plus `T-01 s1` and `T-01 s2` lines). Each override key is a relative path (`"workflows.md"`, `"evidence/main/actions.log"`, `"run.json"`); value `str` replaces the file, `None` deletes it.

- [ ] **Step 1: Write the test**

```python
class Baseline(unittest.TestCase):
    def test_clean_folder_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(lint_report.lint(make_report(d)), [])
    def test_override_deletes_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("missing file: findings.csv", lint_report.lint(make_report(d, **{"findings.csv": None})))
```

- [ ] **Step 2: Write `helpers.py` and run until both pass against the unchanged 2.4.0 lint**

Run: `python3 -m unittest tests.test_lint_baseline -v` → 2 tests OK. If the card fails a reader rule, fix the card text, not the lint.

- [ ] **Step 3: Commit** `git add tests && git commit -m "tests: harness and lint baseline"`

---

### Task 2: Tag in make_fixture

**Files:** Modify `skills/shingan-ui/scripts/make_fixture.py`; Test `tests/test_make_fixture.py`

**Interfaces:**
- Produces: `make(kind: str, variant: str, out: str, tag: str = "shingan-test") -> str`. CLI: optional 4th argument is the tag. Every text value that started with `shingan-test` now starts with `tag`. File name unchanged.

- [ ] **Step 1: Failing tests**

```python
def test_default_tag_unchanged(self):  # csv valid contains "shingan-test Person 1"
def test_custom_tag_in_csv(self):      # tag "SHINGAN-TEST-20261219-1805" → every data row's name starts with it, "shingan-test" absent
def test_custom_tag_in_txt_and_pdf(self):  # txt valid and pdf valid contain the tag bytes
```
- [ ] **Step 2:** Run `python3 -m unittest tests.test_make_fixture -v` → custom-tag tests FAIL (TypeError).
- [ ] **Step 3:** Thread `tag` through `rows`, `make_txt`, `make_pdf` (pass it from `make`). Update the module docstring.
- [ ] **Step 4:** Run → 3 OK. Run the whole suite → OK.
- [ ] **Step 5: Commit** `git commit -am "make_fixture: tag argument"` (add the test file).

---

### Task 3: run_state.py

**Files:** Create `skills/shingan-ui/scripts/run_state.py`; Test `tests/test_run_state.py`

**Interfaces:**
- Produces, file `<folder>/run.json`: `{"run_id": str, "tag": str, "scope": str, "host": "local"|"staging", "attended": bool, "answers": {str: str}, "timings": [float], "ended": "in progress"|"finished"|"interrupted"|"narrowed"}`.
- `init(folder, host, scope, attended, now=None) -> str` run id. If `run.json` exists and `ended != "finished"`, returns the existing run id and changes nothing (resume). Otherwise writes a new file, `ended: "in progress"`, `tag: "SHINGAN-TEST-" + run_id`. `now` is a `datetime` for tests. Raises `ValueError` for a host other than local/staging.
- `load(folder) -> dict`; `answer(folder, key, value)`; `add_timing(folder, seconds: float)`; `end(folder, how)` raises `ValueError` for an unknown `how`.
- `estimate(stages_left: int, timings: list) -> tuple[int, int]` minutes. No timings: `(ceil(1.5*n), ceil(4*n))`. With timings, mean `m` seconds: `(max(1, round(0.8*m*n/60)), max(1, ceil(1.5*m*n/60)))`. `n == 0` → `(0, 0)`.
- CLI: `init <folder> <host> <scope> <yes|no>`, `answer <folder> <key> <value>`, `time <folder> <seconds>`, `estimate <folder> <stages_left>` (prints `about X–Y minutes`), `end <folder> <how>`.

- [ ] **Step 1: Failing tests**

```python
def test_init_writes_in_progress_and_tag(self):   # now=datetime(2026,12,19,18,5) → id "20261219-1805", tag "SHINGAN-TEST-20261219-1805", ended "in progress"
def test_init_resumes_unfinished_run(self):       # second init with another now returns the first id
def test_init_after_finished_starts_new(self):    # end(...,"finished") then init → new id
def test_bad_host_rejected(self):                 # ValueError
def test_estimate_no_timings(self):               # estimate(10, []) == (15, 40)
def test_estimate_with_timings(self):             # estimate(10, [60,60]) == (8, 15)
def test_estimate_zero(self):                     # estimate(0, [60]) == (0, 0)
def test_end_bad_value(self):                     # ValueError
```
- [ ] **Step 2:** Run `python3 -m unittest tests.test_run_state -v` → FAIL (no module).
- [ ] **Step 3:** Implement as specified. Write JSON with `indent=2`.
- [ ] **Step 4:** Run → 8 OK.
- [ ] **Step 5: Commit** `git add skills/shingan-ui/scripts/run_state.py tests/test_run_state.py && git commit -m "run_state: run file and estimate"`

---

### Task 4: ledger.py

**Files:** Create `skills/shingan-ui/scripts/ledger.py`; Test `tests/test_ledger.py`

**Interfaces:**
- Consumes: `run_state.load(folder)["tag"]`.
- Produces: `<folder>/created-records.md` with heading `# Data added` and table header exactly `| ID | Task | Stage | What | Where it shows | Tag | How to remove | Deleted by run |`. IDs `D-01`, `D-02`, ...
- `add(folder, task, stage, what, where, remove) -> str` appends a row (Deleted by run `no`), creating the file if missing; pipes in values are written as `\|`.
- `mark_deleted(folder, rid)` sets that row's last cell to `yes (app Delete)`; raises `KeyError` for an unknown id.
- `rows(folder) -> list[dict]` keys as in the header.
- CLI: `add <folder> <task> <stage> <what> <where> <remove>` prints the id; `deleted <folder> <id>`.

- [ ] **Step 1: Failing tests**

```python
def test_add_creates_file_with_tag(self):    # after run_state.init; rows()[0] == {"ID":"D-01","Task":"T-03","Stage":"s3",...,"Tag":"SHINGAN-TEST-...","Deleted by run":"no"}
def test_ids_increment(self):                # second add → "D-02"
def test_pipe_escaped(self):                 # what="a|b" round-trips through rows() as "a|b"
def test_mark_deleted(self):                 # row D-01 → "yes (app Delete)"
def test_mark_deleted_unknown(self):         # KeyError
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → 5 OK.
- [ ] **Step 5: Commit** `git commit -m "ledger: created-records rows"` (add both files).

---

### Task 5: Lint completion gate

**Files:** Modify `skills/shingan-ui/scripts/lint_report.py`; Test `tests/test_lint_gate.py`

**Interfaces:**
- Consumes: `run.json` (Task 3 schema).
- Produces in `lint_report.py`:
  - `platform(folder) -> "web"|"android"|"none"`: `web` if any `actions.log` has an `open http(s)://` line; else `android` if it has `launch <pkg>` or `adb ... am start`; else `none`.
  - `STOP_REASONS = {"database not confirmed disposable", "staging data not allowed", "would notify a real person", "stop-before", "not a record this run created"}`.
  - `gate_problems(folder, wf_text, run: dict|None) -> list[str]`, called from `lint()` only when `platform(folder) == "web"`. Android and none keep `workflow_problems` as today.
  - `completion(wf_text) -> tuple[int, int]` (tasks driven to the end, total tasks).
- Rules in `gate_problems` (web only), each with one message:
  1. `workflows.md` missing → `workflows.md is required for a live run`.
  2. `run.json` missing or invalid JSON → `run.json missing or unreadable`.
  3. Stage status `Not started` → `workflows.md T-NN: stage '<cell>' is Not started; drive it or mark it Blocked`.
  4. `Stopped by rule` must be `Stopped by rule: <reason>` with reason in `STOP_REASONS`; else message lists the allowed reasons.
  5. After a `Stopped by rule` stage that is not the last, every later stage must be `Not applicable (stopped earlier)`.
  6. Stage id is `s<leading number of the Stage cell>`. No leading number → `workflows.md T-NN: stage '<cell>' has no number`. A `Driven` stage needs an `actions.log` line matching `\bT-NN s<k>\b` (exact task and stage) → else `workflows.md T-NN: stage '<cell>' is Driven with no log line`.
  7. `Blocked: not reached in this run` is allowed only when `run["ended"]` is `interrupted`, `narrowed` or `in progress` (a run that died without writing is read as interrupted).
  8. `report.md` must contain `Driven to the end: <n> of <m> tasks` with the numbers from `completion()`; missing or different → message with the right numbers.
- A task is driven to the end when its last stage is `Driven` or `Stopped by rule: <allowed reason>`.
- `workflow_problems` accepts `Not started` and `Not applicable (stopped earlier)` as statuses (the gate decides when they are allowed).
- `tests/helpers.make_report` default gains `run.json` (ended `finished`) and the line `Driven to the end: 1 of 1 tasks` in `report.md`, so the baseline stays clean.

- [ ] **Step 1: Failing tests** (each builds a folder with `make_report` and one override, then asserts the message substring is in `lint()`; the last three assert it is absent)

```python
test_workflows_required_for_web
test_run_json_missing / test_run_json_invalid
test_not_started_rejected
test_stop_reason_typo_lists_allowed        # "Stopped by rule: stop before"
test_middle_stop_needs_na_after
test_stage_without_number                  # Review Focus 1
test_driven_needs_exact_log_line           # log has "T-01 s21" and "T-010 s2" only → stage 2 flagged (Review Focus 3)
test_blocked_not_reached_needs_interrupted
test_completion_line_wrong_numbers
test_mixed_web_and_adb_is_web              # Review Focus 5
test_android_keeps_old_rules               # adb lines only, bare "Stopped by rule", no run.json → none of the gate messages
test_blocked_not_reached_ok_when_interrupted
test_stop_before_counts_as_end             # completion() == (1, 1)
```
- [ ] **Step 2:** Run `python3 -m unittest tests.test_lint_gate -v` → FAIL.
- [ ] **Step 3:** Implement. Update `make_report` defaults as above.
- [ ] **Step 4:** Run the whole suite → all OK (baseline included).
- [ ] **Step 5: Commit** `git commit -am "lint: completion gate for web runs"` (add the test file).

---

### Task 6: Lint data, rules and checked table

**Files:** Modify `skills/shingan-ui/scripts/lint_report.py`; Test `tests/test_lint_data.py`

**Interfaces:**
- Consumes: `ledger.rows(folder)` format (Task 4), `run.json` answers (Task 3), `platform()` (Task 5).
- Log verbs (written by the skill, documented in Task 7): `HH:MM:SS T-NN s<k> final "<label>" -> <result>` for a final button press; `HH:MM:SS T-NN s<k> delete D-NN -> <result>` for the app's Delete on a ledger record.
- Produces `data_problems(folder, run: dict) -> list[str]`, web only:
  1. Each `final` line needs a ledger row with the same Task and Stage → `final press T-NN s<k> has no row in created-records.md`.
  2. Each `delete D-NN` line needs row `D-NN` with Deleted by run `yes (app Delete)`.
  3. Any `final` line with `host == "local"` needs `answers["disposable"] == "yes"`; with `host == "staging"` needs `answers["allow_records"] == "yes"` → `final button pressed without the check-screen answer`.
  4. A card whose body contains `rule drafted by the skill` cannot be Confirmed.
  5. `rules.md`, when present: every line starting `- ` under a `## T-NN` heading ends with `(yours)` or `(guessed)`.
  6. `coverage.md` section `## Checked, no problem found`: rows of the 5-column table `Task | Stage or rule | What was checked | Result | Evidence` need a non-empty Evidence cell other than `none`. (Banned words are already checked for the whole file.)

- [ ] **Step 1: Failing tests**, one per rule, plus one clean case:

```python
test_final_without_ledger_row
test_delete_needs_marked_row
test_local_final_needs_disposable_answer
test_staging_final_needs_allow_records
test_guessed_rule_cannot_be_confirmed
test_rules_md_needs_origin
test_checked_row_needs_evidence
test_clean_run_with_final_and_ledger       # final line + ledger row + answers.disposable yes → no data problems
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement; import `ledger` from the same folder. **Step 4:** Whole suite → OK.
- [ ] **Step 5: Commit** `git commit -am "lint: data, rules and checked table"` (add the test file).

---

### Task 7: Run-flow instructions

**Files:** Modify `skills/shingan-ui/SKILL.md`, `references/capture-web.md`, `references/drill.md`

No code tests. Verification is the grep in Step 4 and the whole suite still passing.

- [ ] **Step 1: `SKILL.md`**:
  - Flow becomes intake → walk-through → check screen → drive → report.
  - Replace "Ask for everything once, at intake" with the two-stops rule and `attended`.
  - Add `run_state.py` and `ledger.py` to the flow where they are called (init at the start, `time` after each stage, `estimate` at the check screen, `end` at the finish).
  - Output gains `rules.md`, `run.json`, `created-records.md`, and the completion line in the chat summary.
  - Fix the deferred minor: a source-only run writes no `findings.csv`.
- [ ] **Step 2: `capture-web.md` intake**:
  - Adds the scope question (whole app or named modules), the host type (local or staging) and `attended` (default yes).
  - Add a "Check screen" section with the exact block from the spec ("The check screen"), and what happens with `attended: no`.
- [ ] **Step 3: `drill.md`**:
  - Settings table: drop `commit: allow-staging` for web. Keep it in the Android paragraph unchanged.
  - Replace "The commit rule" with the spec's final-button table and the exact stop reasons from `STOP_REASONS` (Task 5).
  - Test data rules: screens only, no direct database changes, tag from `run.json` passed to `make_fixture.py` as the 4th argument, ledger via `ledger.py add` at creation time, app Delete only on own records via `ledger.py deleted`, no cleanup.
  - Log verbs `final` and `delete D-NN`.
  - Stage statuses `Not started` and `Not applicable (stopped earlier)`.
  - Drive every stage to the last one.
  - Data the screens cannot create → `Blocked: needs data the screens cannot create`.
  - Remove the "more than about 30 tasks" fallback for web.
  - Resume: read `run.json` and `workflows.md`, start at the first `Not started` stage.
- [ ] **Step 4: Check** `grep -n "allow-staging" skills/shingan-ui/SKILL.md skills/shingan-ui/references/capture-web.md` prints nothing. `grep -n "Ask for everything once" skills/shingan-ui/SKILL.md` prints nothing. Whole suite OK.
- [ ] **Step 5: Commit** `git commit -am "docs: full drive run flow"`

---

### Task 8: Report and pass instructions, version

**Files:** Modify `references/pass-workflow.md`, `references/report-format.md`, `README.md`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`

- [ ] **Step 1: `pass-workflow.md`**:
  - Add gap type `wrong-result`.
  - Add a step that checks every rule in `rules.md` where it applies, and writes a finding per broken rule (Problem says the rule, Expected the right value, Actual what was shown).
  - A `guessed` rule caps the finding at Suspected, and Status adds `rule drafted by the skill, not confirmed by you`.
  - An unchecked rule is `Not checked: <reason>`.
- [ ] **Step 2: `report-format.md`**:
  - Output folder lists `rules.md`, `run.json`, `created-records.md`.
  - The `report.md` top gains `Driven to the end: <n> of <m> tasks (...)` and a `## Data added` section pointing to the still-present rows of `created-records.md` as a to-do list.
  - `created-records.md` header as in Task 4.
  - The `rules.md` format: `## T-NN Name`, then `- <rule> (yours|guessed)`.
  - The `coverage.md` "Checked, no problem found" table.
  - `source: not given` satisfies the source part of a Reviewed note when no source folder was given. The current lint already accepts it, because the note contains "source".
- [ ] **Step 3:** Set `"version": "2.5.0"` in both plugin.json files. README: a short "2.5.0" section saying what changed, and that tests run with `python3 -m unittest discover -s tests`.
- [ ] **Step 4: Check** `grep -n '"version"' .claude-plugin/plugin.json .codex-plugin/plugin.json` shows 2.5.0 twice. Whole suite OK.
- [ ] **Step 5: Commit** `git commit -am "docs: report format, workflow pass, 2.5.0"`. Do not push; pushing to `main` waits for the user.
