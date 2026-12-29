# The deep drill: drive every task, stage by stage

For an Android or Flutter app, read `drill-android.md` after this file; it maps the 12 checks to phone actions.

A page check looks at one screen. A task has stages, and most stages have no address of their own: Map fields in an import only exists after a file was uploaded. This file says how to find every task in the app and drive each stage with no human in the loop. It applies to web and Android. Judging screens one by one is not enough; judge the journey.

## Settings
Web: scope, host type (local or staging), a saved login per role (the user signs in; you never take a password) and `attended`, all at intake; the data questions at the check screen (`capture-web.md`). The run file `run.json` keeps them (`scripts/run_state.py`).

Android keeps the 2.4.0 settings, asked once at intake:
| Setting | Values | Default |
|---|---|---|
| `commit` | `stop-before`, `allow-staging` | `stop-before` |
| `data` | `generate`, or files the user supplies | `generate` |
| sessions | one saved login per role | the device's current session |

`allow-staging` counts only when the user wrote it in the request and the host passed the staging check (`capture-web.md`, "Production is refused").

## Task map (before capture)
During the walk-through, from the menu and the screens (and the source when given), list every task: a thing a user comes to do that takes more than one step, or that changes data. Write `shingan-ui/workflows.md`, one section per task:

```
## T-03 Register a patient (role: Front desk, entry: /patients/new)
| Stage | Status | Evidence | Note |
|---|---|---|---|
| 1 Fill the form | Driven | evidence/patients/actions.log | name, date of birth, phone |
| 2 Validate | Driven | evidence/patients/t03-s2-error.png | blank form shows 3 errors |
| 3 Save | Stopped by rule | none | commit=stop-before |
```

**Order tasks by what they need.** Some tasks only have something to work on after another task has made it: a worklist stays empty until an appointment exists, an estimate needs a visit, a check-in needs an appointment. If a task needs a record that another task creates, add `needs: T-NN` to its heading, for example `## T-14 Verify eligibility (role: Front desk, entry: /eligibility, needs: T-06)`, and list T-06 before it in `workflows.md` and drive T-06 to its last stage first (the lint rejects a `needs:` task that is missing, listed later, or part of a loop) (with the test data rules, when the database is disposable). Never mark a stage "Blocked: no qualifying record" until the task that creates that record has been driven or was itself stopped for an allowed reason; then write that task's id in the reason.
The Stage cell starts with the stage number (`3 Save`); the log uses it as `s3`. Stage status is exactly one of:
- `Not started`: written by the walk-through. Legal only while the run is in progress; the lint rejects it in a published report.
- `Driven`: you reached the stage and ran the drill set on it. Evidence names a file or the `actions.log` lines, and `actions.log` has a line with its task and stage (`T-03 s3`).
- `Stopped by rule: <reason>`: a final button you may not press. The reason is exactly one of: `database not confirmed disposable`, `staging data not allowed`, `would notify a real person`, `stop-before`, `not a record this run created`.
- `Not applicable (stopped earlier)`: every stage after a stop in the middle of a task.
- `Blocked: <what is needed>`: you could not reach it. Say what unblocks it, for example `Blocked: needs a Super admin session`, `Blocked: needs data the screens cannot create (5,000 invoices)`. `Blocked: not reached in this run` is only for a run that was interrupted or narrowed.
- `Not applicable`: the app has no such stage.
Drive every task to its last stage. The report carries `Driven to the end: N of M tasks` and, on the next line, `Stopped before the final button: K` (K is the number of tasks with a `Stopped by rule` stage; write 0 when none); a task counts when its last stage is `Driven` or `Stopped by rule: <reason>`. Android runs keep the 2.4.0 statuses (`Stopped by rule` with no reason, and the rule of driving write tasks first when there are more than about 30).

