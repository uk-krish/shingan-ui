# The deep drill on Android

Read `drill.md` first. Everything there holds on Android too: tasks, stages, `workflows.md`, the 12 checks per stage, the log line `HH:MM:SS T-03 s2 <check> -> <what happened>`, `T-03 s2 skipped <check>: <reason>`, `final` and `delete` lines, `created-records.md`, rounds, and the lint. This file says only what differs.

## Start of a run
1. Intake from `capture-android.md`. The user must say, in words, that the installed build uses a staging or test backend. Without it, read the source only and touch no device.
2. `run_state.py init shingan-ui <local|staging> "<scope>" <yes|no> android:<package id>`. Then record the sentence: `run_state.py answer shingan-ui backend_confirmed yes`.
3. `d = Device.for_run("shingan-ui")` (script `scripts/android_device.py`). The device takes the staging permission from `run.json`, not from you. `d.connect()` first.
4. Never type into a password field. `type_text(text, dump_path)` refuses it. If a task needs a login the build does not already hold, mark the stage `Blocked: needs a signed-in session`.

## Screen map and module plan (2.18.0)
Nothing is tested before the user approves the modules. The plan comes from the app itself; source code is not needed.

1. **Tour.** For each role, ask the user to sign in, then visit every screen: tabs, menus, then each control. On each screen run `python3 scripts/screen_map.py see shingan-ui "<screen>" [--role <name>]`. It saves the screenshot and UI tree, lists the controls and never taps. You tap (`d.tap_label`), then say what happened: `screen_map.py link shingan-ui "<screen>" "<control>" --to "<screen>"`, or `--skip "<reason>"` (needs data, cannot be opened, a Flutter region with no tree). Add `--everywhere` for bottom tabs and menus. Never press a final button on the tour. A screen that scrolls: scroll to the end, running `see` again with the same name after each swipe, so controls below the fold are listed. A repeated name is listed as `Edit (2)`; open it or skip it as `same as Edit`.
2. **Modules.** Give each screen one with `screen_map.py module shingan-ui "<screen>" "<module>"`, from the tab or menu name, the place it is reached from and the thing it works on. Unsure: `Other`.
3. **Risk.** `screen_map.py risk shingan-ui "<module>" high|medium|low yes|no`. High: money, leave, approval, delete, personal data. Medium: other changes. Low: view only. `yes` means testing it creates records.
4. **The user's list, if any.** Save it as `shingan-ui/modules.txt`, one `Name - what it does` per line. It only checks the map; it never adds a screen.
5. **Check screen.** `screen_map.py plan shingan-ui` writes `modules-plan.md`. Show it in the check screen (`capture-web.md`, "Check screen"): the user approves, renames, merges, splits, reorders or skips. Apply changes with `module`, then record the yes with `screen_map.py approve shingan-ui "<module>" ...` in test order. With `attended: no` and no saved approval, or with no answer, stop after the plan: no testing and no report.
6. **Test** the approved modules in that order, with a short summary after each. A run of one module has `Charter: <module name>` in `report.md`; any other Charter needs a coverage row for every approved screen.

On a later run, record the screens again and run `plan`; it lists what changed. A new module, a new screen or a moved screen needs a new approval.

`coverage.md` needs a row for each screen of the tested modules, using the same screen name. The lint refuses an Android report with no map, no approval, a control with no result, or a screen with no row. A replay run is exempt.

