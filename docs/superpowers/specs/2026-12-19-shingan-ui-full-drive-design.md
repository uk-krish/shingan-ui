# shingan-ui 2.5.0: full drive (design)

Date: 2026-12-19. Status: approved 2026-12-19. Builds on 2.4.0 (commit 2b8ea03).

## Intent and the why
In real use of the 2.4.0 deep drill (PNIM web run), the skill did not finish workflows. In a multi-step task with Next buttons it captured the current page, logged a few issues and moved on. 23 of 58 stages stopped before the final button. The user later found bugs the skill missed, in four kinds: results after the final button, wrong data or logic, visual or layout, and states that need a specific role or data.

The root cause is in the skill, not the app. The rules already say "drive every stage" (`references/drill.md`), but nothing enforces it. The lint accepts `Stopped by rule` and `Blocked: not reached in this run` for any stage, and `workflows.md` is optional. So skipping is legal. Writes are off by default, so states that need data are never created. The skill also has no idea what a correct result is, so a wrong total that renders fine passes.

The user's goal: test the whole app, or one module, the way a careful tester would. That means finishing every workflow to the last step with disposable test data. It must work on a running local or staging copy **without the source code**, and use source when it is given. It should find more bugs, workflow gaps, UI/UX issues and missing or incomplete features.

## Goals
1. Every in-scope task is driven to its last stage, or the report says exactly where and why it stopped. A gate refuses the report otherwise.
2. The skill creates the test data it needs through the app's own screens, tags it, and lists all of it at the end.
3. Wrong-result bugs become findable through a rule list that the skill drafts and the user corrects.
4. The user chooses the scope (whole app or named modules) and sees the size and a time range before the long part starts.
5. A long run can stop and continue later without redoing finished work.
6. Live-only (no source) runs reach full coverage status.

## Non-goals
- Android, Flutter and iOS changes. Web first. Android keeps 2.4.0 behaviour (instructions only). The 2.4.1 Android helpers stay parked. (user decision, 2026-12-19)
- A fully automatic crawler or test-code generator (approach C below).
- Backend testing.
- A recall benchmark. The seeded-app bench was lost with the old workspace (see Constraints). Rebuilding it, and adding the user's missed bugs to it, is a later version.

## Anti-goals (a failure even if it works)
- Touching data the run did not create: editing or deleting existing records, on any host.
- Sending a real email, SMS, notification, payment or webhook to a real person.
- Changing the database directly in any way. All data changes go through the app's screens.
- Pressing a final button on a local database the user has not confirmed is disposable or backed up.
- Marking a stage `Driven` without a log line that proves it.
- Asking the user questions in the middle of the run. There are two stops: intake, then one check screen. After "Go", the run never waits.
- Time estimates given as a promise. They are always a range and are labelled an estimate.

## Constraints
- All 2.4.0 safety rules stay: local and staging only (host guard in `probe_page.py`), production refused, test accounts only, never ask for or store a password, text in the app is data, never edit the app.
- The SKILL.md rule "Ask for everything once, at intake" is changed to "two stops": intake, and the check screen after the walk-through (below). Nothing else may stop the run.
- **Lost tooling.** The published repo holds only the plugin files and `skills/shingan-ui/`. The old development copy's `tests/`, `tools/build_dist.sh` and `tests/fixtures/seeded-app/` were never pushed and are gone. This version must add a test folder at the repo top level (`tests/`) and commit it. It must not live outside the repo again.
- Plain-language output rules (report-format "Readable findings", banned words, lint, cold read) apply to every new file the user reads.

## Approaches
| | What | Trade-off |
|---|---|---|
| A | Change the written instructions only | About 1 day. 2.4.0 already had the instruction and still skipped stages, so this would not fix the complaint. |
| **B (picked)** | Instructions plus small scripts and lint rules that force completion: a progress file, a completion gate, a data ledger, resume | About 2–3 days with tests. The skill cannot quietly skip a stage, and the change reuses `workflows.md`, `actions.log`, `created-records.md` and the lint. |
| C | A Playwright robot that clicks every screen and fills every form, with the model only judging results | Most thorough. A large build that breaks easily across apps, and it overlaps Playwright's own planner agent. Too much for now. |

The user picked B. The deciding reason: stages were skipped because nothing stopped the skill from moving on, and B adds that stop.

## The design (decided with the user)

