# Capture with the agent's own browser (no Playwright)

Use this whenever the session has a browser tool (the Codex built-in browser, Claude in Chrome, the Claude desktop browser). It is the first choice, ahead of Playwright. The result must match `capture-web.md` step 3, so the passes read the same kind of evidence.

Same safety rules as `capture-web.md`: local and staging only, test accounts only, nothing destructive, no passwords typed or stored. If the browser is already signed in with a test account, use that session; if a page shows a login, mark the screen Not verified.

## Per screen
1. Open the URL. If the final address is a login page you did not ask for, log `NOT VERIFIED <url>: redirected to <address>`, mark the screen and later screens of that role Not verified, and continue with screens that need no login.
2. This step is required in every browser tool, including the Codex built-in browser: the lint rejects a report with no style data unless `coverage.md` says `Consistency: Not verified: <reason>`. In Codex, read the file and pass its text to the page, for example `await tab.playwright.evaluate(code)` (Playwright runs a string that holds an arrow function). Evaluate the contents of `references/sources/generic-ui-tells/scripts/dom-probe.js` in the page once (this defines `window.tellsProbe`), then evaluate `scripts/page-checks.js` and save its returned object as `evidence/<module>/<screen>-checks-<width>.json`.
3. Take a screenshot and save it as `evidence/<module>/<screen>-<width>-<light|dark>.png`.
4. Repeat steps 2 and 3 at 375, 768 and 1280 wide. Resize the window if the browser tool can, then wait until `viewport` in the page-checks result equals the width you asked for (some tools lag; `compare_styles.py` skips a capture whose real width differs from its file name, so retake it); if the tool cannot resize, run only the widths it gives you and mark the other widths Not verified in `coverage.md`.
5. Dark mode, 200% zoom, and the 1920 width only in a deep pass, and only if the tool can set them; otherwise mark them Not verified with the reason. Do not guess from the light screenshot.
5b. At 1280, if the tool can hover: hover up to 3 controls of each kind (button, link, input) and read their computed colour, background, underline, shadow and border before and after; then give each one keyboard focus (press Tab, or call focus; both are fine, and focus does not need hover) and read its colour, underline and its outline and shadow. Save `evidence/<module>/<screen>-states.json` as a list of `{"role", "text", "hover_changed", "focus_visible"}`. Hovering is not clicking: never click to test a state. If the tool cannot hover, mark hover Not verified in `coverage.md`.
5c. When all screens are captured, run `python3 scripts/compare_styles.py shingan-ui/` once. It writes `evidence/consistency.json`, which the lint requires whenever any `*-checks-*.json` exists.
6. If the tool shows network requests, add `otherhost <url>` to the same file for each request to a host that is not the app's own host; the lint asks for a note on every such host (`Other host <host>: checked, fine: <reason>` in `coverage.md`). Read the browser console and failed network requests if the tool shows them; save them as `<screen>-console-network.log`. Every page you meet during the run that answers 404 or 500 goes in that file as `deadlink <status> <url>`. If it does not, say so in `coverage.md`.
7. Append a line to `evidence/<module>/actions.log` for every page load, click, key press and form submit, as `HH:MM:SS <what you did>`. For every page load write exactly `open <full URL> at <width>px <light|dark>` (the lint uses this line to know a live check ran). There is no helper: write each line yourself, at the time you act.

Then use the app the way `capture-web.md` step 3.3 says (empty, invalid and long input, refresh after a change, a screenshot about 300 ms after each click that sends a request, if the tool allows timing like that).

Evidence from this mode is weaker than `probe_page.py` on viewports, dark mode and logs. Say in `coverage.md` which mode was used.

## Driving a task
For each task in `workflows.md`, walk its stages in order and run the drill set from `references/drill.md` on each. Use only actions the tool offers (click, type, upload a file from `make_fixture.py`, press a key, navigate, resize) and reads. If the tool cannot upload a file or hold a drag, mark that stage `Blocked: needs a recording` and go on. Write one `actions.log` line per check.
