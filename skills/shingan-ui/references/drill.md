# The deep drill: drive every task, stage by stage

A page check looks at one screen. A task has stages, and most stages have no address of their own: Map fields in an import only exists after a file was uploaded. This file says how to find every task in the app and drive each stage with no human in the loop. It applies to web and Android. Judging screens one by one is not enough; judge the journey.

## Settings, asked once at intake
| Setting | Values | Default |
|---|---|---|
| `commit` | `stop-before`, `allow-staging` | `stop-before` |
| `data` | `generate`, or files the user supplies | `generate` |
| sessions | one saved login per role (the user signs in; you never take a password) | the browser's current session |

`allow-staging` counts only when the user wrote it in the request and the host passed the staging check (`capture-web.md`, "Production is refused"). Without it, never press a final button.

## Task map (before capture)
From the source and the menu, list every task: a thing a user comes to do that takes more than one step, or that changes data. Write `shingan-ui/workflows.md`, one section per task:

```
## T-03 Register a patient (role: Front desk, entry: /patients/new)
| Stage | Status | Evidence | Note |
|---|---|---|---|
| 1 Fill the form | Driven | evidence/patients/actions.log | name, date of birth, phone |
| 2 Validate | Driven | evidence/patients/t03-s2-error.png | blank form shows 3 errors |
| 3 Save | Stopped by rule | none | commit=stop-before |
```
Stage status is exactly one of:
- `Driven`: you reached the stage and ran the drill set on it. Evidence names a file or the `actions.log` lines.
- `Stopped by rule`: the stage writes data (or is the final button) and `commit` is `stop-before`.
- `Blocked: <what is needed>`: you could not reach it. Say what unblocks it, for example `Blocked: needs a Super admin session` or `Blocked: needs a recording (custom drag and drop)`.
- `Not applicable`: the app has no such stage.
A task with no stages, or a stage with another status, fails the lint. With more than about 30 tasks, drive the tasks that write data first, and list the rest as `Blocked: not reached in this run` so the next run starts there.

## The drill set (run on every driven stage)
Each check writes one `actions.log` line as `HH:MM:SS T-03 s2 <check> -> <what happened>`. Every page load also gets `HH:MM:SS open <full URL> at <width>px <light|dark>`; without an `open` line the lint treats the run as source-only. Use only actions (click, type, upload, key press, navigate, resize) and reads. Never run in-page code that changes data.
1. **Measure.** The page probe at 375 and 1280 wide (labels, target sizes, headings, contrast). One proof line per width.
2. **Back and Next.** Press the app's Back, then Next. Is the data you entered kept?
3. **Refresh.** Reload at this stage. Is the work kept, or are you sent to the start with no message?
4. **Cancel or close.** With data entered, is there a warning that it will be lost?
5. **Invalid input** for this stage (a bad file from `make_fixture.py ... bad_row`, a wrong date). Does the message say what is wrong and where?
6. **Empty and long input.** Nothing chosen, an empty file, a 5,000 row file or a very long text. Does the stage advance with nothing, or fail without a message?
7. **Double click** the primary button. Does it send twice?
8. **Loading.** A screenshot about 300 ms after a click that sends a request.
9. **Keyboard.** Tab reaches every control and the primary button, in an order that makes sense.
10. **Result.** Is the outcome shown in words (success or error), and can the user leave?
On Android the same checks map to: tap, system Back, rotate the device, kill and relaunch the app (the refresh case), then the same reads from `uiautomator`.

## Test data
Generate files with `python3 scripts/make_fixture.py <kind> <variant> <out_dir>`. Kinds: `csv`, `xlsx`, `png`, `pdf`, `txt`. Variants: `valid`, `bad_row`, `empty`, `long`. Every text value starts with `shingan-test`, so staging records are easy to find. Upload only a file you generated or one the user supplied.

## The commit rule
- `stop-before`: drive up to the stage before the one that writes. Never press the final button (Save, Import, Confirm, Pay, Send, Delete).
- `allow-staging`: press the final button once per task, with generated data only, and only for the kinds of action the user named. List every record you created in `shingan-ui/created-records.md` (task, what, where it shows up, how to remove it). Never delete anything that was not created in this run. Never press a button whose label says delete, pay, send or charge unless the user named that kind of action.

## When something blocks you
Never stop to wait. Mark the stage `Blocked: <what is needed>`, finish everything else, and end the chat summary with one list headed **What I need from you**: each blocker once, in plain words (a role session, a recording, a test account without two-factor sign-in). A source-only run follows the same rule and writes `leads.md` (see `report-format.md`).

## Findings from a drill
The usual card applies. Steps to verify come from the `actions.log` lines of the stage that showed the problem. A problem seen only in the source stays Suspected. A stage that was Stopped by rule or Blocked produces no finding about its outcome: say so in Status.
