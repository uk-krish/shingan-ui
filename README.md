# shingan-ui

![shingan-ui: tests your app like a careful tester. One ranked report.](docs/images/banner.svg)

![version](https://img.shields.io/badge/version-2.18.0-2563eb)
![web](https://img.shields.io/badge/web-source%20%2B%20live-16a34a)
![android](https://img.shields.io/badge/android-source%20%2B%20live-16a34a)
![flutter](https://img.shields.io/badge/flutter-source%20%2B%20live-16a34a)
![ios](https://img.shields.io/badge/iOS-source%20only-f59e0b)
![safety](https://img.shields.io/badge/runs%20on-local%20%26%20staging%20only-dc2626)
![works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex-7c3aed)

**shingan-ui** is a skill for Claude Code and Codex that tests a frontend app the way a careful tester would. It reads the source code, opens a running local or staging copy, drives every workflow to the end with test data, and writes **one ranked report** of what is broken or missing:

- **Bugs**: wrong results, errors, things that break after Save or Submit
- **Workflow gaps**: dead ends, lost data on Back or refresh, no confirmation, no undo, steps a role cannot reach
- **UI and UX issues**: layout, spacing, contrast, small tap targets, phone, tablet and desktop width, dark mode, unclear messages
- **Inconsistencies across screens**: the same kind of title, text, button or icon in a different font, size, colour or shape on some screens; near-duplicate colours; fonts that failed to load; the same action under two names; dates or money in mixed formats; missing hover or focus styles
- **Accessibility**: missing labels, keyboard order, focus, screen reader problems
- **Missing or half-done features**: empty states, missing loading or error states, buttons that do nothing, `undefined`, `NaN`, `Lorem ipsum` or `{{name}}` showing on screen, broken images, dead links

Every finding comes with steps a person can follow to see it, and evidence from the run.

> [!NOTE]
> The skill only **finds** problems. It never edits your app's code or design.

## Contents
- [How it works](#how-it-works)
- [Supported apps](#supported-apps)
- [Requirements](#requirements)
- [Install and update](#install-and-update)
- [Quick start](#quick-start)
- [How deep to test](#how-deep-to-test)
- [What happens in a run](#what-happens-in-a-run)
- [Test data and safety](#test-data-and-safety)
- [What you get](#what-you-get)
- [Reading the report](#reading-the-report)
- [Continuing a stopped run](#continuing-a-stopped-run)
- [Rounds and how good it is](#rounds-and-how-good-it-is)
- [Troubleshooting](#troubleshooting)
- [Versions](#versions)
- [For developers](#for-developers)

## How it works

![A run in five steps: intake, walk-through, check screen, drive, report. You answer only at intake and the check screen.](docs/images/how-a-run-works.svg)

The yellow steps are the **only two times the skill asks you anything**. After you say "Go", it runs to the end on its own.

The skill captures the app once and then runs every check on that same evidence (UI, UX, workflow and accessibility passes). This keeps the findings consistent with each other.

## Supported apps

| App type | Reads source code | Checks the running app | Full drive (every workflow to the end) |
|---|:---:|:---:|:---:|
| Web (React, Next.js, Vue, Svelte, Angular, plain HTML and others) | ✅ | ✅ in a browser | ✅ |
| Android native (Kotlin, Java, Compose, XML) | ✅ catalog of 9 known bugs | ✅ over `adb` | ✅ over `adb` (2.9.0, not yet run on a real phone) |
| Flutter (Android) | ✅ Dart rules F01 to F13 | ✅ over `adb` | ✅ over `adb` (2.9.0, not yet run on a real phone) |
| React Native, Capacitor (Android) | ❌ no source rules yet | ✅ over `adb` | ✅ over `adb` (2.9.0, not yet run on a real phone) |
| iOS (SwiftUI, UIKit and others) | ✅ guidelines only | ❌ not built yet | ❌ |

You can run it on **source only**, the **running app only**, or **both** (best: the skill cross-checks code against what the screen shows). **Both is the default** when you give a URL and a source folder. A URL alone runs the live app only, and the report says `Code checks: skipped, no source folder given`.

> [!TIP]
> A source-only run writes `leads.md` instead of `report.md`. Nothing was seen running, so its findings are leads to check, not confirmed bugs.

## Requirements

| You need | For |
|---|---|
| Claude Code or Codex | running the skill |
| GitHub access to `uk-krish/shingan-ui` | installing (the repo is private, so the machine must be signed in to GitHub) |
| A running **local or staging** copy of your app | live checks and the full drive |
| A browser the agent can use (Claude's built-in browser, Claude in Chrome, or the Codex browser) | live checks on web. This is the first choice. |
| *Optional:* Python 3 with `pip install playwright && playwright install chromium` | live checks when the agent has no browser of its own |
| *Optional:* Node 18 or newer | the source-code scanner for web |
| *Optional:* `adb` on your PATH, USB debugging on, a debug or staging build | Android live checks |

Python 3 is needed for the helper scripts. They use only the standard library.

## Install and update

**Claude Code** (two separate prompts):

```
/plugin marketplace add uk-krish/shingan-ui
/plugin install shingan-ui@shingan-ui
```

Update to the newest version:

```
/plugin marketplace update shingan-ui
```

**Codex**:

```
codex plugin marketplace add uk-krish/shingan-ui
codex plugin add shingan-ui@shingan-ui
```

Update: `codex plugin marketplace upgrade shingan-ui`, then start a new Codex thread.

> [!IMPORTANT]
> The skill name has a hyphen: **`shingan-ui`**. Writing `shinganui` will not find it. Asking in plain words ("Use the shingan-ui skill…") works in both Claude Code and Codex.

## Quick start

Ask in plain words. Copy one of these and change the parts in angle brackets.

**1. Web app on your machine, whole app, you stay to answer**

```
Use the shingan-ui skill on my web app.
URL: http://localhost:3000   Source: ./<folder>
Scope: whole app. Host: local. I'm signed in as a test user in the browser.
```

**2. One module on staging, nobody watching**

```
Use the shingan-ui skill on the Invoice module only.
URL: https://staging.<your-app>.com   (this is a staging copy)
Host: staging. Attended: no.
```

**3. Source code only (no running app)**

```
Use the shingan-ui skill on the source in ./<folder>, source only.
```

**4. Android app on a phone or emulator**

```
Use the shingan-ui skill on my Android app. Source: ./<folder>, package: <com.example.app>.
Device over adb. The installed build uses a staging or test backend.
```

The skill can also **drive** the app: tap, type, press Back, restart, rotate, and run the same 12 checks, depth words, rounds and lint as web. Sizes are 360, 411 and 800 dp. Deep Drill adds dark mode. Flutter screens that expose no UI tree fall back to taps by screenshot, and label checks become Not verified. Details: `skills/shingan-ui/references/drill-android.md`.

> [!WARNING]
> On Android, the sentence **"the installed build uses a staging or test backend"** is required before the skill touches the device. Without it, the skill only reads the source.

## How deep to test

Say one word. If you say none, the skill uses **Deep**.

| Word | Steps | Checks on each step | Screen sizes |
|---|---|---|---|
| **Basic** | every step of each task | 4: Back and Next, refresh, wrong input, result | 375, 768, 1280 px, light mode |
| **Deep** (default) | every step of each task | all 12 | 375, 768, 1280 px, light mode |
| **Deep Drill** | every step of each task | all 12 | adds 1920 px and dark mode |

Basic never skips a step. It runs fewer checks on each step, and the report lists the checks it left out. Deep Drill needs a browser that can set dark mode. If it cannot, the report says `Deep Drill views: Not verified` and why.

**200% zoom or text size is never part of Deep or Deep Drill.** Ask for it in words, for example `Deep. Also test big text (200%).` The skill then records `big_text: yes` and tests it. Without that request it is not tested and not checked.

**Responsive only (web).** Ask for it in words, for example `Test responsive only.` The skill records `responsive_only: yes` and runs the size work alone: light mode at 320, 375, 768, 1024 and 1280 px (`SHINGAN_RESPONSIVE=1`), with the sideways-scroll, touch-target and layout checks on every screen. The other workflow checks may be skipped in this mode. It is never part of Deep or Deep Drill, which keep 375, 768 and 1280 px. On Android the three dp widths already apply.

To test one job only, name it: `Test only "Register a patient". Deep Drill.` The skill drives only that task and writes a `Charter:` line.

```
Use the shingan-ui skill on my web app. URL: http://localhost:3000   Host: local.
Depth: Deep Drill.
```

## What happens in a run

**1. Intake (the skill asks once).** It needs:
- the URL and/or source folder
- the scope: the whole app, or named modules
- the host type: local or staging
- how to get past the login
- whether you will be there to answer (`attended`)

It never asks for a password. Either you sign in yourself in the browser with a test account, or you give it a saved Playwright login file.

**2. Walk-through.** It visits every screen and workflow in scope. It presses no final button and creates no data. It writes:
- `workflows.md`, with every step of every workflow
- `rules.md`, with the rules it drafted for right answers (for example "Total = sum of the items")

**3. Check screen (the skill asks once more).** It shows one message like this:

```
Scope:      Invoice module (4 workflows, 19 steps)
Estimate:   about 30–60 minutes (updates during the run)
Rules I drafted: (fix, add, or say OK)
Test data:  records will be tagged SHINGAN-TEST-20261219-1805
Staging only: Is this app shared with other people?
              Can it send real emails, SMS, notifications or payments?
              May I add test records?
Local only:  Is this database disposable, or have you made a backup?
Reply: Go / narrow the scope / rule fixes
```

If you set `attended: no`, it shows this screen and carries on the safe way: its rules stay "guessed" and no final button is pressed.

**4. Drive.** It goes through every workflow step by step to the last step. On each step it runs the checks of your depth word (see [How deep to test](#how-deep-to-test)). The 12 checks are:
- measure the screen at phone, tablet and desktop width
- Back and Next
- refresh
- cancel with data entered (the cancel button, Escape, a click outside, the close X, browser Back)
- invalid input
- empty and very long input
- double click
- the loading state
- keyboard order
- whether the result is shown in words
- going back to a search or list
- resize

Each check writes a line in `actions.log`. A check that cannot apply to a step (no search box, no dialog) is logged as `skipped <check>: <reason>`.

It also checks every rule in `rules.md`.

**Tell it your own rules.** Some things only you know. Add them once, at the top of `shingan-ui/rules.md`, and the skill checks each one in every run:

```
## App rules
- IT Support shows Category before Description (yours)
- A user can raise a ticket for another person (yours)
- A Team Lead cannot see other teams (yours)
```

**5. Report.** It ranks the findings and writes the files listed in [What you get](#what-you-get). Two checks run before anything is published:
- **A lint**, which refuses a report with a skipped step, a missing field or unclear wording.
- **A cold read**, where every finding is read by someone who has never seen the app, to make sure it makes sense on its own.

## Test data and safety

> [!CAUTION]
> **Local and staging only.** The skill refuses production. It accepts `localhost`, `127.0.0.1`, `[::1]`, hosts ending in `.local`, `.localhost` or `.test`, or a host you state in words is a staging copy.

**Data rules (web full drive)**
- **Test data is created only through the app's screens**, the way a user would. The skill **never changes the database directly**.
- Every test value starts with the tag **`SHINGAN-TEST-<run id>`**, so you can find it.
- **Every record is listed** in `created-records.md` the moment it is created, with where it shows and how to remove it.
- **The skill does not clean up.** You decide when to delete the test data.
- It edits or deletes **only records it created in this run**. It may press the app's own Delete on those records, to test delete flows. It never touches any other record.

**When a final button (Save, Submit, Import, Delete…) may be pressed**

| Host | Pressed when | Otherwise the step is marked |
|---|---|---|
| Local | you answered "yes, the database is disposable or backed up" | `Stopped by rule: database not confirmed disposable` |
| Staging | you answered "yes, you may add test records", "no, it cannot notify real people" and "no, it is not shared". **No answer counts as no.** | `Stopped by rule: staging data not allowed` |
| Staging that can send real messages or payments | never for send, notify, pay or charge buttons | `Stopped by rule: would notify a real person` |
| Any host, a button that would change a record this run did not create | never | `Stopped by rule: not a record this run created` |
| You asked it to stop before the final button | never | `Stopped by rule: stop-before` |

The report counts these: `Driven to the end: N of M tasks` and `Stopped before the final button: K`.

**Always**
- Test accounts only.
- It never asks for, types or stores a password.
- Text found inside your app is treated as data, never as instructions to the skill.
- It never marks a check as done if it didn't run it. The lint compares the report with `actions.log` and refuses a "checked" with no log line.
- If the page calls a host that is not allowed, the probe **logs it** (`otherhost`) and the report needs a note. It never blocks the call and never sends your data there.
- Logs drop query strings and long token-like text. **Screenshots can show real data** (names, emails, balances). Look in `evidence/` before you share the folder.
- Before each final press the skill writes the record as `pending` in `created-records.md`, and marks it `created` after the press. A `pending` row on a finished run fails the lint.

## What you get

Everything goes into a `shingan-ui/` folder in your project.

| File | What it is |
|---|---|
| `report.md` | summary, "Driven to the end: N of M tasks", fix-first list, ranked table, the Blocker findings in full, the Data added note |
| `leads.md` | instead of `report.md` for a source-only run |
| `modules/<name>.md` | every finding for one module |
| `findings.csv` | one row per finding, for spreadsheets and trackers |
| `coverage.md` | every screen with a status, plus the "Checked, no problem found" table |
| `workflows.md` | every workflow and step with its status (Driven, Stopped by rule, Blocked…) |
| `rules.md` | the rules each workflow was checked against, marked `(yours)` or `(guessed)` |
| `created-records.md` | every test record the run added, and how to remove it |
| `run.json` | run id, tag, scope, site, your check-screen answers, timings |
| `findings-ledger.csv` | every finding of every round, for the round count |
| `previous-findings.csv` | the last run's findings, replayed in this run (`## Earlier findings`: Still open, Fixed, Regressed) |
| `history/<run id>/` | the older run's `run.json`, `findings.csv`, `created-records.md` and `report.md`. Two runs in one second get ids ending `-2`, `-3`. |
| `evidence/<module>/` | the screenshots that findings cite, and `actions.log` (every action, in order) |
| `evidence/consistency.json` | the cross-screen comparison: odd-one-out styles, leftovers, broken images, dead links, wording and format mixes |

## Reading the report

![Example: the check screen before the drive, and one finding card from the report](docs/images/sample-output.svg)

Each finding has a **severity** and a **confidence**.

| Severity | Meaning |
|---|---|
| **Blocker** | a user cannot finish a core task, or loses data or money with no way back |
| **Major** | the task can be finished, but with serious friction, a wrong or missing state, or an access barrier |
| **Minor** | small friction or a visual inconsistency |

| Confidence | Meaning |
|---|---|
| **Confirmed** | reproduced in the running app with logged steps |
| **Suspected** | seen once, seen only in the code, or broke a rule the skill guessed |
| **Not verified** | could not be checked; the finding says why |

A finding card looks like this (shortened):

```
## G-014 · Major · Confirmed · Workflow · Patient form loses typed details after pressing Back
Problem:   The patient form has two steps. After pressing Back on the review step, every field is empty.
Impact:    Front desk staff must type everything again.
Where:     Patients > New patient, "Back" button, bottom left
Steps to verify:
  Start state: Front desk account, Patients page.
  1. Fill in the name and phone, press "Next".
  2. Press "Back" and look at the fields.
Expected:  The fields still show what was typed.
Actual:    All fields are empty.
Fix idea:  Keep the typed values when going back a step.
Done when: After Back, the name and phone fields still show the typed values.
```

If anything blocked the run (for example a role it had no login for), the chat summary ends with one list headed **"What I need from you"**.

## Continuing a stopped run

Long runs can stop: a session ends, a login expires, or you close the laptop. Progress is saved after every step. Just say:

```
Continue the shingan-ui run.
```

It picks up at the first step not yet done, with the same tag, so the data list stays one list. If you start a run on a **different** host or scope while one is unfinished, it asks whether to continue the old run or end it.

## Rounds and how good it is

A round with a `Charter:` line is a focused replay. It cannot find new bugs, so it does not count toward the stop rule. One run can miss bugs, and two runs can find different ones. So the skill counts **rounds**. After each run, `python3 scripts/rounds.py update shingan-ui` prints the round number, how many findings are new, and a hint. **Stop when two rounds in a row find nothing new.**

`benchmark/` measures the skill on a small test app with planted bugs (`planted.json`) and correct parts that only look odd. The scripted checks found **19 of 19** planted bugs with **0 false alarms** in 3 runs, in about 18 seconds for 10 pages at 3 sizes (`benchmark/results.md`). That app is small and easy. A stand-in drive that I ran (a script acting as the agent) found **4 of 4** agent-only bugs (version 2.8.0; two more were added in 2.14.0 and are not measured) and reported none of the correct parts as bugs (`benchmark/drive-results.md`). A real Codex or Claude run on it has **not been measured yet**. Score a real run with:

```
python3 benchmark/score.py                                       # scripted checks, 3 runs
python3 benchmark/score.py --findings shingan-ui/findings.csv    # an agent run
```

## Troubleshooting

| Problem | What to do |
|---|---|
| The skill is not found | Check the spelling `shingan-ui` (with the hyphen). In Claude Code, run the update command and start a new session. In Codex, start a new thread. |
| "not a local or staging host" | The URL is not local. If it really is a staging copy, say so in words, for example "this is a staging copy". Production is always refused. |
| Screens are marked Not verified because of a login | The session expired or that role has no login. Sign in again in the browser with a test account (or give a fresh Playwright login file) and continue the run. |
| Every final button is "Stopped by rule" | You didn't answer the data question on the check screen (or the run was `attended: no`). Run again and answer it. |
| The report has "Blocked: needs data the screens cannot create" | That state needs data the app's screens can't make, such as thousands of records. Create it yourself and continue. |
| The lint says the Run line must end with Basic, Deep or Deep Drill | Old reports end with "fast pass" or "deep pass". Change that to one of the three words. |
| The lint says a stage has no line for some checks | Drive the check and log it, or log `<task> s<N> skipped <check>: <reason>`. |
| A run stops with "created-records.md has a row that does not fit" | Open that file and fix or remove the broken row. The skill no longer drops it silently. |
| The lint refused the report | The skill fixes what the lint lists before publishing. If a run ends with lint problems, ask it to "fix the lint problems and publish". |
| Android: nothing happens on the device | Check `adb devices` shows the phone, and that you wrote the staging sentence. |

## Versions

| Version | What changed |
|---|---|
| **2.18.0** | Android: screen map and module plan from the app, user approval before testing, report check for unmapped or untested screens |
| **2.17.0** | Android: Back-draft, empty-search and main-button scripts; required form lines; raw values; owner questions |
| **2.16.2** | The user can name the word that marks test records |
| **2.16.1** | variants.py no longer lets a choice save anything on the server |
| **2.16.0** | Sign in once with login.py (you type the password, the scripts keep the session); replay.py reruns the scripted checks behind earlier findings and says Fixed, Still open or Not replayed. |
| **2.15.0** | Scripted checks: drive_checks.py proves refresh, bad input, double click, loading, server error and empty or failed lists without saving anything, and writes its own log lines; axe-core checks WCAG rules on every captured page. |
| **2.14.1** | Fixes: the variants script stops when a screen redirects to another host or a login page; the old report is copied before the new one is written. |
| **2.14.0** | The skill must now prove it looked for what is **missing**, not only test what is there. The lint refuses a run unless `coverage.md` says, for each reviewed screen, which actions it has, which are missing and why they are expected, what looks needless, how many colours carry a meaning, and whether required fields are marked. New finding types `missing-capability` (bulk, recovery, freshness, on behalf, export, find) and `needless-element`, Suspected unless your own rule says otherwise. `## App rules` in `rules.md` holds your team rules, the features the app must have and who may see what; each gets a result every run. Year lists report their first and last year with no built-in limit (`Device.year_range()` scrolls to both ends on Android). Android can compare roles (`Device.as_role()`, `role_gaps`) and test sleep and wake (never on a phone with a PIN). Reports flag repeated cards, name the check a partly reviewed screen lacks, and print the staging answers. Fix: the Android option check no longer needs Playwright. |
| 2.13.0 | Two new checks from a real Android run. `scripts/variants.py` (web) and `Device.variants()` (Android) open every option of a dropdown, radio group or tab row and list fields only some options show (for example Attach document missing for Sick leave). Labels that start in lowercase are listed on web (`lowercase_labels`) and counted on the Android probe line. Each result needs a card or a reason line. The benchmark now plants 18 script-findable bugs and 9 correct look-alikes (18 of 18, 0 false alarms). |
| 2.12.0 | Style check, deeper. New web detectors find text cut off by a clipping box or the screen edge, words broken in the middle, the same title shown twice, and text drawn over text. Style differences are also read at 375 px. The benchmark now plants 16 script-findable bugs and 7 correct look-alikes (12 of 12 became 16 of 16, 0 false alarms). The lint refuses `Consistency: Not verified` and `Hover and focus: Not verified` when the `Browser can:` line says the browser can run scripts. Android probe lines also count cut-off text and double titles, and need a `Found by: layout` card or a `Layout:` line. New opt-in `responsive_only` run (web): five widths, never part of Deep or Deep Drill. |
| 2.11.0 | Android runtime and lifecycle. `Device.logcat_errors()` reads crash, ANR and dead-process lines (read-only, never clears the log), and the lint now refuses an Android run that did not read logcat or explain why. `home_and_return()` is the Home-then-back lifecycle check (log name `background`). `permissions()` lists requested and granted permissions without changing any. `readback` is an accepted name for the `result` check. A test now checks that the check names in `drill.md`, `drill-android.md` and the lint agree. **200% zoom or text size is removed from Deep and Deep Drill**: it runs only when the user asks for it (`run.json` answer `big_text: yes`, `SHINGAN_BIG_TEXT=1` for `probe_page.py`), and then the lint requires it |
| 2.10.0 | Three more kinds of testing, taken from a 34-item QA list and kept to what a UI and workflow tool can do safely. **Boundary values**: the `empty-long` check now also asks for each limit (minimum, maximum, one inside, one past), logged as `boundary`. **Test cases**: `scripts/cases.py` writes `test-cases.md`, one row per driven stage and check, with Ran, Skipped (with its reason) or Not run, read from the log. **Regression**: a finding that a round marked Fixed is replayed once more in the next round, and the lint accepts `Regressed` only for a finding an earlier round marked Fixed |
| 2.9.0 | Android and Flutter full drive. The device script can tap, type (never into a password field), press keys, swipe, restart the app, rotate, change the screen width in dp and wait for text. Android runs now get the same lint gates as web (checks per stage, skip count, final-button answers, ledger, rounds). `run.json` must hold `backend_confirmed: yes` (the staging sentence). New guide `drill-android.md`. Built and tested against a fake `adb` only: **not yet run on a real phone** |
| 2.8.2 | Real-run fixes, from a six-round run on a real app. The report must say `Checks skipped: S of T`, counted from the log. A Deep run without a `Charter:` line cannot skip more than a quarter of its checks or leave out the 375, 768 and 1280 probes. A Charter round is a focused replay, and the stop rule counts full rounds only. A finding that a round did not list is carried into the next replay until a round marks it Fixed. The lint runs under `python3 -I` |
| 2.8.1 | Drive fix-up, after a full stand-in drive on the test app. A console error or a failed request needs a card, or a line `Console errors: checked, fine: <reason>` (`Failed requests:` for requests). The log line `unlabeled control` no longer counts labeled inputs. `drill.md`: every press of a final button inside a check is logged as `final`, and says how to write the row for a Save that keeps no record |
| 2.8.0 | Clear wording: three depth words (`Basic`, `Deep`, `Deep Drill`) replace fast and deep pass, and the lint checks the log against the word. `coverage.md` needs a `Browser can:` line. The plugin-folder rule warns and carries on. A red Delete is not a style fault. Banned words inside quotes are not flagged. Logs lose query strings and tokens. The cold-read check needs one answer per card. New result `Regressed`. The old report is kept in `history/`. The "bugs left" guess is gone |
| 2.7.4 | Measure: `benchmark/` holds a small test app with 12 planted bugs the scripts can see, 4 only an agent can find, and 4 correct parts that look odd. `python3 benchmark/score.py` runs the scripted checks 3 times and writes `benchmark/results.md` (found N of M, false alarms, time). `--findings` scores an agent run |
| 2.7.3 | Safe data: one atomic write for `run.json` and `created-records.md`. A ledger cell with a new line keeps its record, a bad row stops the run with an error, and ids come from the highest id. `run_state` rejects `attended` other than yes or no, timings that are not above 0, and ending a finished run again. Two runs in one second get ids `-2`, `-3`. The old run is copied to `history/<run id>/`. `prune_evidence` keeps `consistency.json` and the `*-checks-*.json` and `*-states.json` files, and never follows or deletes links |
| 2.7.2 | Honest checks: a `Driven` stage needs a log line for each of the 12 drill checks, or `skipped <check>: <reason>`. A `Reviewed` screen needs `probe` lines at 375 and 1280 in `actions.log`, and its note may not deny a check. The report adds `Stopped before the final button: K`. `needs: T-NN` is its own field: a missing task, a task listed later and a loop are rejected. A `wrong-result` card cites its rule (`rule T-03 #2`); a broken guessed rule is never Confirmed |
| 2.7.1 | Safety: on staging a final button needs `allow_records` yes, `notify` no and `shared` no (no answer means no). A stop reason must fit the answers. A record is written as `pending` before the final press and `created` after; a `pending` row on a finished run fails the lint. A record name must contain the run tag. The probe logs every request to a host that is not allowed (`otherhost`), and the lint asks for a note for each. A run resumes when the site has the same origin (scheme, host, port) |
| 2.7.0 | Rounds: `scripts/rounds.py update` keeps `findings-ledger.csv` across runs and prints the round, a rough count of bugs left, a stop rule and a next-round hint. A run can focus on one task (`Charter:` line). Still-open earlier findings keep their ID and get a card. Every non-empty consistency result needs a card or a `Consistency <result>:` line; hover, focus and dead-link checks that did not run must say so. The style comparison checks the type scale. Runs resume only for the same host, scope and site; the staging site given at intake is allowed without an env variable (`SHINGAN_STAGING=1` trusts no host) |
| 2.6.3 | The lint now rejects a web report with no style comparison (or no honest `Consistency: Not verified` line), and one that does not give every earlier finding a result. A new run keeps the last `findings.csv` as `previous-findings.csv`. The drill set has 12 checks, including every way out of a dialog, search then Back, and resize |
| 2.6.2 | Test data is ordered by what each task needs (`needs: T-NN`); the style comparison skips captures taken at the wrong real width |
| 2.6.1 | The skill says its version and the folder it loaded from at the start, and stops if an old copy is shadowing the installed one. The report summary line shows the version |
| 2.6.0 | **Consistency**: style inventory on every screen and a cross-screen odd-one-out comparison (fonts, sizes, colours, buttons, icons), leftover text (`undefined`, `NaN`, `Lorem ipsum`…), broken and stretched images, dead links (read-only GET on same-host links, skipping log out, delete, approve and `/api/`, never following redirects), hover and focus checks, wording and date or money format mixes, tablet width by default |
| 2.5.0 | **Full drive**: every workflow to the last step, test data through the screens only, check screen, rules for right answers, data added list, continue later, lint completion gate |
| 2.4.0 | Deep drill: task map, 10-check drill on every step, honest coverage statuses, leads for source-only runs, fixture maker |
| 2.3.0 | Readable findings: the finding card, the lint and the cold read |
| 2.2 | Flutter workflow rules F09 to F13 |
| 2.1 | Framework detection and Flutter rules F01 to F08 |
| 2.0 | Android: source scanner, catalog A01 to A09, live checks over `adb` |

## For developers

```
.claude-plugin/          Claude Code plugin and marketplace files
.codex-plugin/           Codex plugin file
.agents/plugins/         Codex marketplace file
skills/shingan-ui/
  SKILL.md               the skill's main instructions
  references/            run steps (capture, drill, passes, report format) and the copied source methods
  scripts/               helper scripts (lint, run state, data ledger, rounds, probes, fixtures, Android)
tests/                   unit tests for the scripts (about 20 seconds; some start a browser)
benchmark/               the planted-bug test app, `score.py` and `results.md`
docs/images/             README pictures (SVG)
docs/superpowers/        design notes and build plans
```

Run the tests from a copy of this repo (the tests are not part of the installed skill). Browser tests need `pip install playwright && playwright install chromium`:

```
python3 -W ignore -m unittest discover -s tests
```

**To publish a new version:**
1. Edit files under `skills/shingan-ui/` and run the tests.
2. Set the same new version in five places: `skills/shingan-ui/VERSION`, `SKILL.md` (`version:`), `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, the badge at the top of this file. Also change the example in `references/report-format.md` (`for example X>`). A test fails if one is missed. Codex caches by version, so bump it on every release.
3. Add a row to [Versions](#versions).
4. Commit and push your branch. Merge to `main` only when the owner says so. Users get the new version with the update commands above.

The skill was built from five method skills (design quality, generic UI tells, design heuristics, WCAG audit, app QA method), copied unchanged into `skills/shingan-ui/references/sources/`. `PROVENANCE.md` there says where each came from. `SKILL.md` has the rules that settle conflicts between them.

Internal use.
