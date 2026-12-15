# Pass: code versus live app

Compare what the source says with what the live capture shows. Run this pass only in "both" mode. In a source-only run, list these checks under Not verified in `coverage.md`.

Read only the evidence folder and the source. Do not capture again.

## Checks
- `orphan-route`: a route is defined in the code but no link, menu item or redirect in the app leads to it. Proof: the source line that defines the route, a search of the source for links to it that finds none, and the nav walk in `actions.log` that did not find it.
- `no-handler`: a button, form or link in the live app that does nothing. Proof: the click in `actions.log` with no network call and no visible change, plus the source line with no handler or an empty one.
- `unseen-state`: a loading, empty or error state exists in the code but was never seen during capture. Proof: the source line, and the steps tried to trigger it. Say which steps failed to trigger it, so the developer knows whether it is dead code or untested.
- `ui-only-validation`: a rule enforced only in the page. Proof: the validation source line, and a direct request without the rule that the server accepted. Send only read-only or clearly harmless requests, with the test account, and never against anything but local or staging.

## Records
Each check yields a finding with `Found by: cross-check`. Cite both sides in the card: the source file and line, and the evidence file. A finding with only one side is Suspected.
