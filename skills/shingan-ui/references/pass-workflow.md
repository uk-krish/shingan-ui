# Pass: workflow gaps

A workflow gap is a place where a user cannot start, finish, confirm, undo or recover a task. Judge tasks, not screens: a screen can look fine and still be a dead end.

Read only the evidence folder and the inventory. Do not capture again.

## Step 1: List the tasks
The task map in `workflows.md` is the list; add any task the capture showed that the map missed. Each task has the stages it was driven through. If the file is missing, build the list from the inventory: what users come to do in each module: sign in, pay, cancel, export, search, edit a record, invite a person. Take them from the menu items, the primary buttons and the forms. Give each task an ID and the role that does it.

## Step 2: Walk each task and answer
For every task, answer from the evidence, and cite the action log line or the source line:
1. Can the user start it? Is there a visible way in from where they are?
2. Can they finish it? Does every step lead to the next one?
3. Is the result confirmed on screen, in words?
4. Can they go back or leave without losing what they entered?
5. For a destructive or costly step: is there a confirmation, and can it be undone?
6. Does each step show loading, empty, error and offline states?
7. Can every role that needs this task reach it? Can a role that should not reach it still reach it?
8. After a refresh, the back button, or a session timeout, is the user's work still there?

Use the state-transition and exploratory techniques in `references/sources/app-qa-method/METHOD.md` (Phase 5) and its workflow and gap checklist (Phase 7): illegal jumps between states, double click, refresh while saving, back after submit, two tabs, session timeout.

## Step 3: Record each gap as a finding type
Name exactly one of these gap types in `Found by` (for example `workflow pass, no-confirmation`). The title says what the user experiences, never the type name:
- `dead-end`: a step with no way forward and no way back, such as a success page with no link or menu.
- `no-confirmation`: a destructive or costly action runs at once with no confirmation.
- `no-undo`: an action cannot be reversed and the user is not told.
- `missing-state`: a loading, empty, error or offline state is not shown where the user needs one.
- `role-cannot-reach`: a role needs a step it cannot reach, or a role reaches a step it should not.
- `data-lost`: entered data or a changed state is lost on refresh, back, timeout or a failed save.
- `wrong-result`: the screen shows a result that breaks a rule in `rules.md`, such as a total that is not the sum of its items.

Severity: a gap that loses data or money with no recovery is a Blocker. A gap that stops a core task is a Blocker. A gap that adds serious friction is Major. Everything else is Minor.

## Step 3b: Check every rule
For each rule in `rules.md`, find the stage where it applies in the evidence and compare. A broken rule is a `wrong-result` finding. Its `Found by` names the rule by task and line number in `rules.md` (count from 1 inside the task), for example `workflow pass, wrong-result, rule T-03 #2`; the lint looks it up, and a broken `(guessed)` rule is never Confirmed: Problem states the rule in plain words, Expected gives the right value, Actual gives what the screen showed. A rule ending `(guessed)` caps the finding at Suspected, and its Status adds "rule drafted by the skill, not confirmed by you". A rule ending `(yours)` can be Confirmed when it was seen running. A rule you could not check gets `Not checked: <reason>` in `coverage.md`, never a pass. A rule that held goes in the "Checked, no problem found" table of `coverage.md`, with its evidence.

## Step 4: Confidence
Confirmed needs logged steps that reproduce it live. A gap seen only in the code is Suspected, and the card says it was not replayed.
