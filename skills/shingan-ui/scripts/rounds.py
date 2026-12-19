#!/usr/bin/env python3
"""Keep a ledger of findings across runs: <folder>/findings-ledger.csv, one row per finding per round.
Usage: rounds.py update <folder>   reads findings.csv and run.json, adds this run as the next round (once per run),
prints the round number, a rough count of bugs left, a stop rule and a hint for the next round."""
import csv, math, os, sys

HEAD = ["round", "run_id", "id", "title"]

def _read(path):
    if not os.path.exists(path): return []
    with open(path, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))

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
        rows += [{"round": str(n), "run_id": run_id or "", "id": f["id"], "title": f["title"]} for f in _read(os.path.join(folder, "findings.csv"))]
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, HEAD); w.writeheader(); w.writerows(rows)
    return summary(rows)

def summary(rows):
    by = {}
    for r in rows: by.setdefault(int(r["round"]), set()).add(r["id"])
    n = max(by) if by else 0
    seen = set().union(*[v for k, v in by.items() if k < n]) if n else set()
    new = by.get(n, set()) - seen
    total = len(set().union(*by.values())) if by else 0
    left = None
    if n >= 2:  # Lincoln index on the last two rounds; a floor, because both rounds find the easy bugs first
        a, b = by.get(n - 1, set()), by[n]; m = len(a & b)
        if m: left = max(0, math.ceil(len(a) * len(b) / m - total))
    quiet = n >= 2 and not new and not (by.get(n - 1, set()) - set().union(*[v for k, v in by.items() if k < n - 1]))
    stop = n >= 2 and quiet
    if stop: hint = "stop; two rounds in a row found nothing new"
    elif new: hint = "run again; this round found %d new" % len(new)
    else: hint = "run once more; if it finds nothing new, stop"
    return {"round": n, "found": len(by.get(n, ())), "new": len(new), "total": total, "left": left, "stop": stop, "next": hint}

def lines(s):
    left = "not enough overlap between rounds to guess" if s["left"] is None else "about %d more (a floor; the real number is likely higher)" % s["left"]
    return ["Round %d" % s["round"], "Found this round: %d, new: %d, known in all rounds: %d" % (s["found"], s["new"], s["total"]),
            "Bugs left: " + left, "Stop rule: " + ("met" if s["stop"] else "not met"), "Next round: " + s["next"]]

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "update": sys.exit("usage: rounds.py update <folder>")
    print("\n".join(lines(update(sys.argv[2]))))
