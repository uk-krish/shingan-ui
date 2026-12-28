# Shingan UI benchmark: scripted checks

App: `benchmark/app (index, list, form, cards, leave, alerts, inbox, review, letter, attendance .html)`. Runs: 3. Same result every run: yes.

| Measure | Result |
|---|---|
| Planted bugs the scripts can see | 19 |
| Found by the scripts | **19 of 19** (B01, B02, B03, B04, B05, B06, B07, B08, B09, B10, B11, B12, B13, B14, B15, B16, B17, B18, B19) |
| Missed | none |
| False alarms (a flag that maps to no planted bug) | **0** |
| Correct controls wrongly flagged | none |
| Log line `unlabeled control` vs the real list | same |
| Bugs only an agent can find (not measured here) | 6 |
| Time, 10 pages x 3 sizes (probe) | 17.9, 18.3, 18.5 s |
| Time, cross-page compare | 0.0, 0.0, 0.0 s |
| Text an agent reads from these files | 7296 bytes (a count of bytes, not tokens) |

Not measured: the agent's own driving (clicks, wrong input, workflow bugs). Score an agent run with `python3 benchmark/score.py --findings <folder>/findings.csv`.
