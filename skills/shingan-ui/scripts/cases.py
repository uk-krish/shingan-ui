#!/usr/bin/env python3
"""Write test-cases.md: one row per Driven stage and check, with the result read from actions.log.
Run after the lint is clean:  python3 cases.py shingan-ui
Ran / Skipped (with its reason) / Not run. It reads the log; it never runs anything."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I hides this folder
import lint_report as L

def _cell(s): return str(s).replace("|", "\\|").replace("\n", " ")

def _line(log, tid, num, aliases, skipped):
    for a in aliases:
        pat = (r"(?<![\w-])%s s%s skipped %s: (.+)" if skipped else r"(?<![\w-])%s s%s %s\b(?! skipped)(?:\s*->\s*(.*))?") % (re.escape(tid), num, re.escape(a))
        m = re.search(pat, log)
        if m: return (m.group(1) or "").strip()
    return None

def build(folder):
    wf = L._read(os.path.join(folder, "workflows.md")) or ""
    rep = L._read(os.path.join(folder, "report.md")) or ""
    depth = (re.search(r"^Run: .*· (Basic|Deep Drill|Deep)\s*$", rep, re.M) or [None, "Deep"])[1]
    names = L.BASIC_CHECKS if depth == "Basic" else list(L.CHECKS)
    log, rows = L._logs(folder), []
    heads = {m.group(1): m.group(1) + " " + m.group(2) for m in (L.TASK_HEAD.match(l) for l in wf.splitlines()) if m}
    for tid, stages in L._tasks(wf):
        for cell, status in stages:
            num = re.match(r"(\d+)\b", cell)
            if status != "Driven" or not num: continue
            for c in names:
                al = L.CHECKS[c]
                why = _line(log, tid, num.group(1), al + [c], True)
                if why is not None: res, detail = "Skipped", why
                else:
                    seen = _line(log, tid, num.group(1), al, False)
                    res, detail = ("Ran", seen) if seen is not None else ("Not run", "")
                rows.append({"case": "TC-%s-s%s-%s" % (tid.replace("-", ""), num.group(1), c), "task": heads.get(tid, tid), "stage": cell, "check": c, "result": res, "detail": detail[:160]})
    return rows

def write(folder):
    rows = build(folder); n = lambda r: sum(1 for x in rows if x["result"] == r)
    out = ["# Test cases", "", "One row per Driven stage and check, read from `actions.log`. A row is a case that was run, skipped with a reason, or not run.", "",
           "Ran: %d · Skipped: %d · Not run: %d" % (n("Ran"), n("Skipped"), n("Not run")), "",
           "| Case | Task | Stage | Check | Result | What happened |", "|---|---|---|---|---|---|"]
    out += ["| %s |" % " | ".join(_cell(r[k]) for k in ("case", "task", "stage", "check", "result", "detail")) for r in rows]
    open(os.path.join(folder, "test-cases.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    return rows

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("usage: cases.py <report folder>")
    r = write(sys.argv[1]); print("test-cases.md: %d cases" % len(r))
