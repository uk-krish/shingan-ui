#!/usr/bin/env python3
"""Keep a ledger of findings across runs: <folder>/findings-ledger.csv, one row per finding per round.
Usage: rounds.py update <folder>   reads findings.csv and run.json, adds this run as the next round (once per run),
prints the round number, the new count, the stop rule and a hint for the next round."""
import csv, os, re, sys

HEAD = ["round", "run_id", "id", "title", "kind", "status"]  # kind: full or focused (a Charter replay); status: found or fixed
FIXED_ROW = re.compile(r"^\|\s*(G-\d+)\s*\|\s*([^|]*?)\s*\|\s*Fixed\s*\|\s*$", re.M)

def _read(path):
    if not os.path.exists(path): return []
    with open(path, encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    for r in rows: r["kind"] = r.get("kind") or "full"; r["status"] = r.get("status") or "found"  # a ledger from before 2.8.2 has neither
    return rows

def _run_id(folder):
    import run_state
    try: return run_state.load(folder)["run_id"]
    except (OSError, KeyError, ValueError): return None

def update(folder):
    path = os.path.join(folder, "findings-ledger.csv")
    rows, run_id = _read(path), _run_id(folder)
    done = next((r["round"] for r in rows if run_id and r["run_id"] == run_id), None)
    if done is None:  # a second call for the same run adds nothing
        n = 1 + max([int(r["round"]) for r in rows] or [0])
        rp = os.path.join(folder, "report.md")
        text = open(rp, encoding="utf-8").read() if os.path.exists(rp) else ""
        kind = "focused" if re.search(r"^Charter: \S", text, re.M) else "full"
        base = {"round": str(n), "run_id": run_id or "", "kind": kind}
        rows += [dict(base, id=f["id"], title=f["title"], status="found") for f in _read(os.path.join(folder, "findings.csv"))]
        earlier = text.split("## Earlier findings", 1)[1] if "## Earlier findings" in text else ""
        rows += [dict(base, id=m.group(1), title=m.group(2), status="fixed") for m in FIXED_ROW.finditer(earlier)]
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, HEAD); w.writeheader(); w.writerows(rows)
    return summary(rows)

def summary(rows):
    by, kind = {}, {}
    for r in rows:
        k = int(r["round"]); kind[k] = r["kind"]
        if r["status"] != "fixed": by.setdefault(k, set()).add(r["id"])
    n = max(kind) if kind else 0
    new_in = lambda k: by.get(k, set()) - set().union(*[v for j, v in by.items() if j < k])
    new = new_in(n)
    total = len(set().union(*by.values())) if by else 0
    full = sorted(k for k in kind if kind[k] == "full")
    stop = len(full) >= 2 and not new_in(full[-1]) and not new_in(full[-2])  # a replay cannot find new bugs, so only full rounds count
    if stop: hint = "stop; two rounds in a row found nothing new"
    elif kind.get(n) == "focused": hint = "this was a focused replay (Charter) and cannot find new bugs; run a full round with no Charter to continue"
    elif new: hint = "run again; this round found %d new" % len(new)
    else: hint = "run once more; if it finds nothing new, stop"
    return {"round": n, "found": len(by.get(n, ())), "new": len(new), "total": total, "stop": stop, "next": hint}

def carry_over(folder):
    """previous-findings.csv lists the last round's findings; add every earlier finding that is still open (never Fixed), so a narrowed round cannot lose one."""
    prev, led = os.path.join(folder, "previous-findings.csv"), _read(os.path.join(folder, "findings-ledger.csv"))
    if not led or not os.path.exists(prev): return
    rows = _read(prev); have = {r["id"] for r in rows}; last = {}
    for r in led: last[r["id"]] = r  # the latest row of an id wins
    top = max(int(r["round"]) for r in led); nfixed = {}
    for r in led:
        if r["status"] == "fixed": nfixed[r["id"]] = nfixed.get(r["id"], 0) + 1
    # still open, or fixed in the round that just ended (replayed once more, so a Regressed result is possible)
    add = [r for r in last.values() if r["id"] not in have and (r["status"] != "fixed" or (int(r["round"]) == top and nfixed[r["id"]] == 1))]
    if not add: return
    with open(prev, encoding="utf-8", newline="") as f: cols = csv.DictReader(f).fieldnames
    with open(prev, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, restval="", extrasaction="ignore"); w.writeheader()
        w.writerows([{k: r[k] for k in cols if k in r and k not in ("kind", "status")} for r in rows] + [{"id": r["id"], "title": r["title"]} for r in add])

def lines(s):
    return ["Round %d" % s["round"], "Found this round: %d, new: %d, known in all rounds: %d" % (s["found"], s["new"], s["total"]),
            "Stop rule: " + ("met" if s["stop"] else "not met"), "Next round: " + s["next"]]

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "update": sys.exit("usage: rounds.py update <folder>")
    print("\n".join(lines(update(sys.argv[2]))))