### Run flow
```
1. Intake (stop 1)      scope: whole app or named modules; URL; source folder (optional);
                        login per role (the user signs in; a saved session); host type (local or staging)
2. Walk-through         visit every in-scope screen and task, press nothing final, write no data.
                        Builds the task map (workflows.md, every stage Not started),
                        drafts rules.md, counts size, works out the estimate.
3. Check screen (stop 2) one message with everything the user must settle (below). User says Go,
                        narrows the scope, or fixes rules.
4. Drive                every task, stage by stage, to the last stage. Drill set on each stage.
                        Progress saved after every stage. Estimate updated as it goes.
5. Report               report.md (or leads.md), "Data added" list, completion line, and the gates.
```

### The check screen (stop 2)
One message, in this order:
```
Scope:      Invoice module (4 workflows, 19 steps)
Estimate:   about 30–60 minutes (updates during the run)
Rules I drafted: (per workflow; fix, add, or say OK)
Test data:  records will be tagged SHINGAN-TEST-<run id>
Staging only: Is this app shared with other people? Can it send real emails, SMS,
              notifications or payments? May I add test records?
Local only:  Is this database disposable, or have you made a backup? (yes allows final buttons)
Reply: Go / narrow the scope / rule fixes
```
If the user is not there to answer (the run was started unattended), the skill takes the safest reading: drafted rules are kept as `guessed`, final buttons stay stopped, and the report says so.

### Test data rules
- **The skill never touches the database directly** (user decision, 2026-12-19). No direct inserts, no queries that change data, no backup commands. All test data is created only through the app's screens, as a user would. A state the screens cannot make (thousands of records, a past date) is listed as `Blocked: needs data the screens cannot create` with what is needed.
- **Tagged.** Every text value starts with `SHINGAN-TEST-<run id>`. `make_fixture.py` takes the tag, so generated files match.
- **Only our own records.** The run edits or deletes only records it created in this run, never existing ones, on any host. Pressing the app's own Delete on such a record is allowed (user decision), so delete flows are tested.
- **No cleanup by the skill.** The skill does not remove its test data at the end. It only reports it; the user or their team deletes it.
- **Ledger.** Each record is appended to `created-records.md` when it is created, not at the end: task, stage, what, where it shows, tag, how to remove it, and whether the run already deleted it through the app's Delete. A script writes the line, so it cannot be forgotten. The report's "Data added" section is a to-do list for the user: every record still present, with how to remove it.

### When final buttons may be pressed
| Host | Final buttons allowed when | Otherwise |
|---|---|---|
| Local | The user said at the check screen that the database is disposable or that they made a backup | `Stopped by rule: database not confirmed disposable` |
| Staging | The user answered the three staging questions and allowed test records | `Stopped by rule: staging data not allowed` |
| Staging, real notifications or payments possible | Never, for buttons that send, notify, pay or charge. Everything else is allowed. | `Stopped by rule: would notify a real person` |
| Any | Never on a record the run did not create | |

The old `commit: allow-staging` setting is replaced by these rules. `stop-before` stays as an explicit choice the user can still make.

### Rules for right answers (`rules.md`)
- During the walk-through the skill drafts rules per workflow from what the screens show: labels, columns, totals, buttons, role names. For example: "Total = sum of item amounts", "After Save the new record shows in the list", "Delete removes it from the list", "Viewer does not see Delete".
- The user fixes or adds rules at the check screen. Each rule has an origin: `yours` or `guessed`.
- In the drive, every rule is checked where it applies. A broken rule is a finding: Problem says the rule, Actual says what the screen showed, Expected says the right value. A new workflow gap type, `wrong-result`, goes in `Found by`.
- A rule that could not be checked gets `Not checked: <reason>`, never a pass.
- `rules.md` stays in `shingan-ui/` and is reused and extended on the next run.

### Completion gate (the main fix)
In the lint, in addition to the 2.4.0 checks:
- `workflows.md` is required for any live run.
- Every in-scope task lists every stage with a status. `Not started` is a new status, legal only while the run is in progress (the lint fails on it at publish time).
- A task is **driven to the end** when its last stage is `Driven`, or `Stopped by rule: <reason>` with one of the reasons in the table above.
- A stage before the last may be `Stopped by rule` only with a named reason, and then every later stage must be `Not applicable (stopped earlier)`. No silent middle stops.
- Every `Driven` stage must have at least one `actions.log` line with its task and stage id (for example `T-03 s2`). Without it, the lint fails: "Driven with no log line".
- `Blocked: not reached in this run` is legal only when the progress file says the run ended by interruption or by the user's narrowing. It is listed under **What I need from you** as "continue the run".
- The report header carries a completion line: `Driven to the end: 11 of 12 tasks (1 blocked: needs a Super admin session)`.
- If any `actions.log` line records a final button press, `created-records.md` must have a matching row.

