# shingan-ui 2.6.0: consistency and leftovers (design)

Date: 2026-12-19. Status: approved in chat (user: "implement that").

## Why
The skill judges one screen at a time and measures few styles, so "the same thing looks different in different places" (fonts, sizes, colours, buttons) and cheap obvious bugs (`undefined` on screen, broken images, dead links) slip through. Found in a full review of the skill after the user asked about font mismatches.

## What is added (all live-only; no source needed)
1. **Leftover text** on every screen: `undefined`, `NaN`, `null`, `[object Object]`, `Invalid Date`, `Lorem ipsum`, `TODO`, `FIXME`, `{{…}}`, `${…}`.
2. **Broken things**: broken images, stretched images, dead same-origin links (Playwright mode; risky link words skipped). Console and failed requests were already captured.
3. **Style inventory** per screen: computed styles per element role (h1–h6, body text, label, button, input, link, icon) and fonts that failed to load.
4. **Cross-screen comparison** (`scripts/compare_styles.py`): odd-one-out values per role and property, near-duplicate colours, failed fonts, leftovers, broken images, wording and format mismatches, hover and focus gaps. Writes `evidence/consistency.json` and prints plain lines.
5. **Hover and focus states** (Playwright mode; browser-tool mode if the tool can hover).
6. **Words and formats**: mixed capital-letter styles on buttons, the same action under two names, mixed date and money formats.
7. **Tablet width 768** in the default views.

## Rules against false alarms
- Odd-one-out only: a value is flagged when the role appears on at least 3 screens, one value holds at least 60% of them, and the odd value is on at most 25%.
- Style findings are Minor by default; Major only when they hurt reading or access. Wording, format and capitalisation findings are Suspected unless seen with the user's eyes in a screenshot.
- New pass file `references/pass-consistency.md` says how each result becomes a finding.

## Non-goals
Source-code style rules (the scanner already has some), Android (later), spacing-scale judgement (only reported as counts).
