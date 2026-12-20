# Stand-in drive on the benchmark app (2026-12-20, version 2.8.0 plus fixes)

I played the agent myself: a script drove the app with real Playwright checks and logged each check in the format `drill.md` asks for. I then wrote the report files and ran the lint. It was **not** a run by Codex or Claude through the skill's normal loop, so it shows that the rules can be met, not how often a real agent meets them.

| Measure | Result |
|---|---|
| Tasks driven to the end | 3 of 3 (21 stages of checks, one final press) |
| Agent-only bugs found | **4 of 4** (wrong total, letters in Phone, negative price, Delete with no confirmation) |
| Script-visible bugs reported as cards | 12 of 12 (11 on the first pass, 1 after the lint caught the omission) |
| Correct parts wrongly reported (tax total 118) | none |
| Lint problems on the first try | 2: a four-word Impact line, and a missing console-error card |
| Lint at the end | clean |

What the drive showed, and what changed in 2.8.1:

| Finding | Change |
|---|---|
| The log line said `1 unlabeled control` on a page whose inputs all have labels | The count now comes from the name check, not from empty visible text |
| The lint did not notice that I left out the console error | A console error or a failed request now needs a card, or a line `Console errors: checked, fine: <reason>` |
| Checks that press Save (bad input, empty, double click) are final presses, but only one was logged | `drill.md` says every such press is logged as `final`, with the ledger row first |
| A Save that keeps no record had no clear ledger rule | `drill.md` says how to write the row |

Not covered: the rules were met by a script that knows them. A real agent may still need several lint loops. Check the first real run.
