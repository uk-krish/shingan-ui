# Pass: consistency and leftovers

This pass finds what looks or reads differently in places where it should look the same, and things left half-done on screen. It reads only `evidence/consistency.json`, which `scripts/compare_styles.py shingan-ui/` writes after capture, plus the screenshots it points to. It needs no source code.

## Step 1: Run the comparison
After every screen is captured, run `python3 scripts/compare_styles.py shingan-ui/`. It prints one plain line per result and writes `evidence/consistency.json`. It compares the same kind of element (h1 to h6, body text, labels, buttons, inputs, links, icons) across all screens at 1280 wide, and flags a value only when it is the odd one out: the element appears on at least 3 screens, one value holds at least 60% of them, and the odd value is on a single screen or on at most 25% of them.

## Step 2: Check each result in a screenshot
Open the screenshot of an odd screen and of a majority screen side by side. Drop a result when the difference is plainly on purpose, such as a large hero title on the home page only, a destructive button in red, or a page that is a different product area with its own look. Say in the card's Status why you kept it.

## Step 3: Record each result as a finding
Name exactly one of these in `Found by` (for example `consistency pass, style-mismatch`). The title says what the user sees, never the type name.

| Result in consistency.json | Found by | Type | Severity |
|---|---|---|---|
| `style_mismatches` (font family, size, weight, line height, colour, radius, button or input height, icon size) | `style-mismatch` | UI | Minor; Major when it makes text hard to read or a control hard to recognise |
| `near_colors` | `near-duplicate-colour` | UI | Minor |
| `failed_fonts` | `font-not-loaded` | UI | Minor; Major when the fallback font breaks the layout |
| `leftovers` (undefined, NaN, null, [object Object], Invalid Date, Lorem ipsum, TODO, FIXME, {{…}}, ${…}) | `leftover-text` | Workflow | Major when it replaces a value the user needs (a total, a name, a date); otherwise Minor |
| `broken_images` | `broken-image` | UI | Minor; Major when the image is the only way to understand the content |
| `stretched_images` | `stretched-image` | UI | Minor |
| `dead_links` | `dead-link` | Workflow | Major for a link in the main menu or a task step; otherwise Minor |
| `capitalization` | `wording-mismatch` | UX | Minor |
| `synonyms` (the same action under two names) | `wording-mismatch` | UX | Minor |
| `date_formats`, `money_formats` | `format-mismatch` | UX | Minor; Major when the formats can be read as different values (03/04 as March or April) |
| `cut_off` (text hidden by a box that clips it, or cut by the screen edge; a row that scrolls is listed with the note "a row that scrolls", judge it in the screenshot) | `layout` | UI | Major when the cut text is a button, tab or price; otherwise Minor |
| `broken_words` (a word split in the middle, not at a hyphen or slash) | `layout` | UI | Minor; Major for a date, a number or an ID |
| `duplicate_titles` (two titles with the same words in the top of a screen) | `layout` | UI | Minor |
| `overlaps` (text drawn over other text) | `layout` | UI | Major |
| `variant_gaps` (a field that only some options of a dropdown, radio group or tab row show) | `variants` | UX | Minor; Major when the missing field is a required step (a document the rule needs). Often on purpose: ask whether the option should have it |
| `role_gaps` (Android: which roles opened each screen, and controls only some of them have) | `role-cannot-reach` | Workflow | Ask two things. Does a role miss something it needs? Does a role see something it should not, above all on a screen every role opened? Compare with `## App rules`. Names and other user data in the list are not controls to report. Major when personal or pay data is open to the wrong role |
| `year_ranges` (the first and last year of each year list; always listed, it is a fact and not a fault) | `year-range` | UX | Ask what the field is for: attendance cannot be in the future, a birth date cannot either, a document expiry can run many years. A range that lets a user pick a year that cannot be right is a finding: Minor; Major when that choice saves. Otherwise write `Consistency year_ranges: checked, fine: <reason for each list>` |
| `lowercase_labels` (a label, legend, table head or heading starting in lowercase) | `labels` | UI | Minor |
| `hover_gaps` | `no-hover-style` | UI | Minor |
| `no_focus` | `no-focus-style` | Accessibility | Major (WCAG 2.4.7 Focus Visible) when a screenshot of the focused control shows no visible change; otherwise Suspected |

One card per problem, not per screen: list every odd screen in Where and the values in Actual. Evidence is the two screenshots and `evidence/consistency.json`.

## Step 4: Confidence
A result checked in the screenshots is Confirmed with Status `Seen running in the app`. Wording, capitalisation and format results that you did not see in a screenshot are Suspected. A result you could not check in a screenshot (the screen was not saved) is Suspected with Status `Seen running once, steps not replayed`.
