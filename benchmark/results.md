# Shingan UI benchmark: scripted checks

App: `benchmark/app (index.html, list.html, form.html, cards.html)`. Runs: 3. Same result every run: yes.

| Measure | Result |
|---|---|
| Planted bugs the scripts can see | 16 |
| Found by the scripts | **16 of 16** (B01, B02, B03, B04, B05, B06, B07, B08, B09, B10, B11, B12, B13, B14, B15, B16) |
| Missed | none |
| False alarms (a flag that maps to no planted bug) | **0** |
| Correct controls wrongly flagged | none |
| Log line `unlabeled control` vs the real list | same |
| Bugs only an agent can find (not measured here) | 4 |
| Time, 3 pages x 3 sizes (probe) | 5.8, 5.6, 5.5 s |
| Time, cross-page compare | 0.0, 0.0, 0.0 s |
| Text an agent reads from these files | 3293 bytes (a count of bytes, not tokens) |

Not measured: the agent's own driving (clicks, wrong input, workflow bugs). Score an agent run with `python3 benchmark/score.py --findings <folder>/findings.csv`.

