# Capture: Android

Same idea as web: capture once, then every pass reads the same evidence. Source evidence comes from a scanner, live evidence from a device over `adb`. The bugs checked are in `references/android-catalog.json` (A01 to A09); each entry has a code rule, a live check and the manual steps to verify it.

## Intake
Ask once, in one message:
1. Source folder path (optional).
2. Device or emulator reachable by `adb` (optional). If several are attached, the serial.
3. Screens to open: deep links (`scheme://path`) or activity names (`package/.Activity`). Screens that need taps to reach are not opened in this version and are Not verified live.
4. The sentence "the installed build uses a staging or test backend", in the user's words. An Android app has no URL to check, so this sentence is the production guard. No sentence means source-only: run no device command that touches the app. A build the user calls production or live is refused the same way.
5. Scope and depth: `Basic`, `Deep` (default) or `Deep Drill`.

Never ask for a password. A screen behind a login that the build does not already hold open is Not verified.

## Source evidence
Run `python3 scripts/android_scan.py <source folder> > shingan-ui/evidence/android-scan.json`. It prints the frameworks it recognises on stderr: native (Kotlin, Java, Compose, XML), Flutter (Dart rules F01 to F13: UI, accessibility, and workflow gaps such as an undisposed controller, a blocked Back button, or an async screen with no error state), react-native and capacitor (no source rules yet: say so in `coverage.md` and rely on the live checks and the screenshot passes). Screenshots, the dark pass, the large-text pass and the press-and-hold pixel check read the running screen, so they work on any framework. The touch-target and label checks read the accessibility tree and are reported Not verified where it is empty. A project the scanner does not recognise gets live checks only. It skips `build/`, `.gradle/` and `node_modules/`, and returns hits with catalog id, file and line. Every hit is Suspected. Also read the Android guides marked `use` in `references/source-map.md` for what the scanner cannot see (navigation, state handling, Back behaviour).

## Live evidence (only with the staging sentence)
Use `scripts/android_device.py` (device) and `scripts/android_checks.py` (checks on the dump and screenshots) from a short Python snippet; the device script logs every adb call to `actions.log`:

    import sys; sys.path.insert(0, "scripts")
    from android_device import Device, NotVerified
    import android_checks as ck
    d = Device(out="shingan-ui/evidence/<module>", staging_confirmed=True)   # serial="..." when several devices
    d.connect(); d.start("<deep link or package/.Activity>", package="<staging package id>")   # package pins a deep link to the staging build
    shot = d.screenshot("<screen>-light"); dump = d.ui_dump("<screen>")
    d.with_dark(lambda: d.screenshot("<screen>-dark"))                      # dark pass
    d.with_font_scale(1.3, lambda: d.screenshot("<screen>-font13"))         # large text pass
    xml = open(dump).read()
    why = ck.empty_tree_reason(xml)   # a Flutter region (or an unreadable dump) may expose no nodes
    hits = ck.touch_target(xml, d.density()) + ck.no_label(xml)   # still valid for the nodes that exist; if `why`, the rest of the screen is not clean, it is not verified
    pressed = d.press_hold(cx, cy, "<screen>-pressed-<n>")                  # DOWN, screenshot, CANCEL
    corners = ck.pressed_corners(shot, pressed, bounds)

- Press-and-hold up to 6 clickable controls per screen, buttons and tabs first, taking the centre and bounds from the dump. The press is one on-device command (DOWN, screenshot, CANCEL) and never sends UP, so a normal click does not fire. On a very slow device the finger can stay down past the long-press time (about 0.5 s) and a long-press action (menu, selection) may open; that is why live checks run only on a staging build. Use no tap, no text input, no install and no data clearing.
- The pressed look needs Android 10 (API 29). Older: Not verified.
- Dark theme and font scale are restored after each pass, even when a step fails.
- Compare the 1.3 font screenshot with the normal one for cut-off text (A07, A08) and the dark screenshot for white panels or unreadable text (A09). Judge these by looking at the screenshots; the scripts only capture them.

## Turning results into findings
| Evidence | Confidence |
|---|---|
| Live check hit and a scanner hit for the same catalog id | Confirmed |
| Live check hit only: touch target or no label | Confirmed, "Found by" says live check |
| `pressed_corners` hit only | Confirmed only after you open the normal and pressed screenshots and see the square layer yourself; otherwise Suspected |
| Scanner hit only | Suspected, and the card says it was not seen live |
| Live capture that could not run | Not verified, with the reason |

Severity comes from the catalog entry, raised one step when the control sits on a core task (sign-in, payment, navigation). Steps to verify are the catalog's `verify` steps, with the start state and the screen from `actions.log`. "Where" names the screen and the visible label; the resource id and the file and line go in `Source`. Evidence is stored only when a finding cites it (see `report-format.md`).

Wrap every device step in `try/except NotVerified as e` and write `e` as the reason; adb missing, adb timing out and a device dropping offline all arrive as `NotVerified`. If restoring dark mode or font scale fails, the message holds the one adb command that puts it back; give it to the user.

Skip the web intake in `capture-web.md` for an Android app: this file is the intake, and nobody is asked for a test login.

## Not verified, with the reason to write
- No device: "no device or emulator attached to adb".
- `unauthorized`: "USB debugging was not accepted on the phone".
- Two or more devices and no serial: list the serials and stop live capture.
- Screenshot returns one flat colour: "secure window blocks screenshots" (the script raises this).
- Android below 10: pressed look not checked.
- No staging sentence: live checks not run.
- `empty_tree_reason` returns text: write that text as Not verified for the touch target and label checks on that screen, even if other nodes gave hits. Never report that screen's checks as clean.
- Screens that need taps to reach: "needs navigation by tap; not done in this version".

## Driving a task
First map the app and get the module plan approved (`drill-android.md`, "Screen map and module plan").
For each task in `workflows.md` use the drill set in `references/drill.md`: tap through the stages, press system Back, rotate the device, kill and relaunch the app (this is the refresh case), and read each screen with `uiautomator`. Stop before the writing stage unless `commit` is `allow-staging`. A stage you cannot reach is `Blocked: <what is needed>`.
