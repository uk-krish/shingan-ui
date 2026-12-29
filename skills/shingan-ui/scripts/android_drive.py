#!/usr/bin/env python3
"""Android checks a script can prove. Each writes its own log line; a line ending [problem] needs a card (Found by: drive <check>).
Usage: python3 scripts/android_drive.py back-draft   <shingan-ui folder> <task> <stage> --field "Reason" --open "Apply" [--open ...]
       python3 scripts/android_drive.py search-empty <shingan-ui folder> <task> <stage> --field "Search"
       python3 scripts/android_drive.py main-button  <shingan-ui folder> <task> <stage> --field "Submit leave request"
Start on the screen itself. --open lists the taps that reopen the form after Back closed it. Final buttons are never tapped.
The staging sentence comes from run.json (answers.backend_confirmed = yes)."""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import android_checks as ck
from android_device import Device, NotVerified

FINAL = re.compile(r"\b(submit|save|send|delete|remove|approve|reject|confirm|pay|publish|sign out|log ?out|withdraw|cancel (leave|request))\b", re.I)
WARNING = re.compile(r"discard|unsaved|keep editing|are you sure|lose (your )?changes|save (as )?draft", re.I)
NONSENSE = "zzqx-nothing"

def _read(d, name):
    with open(d.ui_dump(name), encoding="utf-8") as f: return f.read()

def _log(d, task, stage, check, text, problem=False):
    d.log("%s s%s %s -> %s (scripted)%s" % (task, stage, check, text, " [problem]" if problem else ""))
    return "problem" if problem else "ok"

def _skip(d, task, stage, check, why):
    d.log("%s s%s skipped %s: %s" % (task, stage, check, why)); return "skipped"

def _enter(d, field, text, name):
    """Tap the field and type. Returns the dump from before typing, or None when the field is not there."""
    before = _read(d, name)
    pos = ck.find_label(before, field)
    if not pos: return None
    d.tap(pos[0], pos[1], field)
    d.type_text(text, d.ui_dump(name))
    if d.keyboard_shown(): d.back()  # this Back only closes the keyboard
    return before

def back_draft(d, field, reopen, task, stage, text="demo draft"):
    """Type, press Back, reopen. A problem when the text is gone and nothing warned."""
    for label in reopen:
        if FINAL.search(label): raise ValueError("%r looks like a final button; it is never tapped" % label)
    check, name = "browser-back", "back-draft-%s-s%s" % (task, stage)
    form = _enter(d, field, text, name)
    if form is None: return _skip(d, task, stage, check, "no field labelled %r" % field)
    typed = _read(d, name + "-typed")
    if text not in typed: return _skip(d, task, stage, check, "the typed text does not show in the UI tree, so its loss cannot be seen")
    d.back()
    after = _read(d, name + "-back")
    new = " ".join(ck.texts(after) - ck.texts(typed))
    if WARNING.search(new):
        d.back()  # leave the dialog; the form stays
        return _log(d, task, stage, check, "Back with typed text asks before closing")
    if text in after: return _log(d, task, stage, check, "Back did not close the form and the text is still there")
    try:
        for label in reopen: d.tap_label(label, d.ui_dump(name + "-reopen"))
    except NotVerified as e: return _skip(d, task, stage, check, "Back closed the form and it could not be reopened (%s)" % e)
    again = _read(d, name + "-again")
    marks = ck.control_names(form)
    if not marks or len(marks & ck.control_names(again)) * 2 < len(marks): return _skip(d, task, stage, check, "Back closed the form and it did not reopen")
    if text in again: return _log(d, task, stage, check, "Back closed the form and the draft was still there on reopening")
    return _log(d, task, stage, check, "Back closed the form with no warning and the typed text was lost", True)

def search_empty(d, field, task, stage):
    """A search that matches nothing should say so in words the screen did not already show."""
    name = "search-%s-s%s" % (task, stage)
    before = _enter(d, field, NONSENSE, name)
    if before is None: return _skip(d, task, stage, "search-empty", "no field labelled %r" % field)
    after = _read(d, name + "-after")
    if NONSENSE not in after: return _skip(d, task, stage, "search-empty", "the search text does not show in the UI tree")
    new = {t for t in ck.texts(after) - ck.texts(before) if NONSENSE not in t}
    return _log(d, task, stage, "search-empty", "a search with no match %s" % ("shows: " + "; ".join(sorted(new))[:80] if new else "shows no message of its own"), not new)

def main_button(d, label, task, stage):
    """Run after something expanded or an error appeared: is the main button still on the screen? Taps nothing."""
    xml = _read(d, "main-%s-s%s" % (task, stage))
    there = bool(ck.find_label(xml, label))
    return _log(d, task, stage, "main-button", '"%s" is %s' % (label, "on the screen" if there else "not on the screen; the user has to scroll to find it"), not there)

def main(argv):
    a = argparse.ArgumentParser(usage=__doc__)
    a.add_argument("check", choices=("back-draft", "search-empty", "main-button"))
    for n in ("folder", "task", "stage"): a.add_argument(n)
    a.add_argument("--field", required=True); a.add_argument("--open", action="append", default=[]); a.add_argument("--serial")
    x = a.parse_args(argv)
    d = Device.for_run(x.folder, serial=x.serial)
    try:
        d.connect()
        if x.check == "back-draft": got = back_draft(d, x.field, x.open, x.task, x.stage)
        else: got = {"search-empty": search_empty, "main-button": main_button}[x.check](d, x.field, x.task, x.stage)
    except (NotVerified, ValueError) as e: print("NOT VERIFIED: %s" % e); return 3
    print(got); return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
