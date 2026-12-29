#!/usr/bin/env python3
"""Delete evidence files that no finding cites. Usage: python3 scripts/prune_evidence.py shingan-ui/
Keeps: the screen map (evidence/map), any file named in a .md or .csv of the report, every actions.log, consistency.json and the *-checks-*.json and *-states.json data files the lint reads. Skips links. Run it after the lint is clean."""
import fnmatch, os, re, sys

def prune(folder):
    ev = os.path.join(folder, "evidence")
    if os.path.islink(ev) or not os.path.isdir(ev): return []  # never follow a link out of the report folder
    text = ""
    for root, _, files in os.walk(folder):
        if os.path.relpath(root, folder).split(os.sep)[0] in ("evidence", "previous"): continue
        for f in files:
            if f.endswith((".md", ".csv")): text += open(os.path.join(root, f), encoding="utf-8").read()
    cited = set(re.findall(r"evidence/[\w./-]+", text))
    # a card may name a file by its short name after a full path (`cancel-network.log`)
    names = set(re.findall(r"[\w.-]+\.(?:png|jpe?g|log|json|txt|webm|mp4|xml)\b", text))
    removed = []
    for root, _, files in os.walk(ev):
        for f in files:
            p = os.path.join(root, f); rel = "evidence/" + os.path.relpath(p, ev).replace(os.sep, "/")
            if rel.startswith("evidence/map/") or f == "actions.log" or f == "consistency.json" or fnmatch.fnmatch(f, "*-checks-*.json") or f.endswith(("-states.json", "-axe.json")) \
                    or os.path.islink(p) or rel in cited or f in names: continue  # the lint needs the data files
            os.remove(p); removed.append(rel)
    for root, dirs, files in sorted(os.walk(ev), reverse=True):
        if not os.listdir(root) and root != ev: os.rmdir(root)
    return removed

if __name__ == "__main__":
    r = prune(sys.argv[1]); print("removed %d uncited evidence files" % len(r))
