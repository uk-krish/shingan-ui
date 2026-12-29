#!/usr/bin/env python3
"""Run again the scripted check behind each earlier finding. Usage: python3 scripts/replay.py <shingan-ui folder>
Reads previous-findings.csv for `drive <check> T-NN sN` findings and drive-commands.jsonl for how the check was run.
Prints `G-NNN | Fixed`, `Still open` or `Not replayed: <reason>`. Findings from other passes are left to the agent."""
import csv, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drive_checks, probe_page

def replay(folder):
    prev, kept = os.path.join(folder, "previous-findings.csv"), os.path.join(folder, "drive-commands.jsonl")
    if not os.path.exists(prev): return []
    calls = {}
    if os.path.exists(kept):
        with open(kept, encoding="utf-8") as f:
            for c in map(json.loads, filter(str.strip, f)): calls[(c["task"], c["stage"])] = c  # the last call wins
    with open(prev, encoding="utf-8") as f: rows = list(csv.DictReader(f))
    ran, out = {}, []
    for row in rows:
        m = re.search(r"drive ([a-z-]+) (T-\d+) s(\d+)", row.get("found_by", ""))
        if not m or m.group(1) in ("browser-back", "search-empty", "main-button"): continue  # Android: the agent replays these by hand
        check, key = m.group(1), (m.group(2), m.group(3))
        call = calls.get(key)
        if not call: out.append((row["id"], "Not replayed: no kept drive_checks call for %s s%s" % key)); continue
        where = os.path.join(folder, call["out"])
        if call["state"] and not os.path.exists(call["state"]):
            out.append((row["id"], "Not replayed: the saved session %s is gone; run login.py again" % call["state"])); continue
        if key not in ran: ran[key] = drive_checks.run(call["url"], where, key[0], key[1], call["state"], call["form"], prefix="replay ")
        got = (ran[key] or {}).get(check)
        if not got or "skipped" in got:
            out.append((row["id"], "Not replayed: %s" % (got["skipped"] if got else "the check could not run, see actions.log"))); continue
        res = "Still open" if got["problem"] else "Fixed"
        probe_page.log_action(where, "replay %s -> %s (scripted %s)" % (row["id"], res, check)); out.append((row["id"], res))
    return out

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    for gid, res in replay(sys.argv[1]) or [("-", "no scripted findings to replay")]: print("%s | %s" % (gid, res))