## The 12 checks on a phone
| Check | What to do on Android | Log name |
|---|---|---|
| measure | `ui_dump` and `screenshot`, then `touch_target` and `no_label` from `android_checks.py` | `measure` |
| back-next | `back()`, look at the screen, then reach the stage again. Does the form keep its text? | `back-next` |
| refresh | `restart(package, target)`: force-stop and open again. It never clears data. Is the draft kept or lost? Also `home_and_return(package)`: Home, wait, bring the app back. Is the screen and the typed text still there? Once per task, on a form with typed text, also `sleep_and_wake()`: the same question after the screen was off. A phone with a PIN gives `NotVerified`; write the reason and go on. | `refresh`, `restart` or `background` |
| cancel | The Cancel button, system Back (`back()`), a tap outside a dialog, the close X | `cancel-button`, `system-back`, `click-outside`, `close-x` |
| invalid | `type_text` with a bad value, then submit. Is the error shown and clear? | `invalid` |
| empty-long | Submit empty. Type 300 characters. Does the text fit and wrap? Then the limits: the minimum and maximum value or length, one step inside each and one past each. Is a value past the limit refused with a message that names it? | `empty-long`, `boundary` |
| double-click | `double_tap` on the action. Only on a non-final button. | `double-click` or `double-tap` |
| loading | `screenshot` at once after the action, then `wait_for`. Is there a loading sign and no dead screen? | `loading` |
| keyboard | `key("TAB")` through the fields. `keyboard_shown()` after a tap in a field: does the keyboard cover the field or the Save button? | `keyboard` |
| result | After the action, did the right thing change? Compare with the rule in `rules.md`. After a Save, open the record again and compare every field you entered (read it back). | `result` or `readback` |
| search-back | Type in a search field, open a result, `back()`. Is the search kept? | `search-back` |
| resize | `with_rotation(fn)`: landscape for one screenshot. Phone and tablet sizes are in A4. | `resize` or `rotate` |

## Scripted checks and required form lines (2.17.0)
Run these from the screen itself. Each writes its own log line; a line ending `[problem]` needs a card (`Found by: drive <check> T-NN sN`) or `Drive <check>: ignored|checked, fine: <reason>` in `coverage.md`.

| When | Command |
|---|---|
| Every form with a text field | `python3 scripts/android_drive.py back-draft shingan-ui <task> <stage> --field "<label>" --open "<tap that reopens>"` |
| Every search box | `python3 scripts/android_drive.py search-empty shingan-ui <task> <stage> --field "<label>"` |
| After a list expands or an error appears | `python3 scripts/android_drive.py main-button shingan-ui <task> <stage> --field "<button text>"` |

Cards name the check as logged: `drive browser-back` (from `back-draft`), `drive search-empty`, `drive main-button`. `replay.py` does not replay these three; run the command again by hand.

They need `run_state.py answer shingan-ui backend_confirmed yes`. None of them taps a final button.

For every Reviewed or Partly reviewed screen write one line in `coverage.md`, also on a Charter run (as are the `Actions` and `Look` lines, `pass-workflow.md` Steps 2b and 2c):
`Form <screen>: date order <v>; after expand <v>; heading <v>` where `<v>` is `ok`, `none` (nothing of that kind), `problem G-NNN` or `Not verified: <reason>`.
- **date order:** pick an end date before the start date. Does the message say what is wrong and what is allowed?
- **after expand:** open every expandable part and cause one error. Are the main button and the message still on the screen?
- **heading:** switch every tab or view. Does the heading still name what is shown?

A `probe` line that counts raw values (timestamps with `T` and `Z`, `CODE_NAMES`, ALL-CAPS states) needs a card (`Found by: raw-values`) or `Raw values: ignored|checked, fine: <reason>`.
Put doubts only the owner can settle (a business rule, an intended default) under `## Questions for the owner` in `report.md`; write `None` when there are none. They are not findings.

## Runtime errors and permissions (read-only)
- At the end of each task and at the end of the run, call `d.logcat_errors("<package>")`. It reads the error lines since `connect()` that show a crash, an ANR or a dead process, and logs `logcat N error lines`. It never clears the log. If it shows errors, write a card with `Found by: logcat`, or the line `Logcat: ignored|checked, fine: <reason>` in `coverage.md`. If the phone gives no logcat, write `Logcat: Not verified: <reason>`. The lint refuses an Android run with none of these.
- `d.permissions("<package>")` lists the permissions the app asks for and which runtime ones are granted. It changes nothing. Put the result in `environment.md`. Testing a denied permission is not done: it would change the phone.

