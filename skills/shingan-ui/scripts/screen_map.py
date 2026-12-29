#!/usr/bin/env python3
"""The screens of an Android app, the modules they belong to, and the plan the user approves. It never taps.
Usage: python3 scripts/screen_map.py see     <shingan-ui folder> "<screen>" [--role Manager] [--serial S]   (the screen now on the phone)
       python3 scripts/screen_map.py link    <folder> "<screen>" "<control>" --to "<screen>" | --skip "<reason>" [--everywhere]
       python3 scripts/screen_map.py module  <folder> "<screen>" "<module>"
       python3 scripts/screen_map.py risk    <folder> "<module>" high|medium|low yes|no     (yes: testing it creates records)
       python3 scripts/screen_map.py plan    <folder>                                       writes modules-plan.md
       python3 scripts/screen_map.py approve <folder> "<module>" ["<module>" ...]           the user's answer, in test order
The user's own module list, if any, is <folder>/modules.txt: one per line, "Name - what it does"."""
import argparse, json, os, re, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import android_checks as ck
from android_device import Device, NotVerified
from android_drive import FINAL
from run_state import atomic_write, load as load_run

RISKS = ("high", "medium", "low")

def _file(folder, name): return os.path.join(folder, name)

def load(folder):
    try:
        with open(_file(folder, "screens.json"), encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return {"screens": {}, "risks": {}, "everywhere": {}}

def _save(folder, m): atomic_write(_file(folder, "screens.json"), json.dumps(m, indent=2))

def approval(folder):
    try:
        with open(_file(folder, "modules.json"), encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return None

def controls(xml):
    """Name of each control that could lead somewhere. Text fields are not one; a control with no name is named by its place."""
    out = []
    for n in ck._clickable(xml):
        if n.get("class", "").endswith("EditText") or n.get("hint"): continue
        t = next((x.get("text") or x.get("content-desc") for x in n.iter("node") if (x.get("text") or x.get("content-desc") or "").strip()), "")
        l, top, r, b = ck._bounds(n)
        name = " ".join(t.split())[:40].strip() or "unnamed at %d,%d" % ((l + r) // 2, (top + b) // 2)
        k, label = 1, name
        while label in out: k += 1; label = "%s (%d)" % (name, k)
        out.append(label)
    return out

def see(d, folder, screen, role=None):
    """Save the screenshot and UI tree of the screen now shown and list its controls. Returns the control names."""
    screen = screen.strip()
    if not screen: raise ValueError("give the screen a name")
    name = "map-" + (re.sub(r"[^\w-]+", "-", screen).strip("-") or "screen")
    d.screenshot(name); path = d.ui_dump(name)
    with open(path, encoding="utf-8") as f: xml = f.read()
    m = load(folder)
    s = m["screens"].setdefault(screen, {"module": "", "roles": [], "controls": {}})
    s["dump"] = os.path.relpath(path, folder)
    if role and role not in s["roles"]: s["roles"].append(role)
    for c in controls(xml):
        if c in s["controls"]: continue
        if c in m["everywhere"]: s["controls"][c] = m["everywhere"][c]
        else: s["controls"][c] = {"skipped": "final button, not pressed"} if FINAL.fullmatch(c) else {}
    why = ck.empty_tree_reason(xml)
    if why: s["no_tree"] = why
    _save(folder, m)
    d.log("map %s: %d controls" % (screen, len(s["controls"])))
    return sorted(s["controls"])

def _screen(m, name):
    if name not in m["screens"]: raise ValueError("no screen %r in the map; record it with `see` first" % name)
    return m["screens"][name]

def link(folder, screen, control, to=None, skip=None, everywhere=False):
    """Say where a control leads, or why it was not opened. --everywhere: the same answer on every screen (bottom tabs)."""
    m = load(folder); s = _screen(m, screen)
    if control not in s["controls"]: raise ValueError("no control %r on %r; it has: %s" % (control, screen, ", ".join(sorted(s["controls"]))))
    if bool((to or "").strip()) == bool((skip or "").strip()): raise ValueError("give either --to <screen> or --skip <reason>")
    res = {"to": to.strip()} if to else {"skipped": skip.strip()}
    s["controls"][control] = res
    if everywhere:
        m["everywhere"][control] = res
        for other in m["screens"].values():
            if other["controls"].get(control) == {}: other["controls"][control] = res
    _save(folder, m)

def module(folder, screen, name):
    m = load(folder); s = _screen(m, screen)
    if not name.strip(): raise ValueError("give the module a name")
    same = next((x["module"] for x in m["screens"].values() if x["module"].lower() == name.strip().lower()), None)
    s["module"] = same or name.strip(); _save(folder, m)

def risk(folder, name, level, writes):
    m = load(folder)
    if level not in RISKS: raise ValueError("risk must be high, medium or low")
    mod = _find(modules(m), name)
    m["risks"][mod] = {"risk": level, "records": bool(writes)}; _save(folder, m)

def modules(m):
    """{module: [screen names]} in the order first seen; a screen with no module is under Other."""
    out = {}
    for n, s in m["screens"].items(): out.setdefault(s["module"] or "Other", []).append(n)
    return out

def _find(names, name):
    hit = next((x for x in names if x.lower() == name.strip().lower()), None)
    if not hit: raise ValueError("no module %r; the map has: %s" % (name, ", ".join(names)))
    return hit

def counts(m):
    """(screens opened, screens known, controls with no result). Known also counts screens a control leads to."""
    known = set(m["screens"]) | {c["to"] for s in m["screens"].values() for c in s["controls"].values() if "to" in c}
    loose = ["%s: %s" % (n, c) for n, s in m["screens"].items() for c, r in sorted(s["controls"].items()) if not r]
    return len(m["screens"]), len(known), loose

def user_list(folder):
    try:
        with open(_file(folder, "modules.txt"), encoding="utf-8") as f: lines = f.read().splitlines()
    except FileNotFoundError: return []
    names = [re.split(r"\s+[-–—]\s+|:", re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", l).strip(), maxsplit=1)[0].strip() for l in lines]
    return [n for n in names if n and not n.startswith("#")]

def plan(folder):
    """Write modules-plan.md, the table the user approves, and return its text."""
    m, mine = load(folder), user_list(folder)
    mods = modules(m); low = {x.lower() for x in mine}
    opened, known, loose = counts(m)
    out = ["# Module plan", "", "Opened %d of %d screens. Controls with no result yet: %d." % (opened, known, len(loose)), "",
           "| Module | Screens | Source | Risk | Roles | Records |", "|---|---|---|---|---|---|"]
    for name, screens in mods.items():
        r = m["risks"].get(name)
        src = "app and your list" if name.lower() in low else "app only"
        roles = sorted({x for s in screens for x in m["screens"][s]["roles"]})
        out.append("| %s | %d | %s | %s | %s | %s |" % (name, len(screens), src, r["risk"].title() if r else "not set",
                   ", ".join(roles) or "one login", ("yes" if r["records"] else "no") if r else "not set"))
    missing = [x for x in mine if x.lower() not in {n.lower() for n in mods}]
    out += ["| %s | 0 | your list only | not set | | |" % x for x in missing]
    out += ["", "## Screens"] + ["- %s: %s" % (name, ", ".join(s)) for name, s in mods.items()]
    if missing: out += ["", "## Questions"] + ["- %s is in your list but no screen was found. Wrong login, no data, or not built?" % x for x in missing]
    skipped = ["- %s: %s (%s)" % (n, c, r["skipped"]) for n, s in m["screens"].items() for c, r in sorted(s["controls"].items()) if "skipped" in r]
    unseen = sorted({r["to"] for s in m["screens"].values() for r in s["controls"].values() if "to" in r} - set(m["screens"]))
    if skipped or unseen or loose:
        out += ["", "## Not opened"] + skipped + ["- %s: named as a target, not recorded" % x for x in unseen] + ["- %s: no result yet" % x for x in loose]
    a = approval(folder)
    if a:
        old = {s for v in a["screens"].values() for s in v}
        changes = ["- new screen: %s" % s for s in m["screens"] if s not in old] + ["- screen gone: %s" % s for s in sorted(old - set(m["screens"]))]
        was = {s: mod for mod, v in a["screens"].items() for s in v}
        changes += ["- moved: %s, from %s to %s" % (n, was[n], s["module"] or "Other") for n, s in m["screens"].items() if n in was and was[n] != (s["module"] or "Other")]
        out += ["", "## Changes since the approved plan"] + (changes or ["- none"])
    text = "\n".join(out) + "\n"
    atomic_write(_file(folder, "modules-plan.md"), text)
    return text

def approve(folder, names):
    """Record what the user said yes to, in the order to test. Only after the user answered."""
    if not load_run(folder).get("attended"): raise ValueError("this run is unattended; a module plan needs the user's own yes")
    if not names: raise ValueError("name the approved modules")
    m = load(folder); mods = modules(m)
    chosen = [_find(mods, n) for n in names]
    unset = [n for n in chosen if n not in m["risks"]]
    if unset: raise ValueError("set the risk first for: " + ", ".join(unset))
    atomic_write(_file(folder, "modules.json"), json.dumps({"approved": chosen, "skipped": [n for n in mods if n not in chosen], "screens": mods}, indent=2))

def main(argv):
    a = argparse.ArgumentParser(usage=__doc__)
    a.add_argument("cmd", choices=("see", "link", "module", "risk", "plan", "approve"))
    a.add_argument("folder"); a.add_argument("rest", nargs="*")
    a.add_argument("--role"); a.add_argument("--serial"); a.add_argument("--to"); a.add_argument("--skip"); a.add_argument("--everywhere", action="store_true")
    x = a.parse_args(argv); r = x.rest
    try:
        if x.cmd == "see" and len(r) == 1:
            out = os.path.join(x.folder, "evidence", "map"); os.makedirs(out, exist_ok=True)
            d = Device.for_run(x.folder, serial=x.serial, out=out); d.connect()
            print("\n".join(see(d, x.folder, r[0], x.role)))
        elif x.cmd == "link" and len(r) == 2: link(x.folder, r[0], r[1], x.to, x.skip, x.everywhere)
        elif x.cmd == "module" and len(r) == 2: module(x.folder, *r)
        elif x.cmd == "risk" and len(r) == 3 and r[2] in ("yes", "no"): risk(x.folder, r[0], r[1], r[2] == "yes")
        elif x.cmd == "plan" and not r: print(plan(x.folder))
        elif x.cmd == "approve": approve(x.folder, r)
        else: raise ValueError("wrong arguments for %s; see the usage in this file" % x.cmd)
    except (NotVerified, ValueError, OSError) as e: print("NOT DONE: %s" % e); return 3
    return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
