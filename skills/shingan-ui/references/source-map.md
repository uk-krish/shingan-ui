# Source map

The folders under `references/sources/` are copies. Each has its own workflow, written for a different job. Use only what this map marks `use`, for the pass named. A section marked `skip` is never followed, even where the copy says "always" or "never" or "stop and wait".

Skip reasons: **fixes** (edits code or design), **stop** (stops and waits for the user), **setup** (needs its own launcher, project files or state folders), **replaced** (this skill defines it), **scope** (outside this skill's job).

## design-quality
| File | Action | Pass or reason |
|---|---|---|
| METHOD.md | skip: setup. Use only the "Modes" section (Persuade, Operate, Read, Experience) to judge each screen by what it is for | UI, UX |
| reference/audit.md | use, the diagnostic scan and scoring criteria only; skip any "run" or "fix" steps and `design-quality detect` | UI, accessibility |
| reference/audit.native.md | use, same limits | UI, accessibility, platform |
| reference/critique.md, critique-rubric.md | use, the heuristics and scoring; skip steps that ask the user which command to run next | UX |
| reference/ios.md, android.md | use; for Android, skip the build, install and screenshot commands (the device script replaces them) | platform |
| reference/adapt.md, adapt.native.md | use as responsive and device checks; skip the steps that change code | UI, platform |
| reference/clarify.md | use as a copy, label and error-message check; skip rewriting | UX |
| reference/harden.md | use as an error-state, edge-case and i18n check; skip fixes | UX, workflow |
| reference/onboard.md | use as a first-run and empty-state check; skip building flows | UX, workflow |
| reference/operate.md, mode-operate.md, mode-read.md, mode-persuade.md | use to judge a screen by its mode | UX |
| reference/layout.md, typeset.md, colorize.md | use as checks only; skip the change steps and any detect command | UI |
| reference/component-review.md | skip: it generates and applies a components file and waits for the user's decisions | |
| reference/optimize.md | use as a performance checklist; say "not profiled" unless measured | UI |
| craft.md, craft-floor.md, shape.md, new-work*.md, init.md, document.md, extract.md, polish.md, bolder.md, quieter.md, distill.md, animate.md, delight.md, overdrive.md, generate.md | skip: fixes or setup | |
| live.md, live-setup.md, hooks.md, doctor.md, routing.md, region-map.md, visualize.md, degraded/* | skip: setup | |

## generic-ui-tells
| File | Action | Pass or reason |
|---|---|---|
| METHOD.md | use steps 5 (look at the running product), 6 (walk as three people), 7 (run the detector), 8 (diagnose) and "The short list" and "Rules that do not bend". Skip steps 1, 3, 4, 9, 10, 11, 12, the command table, `treat`, `style`, `chart`, `follow-up`, and the reviewer persona | capture, UI, UX |
| reference/tells.md, web.md | use | UI, UX |
| reference/ios.md, android.md, stacks.md | use | platform |
| reference/performance.md | use as a checklist; say "not profiled" unless measured | UX |
| reference/profiles.md | use to decide which checks to skip per kind of project, and report them under Not checked | all |
| reference/rtl.md | use only when screens are or should be right-to-left | UI |
| reference/report.md | skip: replaced by `report-format.md`. Its fix-cost ladder is not used | |
| reference/treatment.md, styles.md, styles/*, chart.md | skip: fixes or setup | |
| scripts/detect.js | use, run as `capture-web.md` describes | code evidence |
| scripts/dom-probe.js | use, through `scripts/probe_page.py` | live evidence |
| scripts/record.js, hook.js, package.json | skip: fixes | |

## design-heuristics
| Section | Action |
|---|---|
| Critique Framework 1 to 5 (first impression, usability, hierarchy, consistency, accessibility) | use: UX, UI |
| How to Give Feedback | use "be specific" and "explain why"; skip "acknowledge what works" and "suggest alternatives" beyond one fix idea |
| Output template, "What Works Well", "Overall Impression", Tips, Connectors | skip: replaced by `report-format.md` |

## wcag-audit
| Section | Action |
|---|---|
| WCAG 2.1 AA Quick Reference, Common Issues, Testing Approach | use: accessibility. Correction: touch target 44 x 44 (2.5.5) is level AAA, not AA. WCAG 2.2 AA (2.5.8) requires 24 x 24 CSS px. Apply 44 pt on iOS and 48 dp on Android as platform rules |
| Output template, Connectors, Tips | skip: replaced by `report-format.md` |

## app-qa-method
| Section | Action |
|---|---|
| Mindset, Safety Rules | use. Keep the stricter rule: local and staging only |
| Output Files, "Order of Work" (stop after Phase 1) | skip: stop, replaced |
| Phase 1 Inventory | use: capture |
| Phase 2 Code Review: correctness, validation, error handling, data integrity | use: UX, workflow, cross-check |
| Phase 2 other items (dependencies, configuration, code quality) | skip: scope |
| Phase 3 Security | skip: scope. The read-only `ui-only-validation` check lives in `cross-check.md` |
| Phase 4 Performance | use the frontend items as a checklist, "not profiled" unless measured |
| Phase 5 Live Testing | use test-design techniques and the role matrix. Skip the security checks |
| Phase 6 Cross-Check | use: cross-check |
| Phase 7 Workflow and Gap Pass | use: workflow |
| Finding Format, Test Case Format, Final Output, Rules | skip: replaced |
