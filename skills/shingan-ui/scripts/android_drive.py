#!/usr/bin/env python3
"""Android checks a script can prove. Each writes its own log line; a line ending [problem] needs a card (Found by: drive <check>).
Usage: python3 scripts/android_drive.py back-draft   <shingan-ui folder> <task> <stage> --field "Reason" --open "Apply" [--open ...]
       python3 scripts/android_drive.py search-empty <shingan-ui folder> <task> <stage> --field "Search"
       python3 scripts/android_drive.py main-button  <shingan-ui folder> <task> <stage> --field "Submit leave request"
The check name in the log is browser-back, search-empty or main-button.
Start on the screen itself. --open lists the taps that reopen the form after Back closed it. Final buttons are never tapped.
The staging sentence comes from run.json (answers.backend_confirmed = yes)."""
import argparse, os, re, sys, time
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import android_checks as ck
from android_device import Device, NotVerified

FINAL = re.compile(r"\b(submit|save|send|delete|remove|approve|reject|confirm|pay|publish|sign out|log ?out|withdraw|place order|cancel (leave|request))\b", re.I)
WARNING = re.compile(r"discard|unsaved|will be lost|will lose|lose (your )?changes|without saving|keep editing|are you sure|press back again", re.I)
KEEP = re.compile(r"^(keep( editing)?|continue editing|stay|cancel|no)$", re.I)  # the dialog answers that keep the form
ASKS = re.compile(r"^(keep( editing)?|continue editing|stay|discard( changes)?)$", re.I)
ANSWER = re.compile(r"^(keep( editing)?|continue editing|stay|discard( changes)?|cancel|no|yes|leave|exit|ok)$", re.I)
SEARCHBOX = re.compile(r"search|find|filter", re.I)
NONSENSE = "zzqx-nothing"

def _read(d, name):
    with open(d.ui_dump(name), encoding="utf-8") as f: return f.read()

def _name(n): return " ".join((n.get("text") or n.get("content-desc") or "").split())

def _field(xml, label):
    """Centre of the text field with this hint, text or description. Only a text field is ever tapped by --field."""
    for n in ET.fromstring(xml).iter("node"):
        if not (n.get("class", "").endswith("EditText") or n.get("hint")): continue
        if label in (n.get("hint"), n.get("text"), n.get("content-desc")) and ck._bounds(n):
            l, t, r, b = ck._bounds(n); return (l + r) // 2, (t + b) // 2
    return None

def _buttons(xml):
    """Names of the clickable controls, whole and by first line."""
    out = set()
    for n in ck._clickable(xml):
        t = n.get("text") or n.get("content-desc") or next((c.get("text") or c.get("content-desc") for c in n.iter("node") if c.get("text") or c.get("content-desc")), "")
        if t.strip(): out |= {" ".join(t.split()), t.strip().split("\n")[0].strip()}
    return out

def _log(d, task, stage, check, text, problem=False):
    d.log("%s s%s %s -> %s (scripted)%s" % (task, stage, check, text, " [problem]" if problem else ""))
    return "problem" if problem else "ok"

def _skip(d, task, stage, check, why):
    d.log("%s s%s skipped %s: %s" % (task, stage, check, why)); return "skipped"

def _enter(d, field, text, name):
    """Tap the field and type. Returns the dump from before typing, or None when the field is not there."""
    before = _read(d, name)
    pos = _field(before, field)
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
    new = ck.texts(after) - ck.texts(typed)
    answers = {b for b in _buttons(after) - _buttons(typed) if ANSWER.match(b)}
    if (answers and WARNING.search(" ".join(new))) or any(ASKS.match(b) for b in answers):
        keep = sorted(a for a in answers if KEEP.match(a))
        if keep: d.tap_label(keep[0], d.ui_dump(name + "-dialog"))  # never a second Back: it may be the one that discards
        return _log(d, task, stage, check, "Back with typed text asks before closing")
    if WARNING.search(" ".join(new)) and text in after: return _log(d, task, stage, check, "Back with typed text warns and keeps the form")
    if text in after: return _log(d, task, stage, check, "Back did not close the form and the text is still there")
    marks = _buttons(form)
    if _field(after, field) and len(marks & _buttons(after)) * 2 >= len(marks):
        return _log(d, task, stage, check, "Back cleared the typed text with no warning", True)
    if not reopen: return _skip(d, task, stage, check, "Back closed the form and no --open taps were given to reopen it")
    try:
        for label in reopen: d.tap_label(label, d.ui_dump(name + "-reopen"))
    except NotVerified as e: return _skip(d, task, stage, check, "Back closed the form and it could not be reopened (%s)" % e)
    again = _read(d, name + "-again")
    if text in again: return _log(d, task, stage, check, "Back closed the form and the draft was still there on reopening")
    if not _field(again, field): return _skip(d, task, stage, check, "Back closed the form and it did not reopen")
    return _log(d, task, stage, check, "Back closed the form with no warning and the typed text was lost", True)

def search_empty(d, field, task, stage):
    """A search that matches nothing should say so in words the screen did not already show."""
    name = "search-%s-s%s" % (task, stage)
    if not SEARCHBOX.search(field): return _skip(d, task, stage, "search-empty", "%r is not named as a search box, so nothing was typed" % field)
    before = _enter(d, field, NONSENSE, name)
    if before is None: return _skip(d, task, stage, "search-empty", "no search box labelled %r" % field)
    d.key("ENTER"); time.sleep(1.5)  # for a search that runs on Enter or after a pause
    after = _read(d, name + "-after")
    if NONSENSE not in after: return _skip(d, task, stage, "search-empty", "the search text does not show in the UI tree")
    new = {t for t in ck.texts(after) - ck.texts(before) if NONSENSE not in t and " ".join(t.split()) not in _buttons(after)}
    if new: return _log(d, task, stage, "search-empty", "a search with no match shows: %s" % " ".join("; ".join(sorted(new)).split())[:80])
    return _log(d, task, stage, "search-empty", "after a search for nonsense no new message shows; either there is none, or the search did not run", True)

def main_button(d, label, task, stage):
    """Run after something expanded or an error appeared: is the main button still on the screen? Scrolls to look, taps nothing."""
    name = "main-%s-s%s" % (task, stage)
    if label in _buttons(_read(d, name)): return _log(d, task, stage, "main-button", '"%s" is on the screen' % label)
    w, h, _ = d._size()
    d.swipe(w // 2, h * 7 // 10, w // 2, h * 3 // 10)
    seen = label in _buttons(_read(d, name + "-scrolled"))
    d.swipe(w // 2, h * 3 // 10, w // 2, h * 7 // 10)
    if seen: return _log(d, task, stage, "main-button", '"%s" shows only after scrolling' % label, True)
    return _skip(d, task, stage, "main-button", 'no button named "%s", on the screen or one scroll down' % label)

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
