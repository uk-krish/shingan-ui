#!/usr/bin/env python3
"""Lint a shingan-ui report folder. Exit 0 if clean, 1 with a list of problems."""
import csv, os, re, sys

LABELS = ["Problem", "Who is affected", "Where", "Steps to verify", "Expected", "Actual", "Evidence", "Environment", "Fix idea", "Found by"]
BANNED = ["consider", "ensure", "seamless", "leverage", "robust", "it is important", "what works well", "best practice"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿✅❌]")
HEAD = re.compile(r"^## (G-\d+) · (Blocker|Major|Minor) · (Confirmed|Suspected|Not verified) · (UI|UX|Workflow|Accessibility)\s*$", re.M | re.I)
CSV_HEADER = "id,type,module,severity,confidence,title,where,source_file,evidence,found_by"
STATUS = {"Reviewed", "Partly reviewed", "Sampled", "Not verified", "Not started"}

def cards(text):
    ms = list(HEAD.finditer(text))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        nxt = re.search(r"^## ", text[m.end():end], re.M)
        yield m.group(1), text[m.end(): m.end() + nxt.start() if nxt else end], m.group(3)

def lint(folder):
    problems, ids = [], set()
    files = [os.path.join(folder, f) for f in ("report.md", "coverage.md")]
    files += [os.path.join(folder, "modules", f) for f in sorted(os.listdir(os.path.join(folder, "modules")))] if os.path.isdir(os.path.join(folder, "modules")) else []
    for f in files:
        if not os.path.exists(f):
            problems.append("missing file: " + os.path.relpath(f, folder)); continue
        t = open(f, encoding="utf-8").read(); rel = os.path.relpath(f, folder)
        if EMOJI.search(t): problems.append("%s: emoji found" % rel)
        for w in BANNED:
            if re.search(r"\b" + re.escape(w), t, re.I): problems.append("%s: banned phrase '%s'" % (rel, w))
        for gid, body, conf in cards(t):
            ids.add(gid)
            if conf.lower() == "confirmed" and re.search(r"not (seen|verified|checked) live", body, re.I): problems.append("%s %s: Confirmed but not seen live; a finding with no live replay is Suspected" % (rel, gid))
            if body.strip().startswith("Full card:"): continue
            pos = -1
            for lab in LABELS:
                i = body.find("**%s:**" % lab)
                if i < 0: problems.append("%s %s: missing field '%s'" % (rel, gid, lab)); continue
                if i < pos: problems.append("%s %s: field '%s' out of order" % (rel, gid, lab))
                pos = max(pos, i)
            if "**Steps to verify:**" in body and not re.search(r"^1\. ", body, re.M): problems.append("%s %s: Steps to verify has no numbered step" % (rel, gid))
            if "Start state:" not in body: problems.append("%s %s: no Start state" % (rel, gid))
        if os.path.basename(f) == "coverage.md":
            for line in t.splitlines():
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if line.startswith("|") and len(cells) == 4 and cells[0] not in ("Module", "---") and not set(cells[0]) <= {"-"}:
                    if cells[2] not in STATUS: problems.append("coverage.md: bad status '%s'" % cells[2])
    csvp = os.path.join(folder, "findings.csv")
    if not os.path.exists(csvp): problems.append("missing file: findings.csv")
    else:
        rows = open(csvp, encoding="utf-8").read().splitlines()
        if not rows or rows[0] != CSV_HEADER: problems.append("findings.csv: header must be " + CSV_HEADER)
        for r in csv.DictReader(open(csvp, encoding="utf-8")):
            if r["id"] not in ids: problems.append("findings.csv: %s has no card" % r["id"])
    return problems

if __name__ == "__main__":
    ps = lint(sys.argv[1])
    for p in ps: print(p)
    print("lint: %s" % ("clean" if not ps else "%d problems" % len(ps)))
    sys.exit(1 if ps else 0)