## The drill set (run on every driven stage)
Each check writes one `actions.log` line as `HH:MM:SS T-03 s2 <check> -> <what happened>`. The check names are exactly: `measure`, `back-next`, `refresh`, `cancel-button` (also `escape`, `click-outside`, `close-x`, `browser-back`), `invalid`, `empty-long` (also `boundary`), `double-click`, `loading`, `keyboard`, `result` (also `readback`), `search-back`, `resize`. A check that cannot apply to the stage (no search box, no dialog) gets `HH:MM:SS T-03 s2 skipped <check>: <reason>`. A `Basic` run logs only `back-next`, `refresh`, `invalid` and `result` on each stage (it still drives every step) and writes `Basic did not run: <the other 8>` in `report.md`. Otherwise, the lint rejects a `Driven` stage that has neither line for each of the twelve checks; for `cancel`, one of the five ways is enough, and you still log each way the stage has. A final button press is `HH:MM:SS T-03 s3 final "<label>" -> <what happened>`; the app's Delete on a record from the ledger is `HH:MM:SS T-03 s5 delete D-02 -> <what happened>`. Every page load also gets `HH:MM:SS open <full URL> at <width>px <light|dark>`; without an `open` line the lint treats the run as source-only. Use only actions (click, type, upload, key press, navigate, resize) and reads. Never run in-page code that changes data.
1. **Measure.** The page probe at 375 and 1280 wide (labels, target sizes, headings, contrast). One proof line per width.
2. **Back and Next.** Press the app's Back, then Next. Is the data you entered kept?
3. **Refresh.** Reload at this stage. Is the work kept, or are you sent to the start with no message?
4. **Cancel or close, every way.** With data entered, try each way out the stage has: the Cancel button, Escape, a click outside a dialog or drawer, the close X, and the browser Back. One log line each (`T-03 s2 cancel-button`, `T-03 s2 escape`, `T-03 s2 click-outside`, `T-03 s2 close-x`, `T-03 s2 browser-back`). Is there a warning that the data will be lost, and does Keep editing really keep it?
5. **Invalid input** for this stage (a bad file from `make_fixture.py ... bad_row`, a wrong date). Does the message say what is wrong and where?
6. **Empty, long and boundary input.** Nothing chosen, an empty file, a 5,000 row file or a very long text. Does the stage advance with nothing, or fail without a message? Then each limit the field shows or implies: the minimum value, the maximum value, one step inside each and one step past each (for example 0, 1, 99, 100, 101, a date of today, yesterday and tomorrow, a text of exactly the maximum length and one more). Log the empty and long line as `empty-long`, and the limits as `boundary` (one line each). Is a value past the limit refused with a message that names the limit?
7. **Double click** the primary button. Does it send twice?
8. **Loading.** A screenshot about 300 ms after a click that sends a request.
9. **Keyboard.** Tab reaches every control and the primary button, in an order that makes sense.
10. **Result.** Is the outcome shown in words (success or error), and can the user leave?
11. **Search or filter, then Back.** On a stage with a search box or a filter: enter a query, open a result, press the browser Back. Is the query still there? Then enter odd input (letters around a phone number, spaces, a very long word). Does the match make sense?
12. **Resize.** At 375, open the menu or drawer, then widen to 1280. Does it close or lay out again? On a list, is each row still one table row for a screen reader (not one big link)?

These twelve are the minimum on every stage that has a form, a dialog, a drawer or a list. A long task that skips them finds less than a short one that runs them. The report's `Stages` line must not say that the drill was not run at every stage.
On Android the same checks map to: tap, system Back, rotate the device, kill and relaunch the app (the refresh case), then the same reads from `uiautomator`.

On the web, `scripts/drive_checks.py` runs several of these and writes their log lines itself (`capture-web.md`, step 3, item 4). Run it first; drive by hand what it did not log.

## Test data (web)
- **Through the screens only.** Never change the database directly: no inserts, no queries that change data, no backup commands. Create what a task needs by using the app, as a user would. A state the screens cannot make is `Blocked: needs data the screens cannot create (<what>)`.
- **Tagged.** Every text you type starts with the run tag `SHINGAN-TEST-<run id>` (`run.json`). When the user names a word of their own for test records, run `python3 scripts/run_state.py tag shingan-ui <word>` before the first record and use that word as the tag everywhere this file says the run tag. Generate files with `python3 scripts/make_fixture.py <kind> <variant> <out_dir> <tag>`. Kinds: `csv`, `xlsx`, `png`, `pdf`, `txt`. Variants: `valid`, `bad_row`, `empty`, `long`. Upload only a file you generated or one the user supplied.
- **Listed before and after.** Before a final button press, run `python3 scripts/ledger.py pending shingan-ui <task> s<N> "<what>" "<where it shows>" "<how to remove>"`. `<what>` must contain the run tag. After the press, look in the app: if the record exists, run `ledger.py created shingan-ui <D-id>`. If you cannot tell, leave it `pending` and never press again; the lint rejects a `pending` row on a finished run. After a crash, check the app for each `pending` row before any retry.
- **Only our own records.** Edit or delete only records the ledger lists. Pressing the app's own Delete on such a record is allowed; then run `python3 scripts/ledger.py deleted shingan-ui <D-id>`. Never touch any other record.
- **No cleanup.** Leave the test data in place. The report's "Data added" list tells the user how to remove it.