## Rules that stay the same
- A final button (Save, Send, Pay, Delete) is pressed only when the check-screen answers allow it, with a ledger row first. Log it as `final`. Inside a check, the press is also `final`.
- All test data carries `SHINGAN-TEST-<run id>` (or the user's own word, set with `run_state.py tag shingan-ui <word>` before the first record) and is listed in `created-records.md`.
- `adb` can type ASCII only. For any other text, write `skipped <check>: adb types ASCII only`.
- A Flutter screen may give no UI tree (`empty_tree_reason`). Then `tap_label` cannot find controls: tap by coordinates read from the screenshot, and write the label checks as `Not verified: no UI tree`.
- Use no `pm clear`, no uninstall, no install, no change of other apps.
- A skip needs a real reason that names this stage. `not verified here` is not a reason.

## Sizes and depth words
| Depth | What the log must show |
|---|---|
| Basic | The 4 checks (back-next, refresh, invalid, result). No size lines needed. |
| Deep (default) | All 12 checks, and `probe` lines at **360, 411 and 800 dp** (small phone, phone, tablet) for the screens you review. Or the line `Sizes: Not verified: <reason>`. A `Charter:` round is exempt. |
| Deep Drill | Deep, plus a `view <screen> dark` line, or `Deep Drill views: Not verified: <reason>`. |
| Big text (only when the user asks) | A `view <screen> font200` line, or `Big text: Not verified: <reason>`. Never part of Deep or Deep Drill. |

How to capture them:

    for dp in (360, 411, 800):
        d.with_width_dp(dp, lambda: d.probe("<screen>"))        # logs: probe <screen> <dp>dp: N small targets, M unlabeled controls[, C cut-off][, D double titles]
    d.with_dark(lambda: d.screenshot("<screen>-dark"));  d.log("view <screen> dark")
    # only when the user asked for big text:
    d.with_font_scale(2.0, lambda: d.screenshot("<screen>-font200"));  d.log("view <screen> font200")

The screen size and the old size are put back after each step, even when it fails. If the emulator or phone cannot take a size (some real phones refuse `wm size`), write `Sizes: Not verified: <reason>`. A 800 dp width on a small phone screen is a squeezed phone, not a real tablet: say so in the finding.

## Variants and labels (2.13.0)
`d.variants("<chooser>", ["Casual", "Sick", "Earned"], before=<open the list>)` opens each option, dumps the screen, and lists fields only some options show (for example Attach document missing for Sick leave). It logs `variants <chooser>: N options, G differ`. Nothing is submitted. When G is not zero, write a card with `Found by: variants`, or the line `Variants: ignored|checked, fine: <reason>`. A difference may be on purpose; say why you judged it so.

`d.probe()` also counts texts that start in a lowercase letter (`, N lowercase labels` on the probe line). When N is not zero, write a card with `Found by: labels` or the line `Labels: ignored|checked, fine: <reason>` (hints and user data are not labels).

## Layout check (2.12.0)
`d.probe()` also reads the UI tree for text that goes past the screen edge or past a parent that does not scroll (`cut-off`), and for the same title twice in the top third of the screen (`double titles`). The counts show in the probe line only when they are not zero. When they are, write a card with `Found by: layout`, or the line `Layout: ignored|checked, fine: <reason>` in `coverage.md`. A row inside a scrolling parent is skipped on purpose (a chip row that peeks is normal); look at those in the screenshot.

## Year lists (2.14.0)
When a year list or a year grid is open, call `d.year_range("<field>")`. It scrolls to both ends, chooses nothing, and logs `years <field>: 2000 to 2100`. There is no built-in limit: judge the range by what the field is for (attendance cannot be in the future, a document expiry can). Write a card with `Found by: years`, or the line `Years: ignored|checked, fine: <reason>` in `coverage.md`. A wheel picker or a Flutter list with no UI tree gives `NotVerified`: scroll it by hand and read the ends in screenshots.

## Roles (2.14.0)
When the user has a test login for more than one role, do the same screens once for each role. The user signs in on the phone; you never do. After each sign-in call `d.as_role("Team Lead")`, then try to open **every** screen the other roles could open and `d.probe()` it. The files are named `<screen>@team-lead-411dp.xml`. Use the same screen name for each role. Then run `python3 scripts/compare_styles.py shingan-ui/`, which writes `role_gaps`. A hidden button does not prove that the server refuses the action: say so in Status. With one role only, write `Roles: Not verified: <which logins are needed>` in `coverage.md`.
