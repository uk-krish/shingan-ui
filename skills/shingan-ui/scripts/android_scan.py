#!/usr/bin/env python3
"""Scan Android source (XML layouts/drawables, Kotlin/Java Compose) for the bugs in references/android-catalog.json.
Usage: python3 scripts/android_scan.py <project_root> > hits.json
Every hit is Suspected: a code pattern is a reason to look, not proof. build/, .gradle/ and node_modules/ are skipped."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "..", "references", "android-catalog.json")
SKIP = {"build", ".gradle", "node_modules", ".git", ".idea", "generated", "out", "third_party", "vendor", "libs"}

def glob_re(g):
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i): out += "(?:.*/)?"; i += 3
        elif g[i] == "*": out += "[^/]*"; i += 1
        else: out += re.escape(g[i]); i += 1
    return re.compile("^" + out + "$")

def keep(entry, m, text, has_night):
    i = entry["id"]
    if i == "A01" and m.group(0).startswith(".background"):
        before = text[max(0, m.start() - 300):m.start()]
        return ".clip(" not in m.group(0) and ".clip(" not in before[before.rfind("Modifier"):]
    if i == "A02": return "<corners" in text
    if i == "A04": return m.group(1) != m.group(2)
    if i == "A05":
        v = next((g for g in m.groups() if g), None)
        return v is not None and int(v) < 48
    if i == "A09": return not has_night
    return True

def scan(root, catalog_path=None):
    catalog = json.load(open(catalog_path or CATALOG))
    pats = [(e, [glob_re(g) for g in e["globs"]], re.compile(e["pattern"])) for e in catalog if e["pattern"]]
    files, has_night = [], False
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        has_night = has_night or any(x.endswith("-night") or x.startswith("values-night") for x in dirs)
        files += [os.path.join(d, n) for n in names if n.endswith((".xml", ".kt", ".java"))]
    hits, seen = [], set()
    for f in sorted(files):
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        text = open(f, encoding="utf-8", errors="replace").read()
        for e, globs, rx in pats:
            if not any(g.match(rel) for g in globs): continue
            for m in rx.finditer(text):
                if not keep(e, m, text, has_night): continue
                line = text.count("\n", 0, m.start()) + 1
                if (e["id"], f, line) in seen: continue
                seen.add((e["id"], f, line))
                hits.append(dict(id=e["id"], name=e["name"], file=f, line=line, snippet=m.group(0).strip().splitlines()[0][:120],
                                 severity=e["severity"], type=e["type"], confidence="Suspected"))
    return hits

if __name__ == "__main__":
    json.dump(scan(sys.argv[1]), sys.stdout, indent=1)
