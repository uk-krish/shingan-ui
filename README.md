# shingan-ui

Finds UI, UX and workflow gaps in a frontend app (web live; Android and iOS source analysis only) and writes one ranked report. Local and staging only. Internal use.

## Install

Claude Code (two separate prompts):

    /plugin marketplace add uk-krish/shingan-ui
    /plugin install shingan-ui@shingan-ui

Codex:

    codex plugin marketplace add uk-krish/shingan-ui
    codex plugin add shingan-ui@shingan-ui

The repo is private: the machine must be signed in to GitHub. Live capture needs Node 18+ and `pip install playwright && playwright install chromium`; without them the skill runs source-only.

Update: `/plugin marketplace update shingan-ui` (Claude Code).

## Full drive (2.5.0)
On a running web app (local or staging) the skill now finishes every workflow in scope, step by step, pressing Next through to the end.
- It asks first: the whole app or named modules, local or staging, and whether you will be there to answer.
- It walks the app, then shows one check screen: size, a time range, the rules it drafted for right answers, and the data questions (is the database disposable; for staging, is it shared, can it send real messages, may it add records). After "Go" it does not stop again.
- Test data is created only through the app's screens and tagged `SHINGAN-TEST-<run id>`. The skill never changes the database directly and never cleans up. It lists every record in `created-records.md` with how to remove it. It may press the app's Delete only on records it created.
- The lint refuses a report where a step was skipped, stopped without an allowed reason, or marked done with no log line.
- A long run can be continued later.

Tests: `python3 -m unittest discover -s tests`.

## Android (2.0, Flutter rules in 2.1)
For an Android app the skill scans the source (Kotlin, Compose, XML) for a catalog of nine known bugs, such as a ripple that is not clipped to a rounded shape, a selected state drawn with square corners, a touch target under 48dp, a missing content description, text in dp, and hard-coded colours that break dark theme.

With a device or emulator it can also check the running app. This needs `adb` on your PATH and USB debugging accepted on the phone. Before it runs any command that touches the app, you must say in words that the installed build uses a staging or test backend. Without that sentence it only reads source. The live checks take screenshots and the UI tree, switch dark mode and font scale (and restore them), and press and hold a control without releasing it. They never tap, type, install or clear data. The pressed look needs Android 10 or newer.

From 2.1 the scanner recognises the framework: native Kotlin/Java/Compose/XML and Flutter (Dart rules for an unclipped splash, a hidden splash, missing labels, small tap targets, ignored text scale, white surfaces, plus workflow gaps: an undisposed animation controller, a blocked Back button, Navigator.push under GoRouter, async screens with no error state). React Native and Capacitor projects get live checks only; source rules for them are not written yet. In a Flutter app the touch-target and label checks need the accessibility tree and are reported Not verified when the screen exposes none.