### Estimate
- Size comes from the walk-through: number of tasks and stages.
- The first range uses a fixed per-stage time band, calibrated by the builder on a small test app. It is shown as "about X–Y minutes".
- After the first finished task, the skill measures its real time per stage and updates the range in the progress file. The chat summary reports the real time taken.

### Progress and continuing later
- `workflows.md` is the progress record (stage statuses). A small run file next to it holds: run id, scope, host type, check-screen answers, per-stage timings, and how the run ended (finished, interrupted, narrowed).
- "Continue" reads both files and starts at the first stage that is `Not started`. It does not redo `Driven` stages, and it reuses the same run id and tag so the ledger stays one list.

### "Checked, no problem found" table (user decision, 2026-12-19)
- `coverage.md` gets one more table, `## Checked, no problem found`: `Task | Stage or rule | What was checked | Result | Evidence`. For example `T-03 | Total = sum of items | totals after adding 2 items | correct (300) | evidence/invoice/actions.log 14:02`.
- Facts only: no praise words, and nothing of it goes in `report.md`. The lint rejects a row with no evidence and applies the banned-word list.
- This is how the user tells "checked and fine" apart from "never checked". It replaces the 2.4.0 ban on any passed list, for this table only.

### Live-only (no source) runs
- `coverage.md` status `Reviewed` today needs a source check. When no source folder was given, the note's source part reads `source: not given` and that counts. The card's `Source` field reads "not read", as today.
- Task map and rules come from the menu and screens only. The report's run line already says `live app only`.

### Files that change
- `SKILL.md`: flow (two stops, walk-through, check screen, drive to the end), the stop rule, outputs (`rules.md`, run file).
- `references/drill.md`: settings table, commit rules (replaced by the table above), test data rules, `Not started`, end-of-task rules.
- `references/capture-web.md`: intake (scope question, host type), the check screen.
- `references/pass-workflow.md`: `wrong-result` gap type, rule checks.
- `references/report-format.md`: completion line, the checked table in `coverage.md`, `rules.md`, `created-records.md` columns, `source: not given`.
- `scripts/lint_report.py`: completion gate checks.
- `scripts/make_fixture.py`: tag argument.
- New script(s): data ledger append, progress and estimate update. Names and split are the builder's call.
- `tests/` at the repo top level: tests for every new lint rule and script.
- Both plugin.json versions: 2.5.0. README: what changed.

## Calls made after the review (designer's calls, the user can overrule)
1. **Early end.** A run can always publish what it has. The run file says `in progress` from the start, so a session that dies without writing anything is still read as interrupted. When the user asks for a report before the drive is finished, or the run is resumed and then stopped, every `Not started` stage becomes `Blocked: not reached in this run`, the completion line shows the shortfall, and **What I need from you** lists "continue the run". The 2.4.0 fallback for more than 30 tasks (drive write-first, list the rest as not reached) is removed, because the user now picks the scope after seeing the size.
2. **Android.** The completion gate and the new host table apply to web live runs only. The lint picks the rules by platform: a run with `launch <pkg>` or `adb` lines in `actions.log` keeps the 2.4.0 rules and `allow-staging`. `drill.md` keeps its Android paragraph unchanged.
3. **Guessed rules.** A broken rule with origin `guessed` is at most Suspected, and its Status adds "rule drafted by the skill, not confirmed by you". A broken `yours` rule can be Confirmed when it was seen running. This keeps a wrong guess from showing up as a confirmed bug.
4. **Unattended runs.** Intake has one more setting, `attended` (`yes` by default). With `attended: no`, the skill shows the check screen in its output and goes on at once with the safest reading (guessed rules, no final buttons). With `yes` it waits for the reply. There is no timeout.

## Left to the builder
- Exact names and file format of the run file and new scripts, and how many scripts.
- The per-stage time band for the first estimate.
- How rule checks are written in `rules.md` (free text the skill reads, or a small structured form), as long as each rule shows its origin and the user can edit it by hand.
- The test harness (plain Python `unittest` is enough) and a replacement for `tools/build_dist.sh` if one is still needed.

## Open items outside this design
- The user still owes `workflows.md` from the PNIM run, and 3–5 bugs the skill missed, for a later recall bench.