## When a final button may be pressed (web)
An answer the user did not give counts as no.
| Host | Allowed when | Otherwise |
|---|---|---|
| Local | the check-screen answer `disposable` is yes | `Stopped by rule: database not confirmed disposable` |
| Staging | `allow_records` is yes, `notify` is no and `shared` is no | if `allow_records` is not yes or `shared` is not no: `Stopped by rule: staging data not allowed`. If `notify` is not no: `Stopped by rule: would notify a real person` |
| Any | never on a record the ledger does not list | `Stopped by rule: not a record this run created` |
The reason you write must be true under the answers in `run.json`; the lint checks it.
A check that presses the final button (invalid input, empty input, double click on Save) is a final press too. Write the ledger row first, and log each such press as `HH:MM:SS T-03 s3 final -> <what you typed and pressed>`. If the app shows no record after the press (only a message such as Saved), mark the row `created` with `Where it shows` = that message, and `How to remove` = `none to remove: the app keeps no record`.
The user may still ask for `stop-before`; then every final button is `Stopped by rule: stop-before`. The lint checks every `final` line against the ledger and the answers.

## Rules for right answers (web)
During the walk-through, draft rules per task from what the screens show (labels, columns, totals, buttons, role names) and write `shingan-ui/rules.md`: `## T-03 <task name>`, then one rule per line ending `(guessed)`, for example `- Total = sum of the item amounts (guessed)`. Rules the user writes or fixes at the check screen end `(yours)`. In the drive, check every rule where it applies (`pass-workflow.md`). Keep `rules.md` for the next run.

**Rules for the whole app (web and Android).** The section `## App rules` at the top of `rules.md` holds what only the owner can know, one rule per line, each ending `(yours)`:
- a team rule: `- IT Support shows Category before Description (yours)`
- a feature the app must have, for example because the web version has it: `- A user can raise a ticket for another person (yours)`
- who may see what: `- A Team Lead cannot see other teams (yours)`

Write only rules the user gave; never draft one here. When the section is missing, ask for these rules once, in the check screen, and go on without them if there is no answer. Check every rule each run and write its result in `coverage.md`: `App rule #2: held: <evidence>`, `App rule #2: broken: <what you saw>` or `App rule #2: Not verified: <reason>`. A broken rule gets a card that ends its Found by with `rule APP #2`; it can be Confirmed when you saw it running. The lint checks all of this.

## The commit rule (Android)
- `stop-before`: drive up to the stage before the one that writes. Never press the final button (Save, Import, Confirm, Pay, Send, Delete).
- `allow-staging`: press the final button once per task, with generated data only, and only for the kinds of action the user named. List every record you created in `shingan-ui/created-records.md` (task, what, where it shows up, how to remove it). Never delete anything that was not created in this run. Never press a button whose label says delete, pay, send or charge unless the user named that kind of action.

## When something blocks you
Never stop to wait (the check screen is the only stop after intake). Mark the stage `Blocked: <what is needed>`, finish everything else, and end the chat summary with one list headed **What I need from you**: each blocker once, in plain words (a role session, a recording, a test account without two-factor sign-in). A source-only run follows the same rule and writes `leads.md` (see `report-format.md`).

## Findings from a drill
The usual card applies. Steps to verify come from the `actions.log` lines of the stage that showed the problem. A problem seen only in the source stays Suspected. A stage that was Stopped by rule or Blocked produces no finding about its outcome: say so in Status.
