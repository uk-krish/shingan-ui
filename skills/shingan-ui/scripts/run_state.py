#!/usr/bin/env python3
"""Run file for a shingan-ui drive: <folder>/run.json.
Usage:
  run_state.py init <folder> <local|staging> <scope> <yes|no> <url>   prints the run id (an unfinished run is resumed only for the same host, scope and site)
  run_state.py answer <folder> <key> <yes|no>                   a check-screen answer; key is disposable, shared, notify or allow_records
  run_state.py time <folder> <seconds>                          time one stage took
  run_state.py estimate <folder> <stages_left>                  prints "about X–Y minutes"
  run_state.py end <folder> <finished|interrupted|narrowed>"""
import json, math, os, shutil, sys
from datetime import datetime
from urllib.parse import urlparse

HOSTS, ENDS = ("local", "staging"), ("finished", "interrupted", "narrowed")
ANSWERS = ("disposable", "shared", "notify", "allow_records")

def origin(url):
    """scheme://host:port in lower case, default port filled in; None for no URL. A path or trailing slash never counts."""
    if not url: return None
    u = urlparse(url); port = u.port or {"http": 80, "https": 443}.get(u.scheme)
    return "%s://%s:%s" % (u.scheme, (u.hostname or "").lower(), port)

def _path(folder): return os.path.join(folder, "run.json")

def load(folder):
    with open(_path(folder), encoding="utf-8") as f: return json.load(f)

def _save(folder, run):
    os.makedirs(folder, exist_ok=True)
    tmp = _path(folder) + ".tmp"  # write then rename, so a crash never leaves a half-written run.json
    with open(tmp, "w", encoding="utf-8") as f: json.dump(run, f, indent=2)
    os.replace(tmp, _path(folder))

def init(folder, host, scope, attended, site=None, now=None):
    if host not in HOSTS: raise ValueError("host must be local or staging")
    if os.path.exists(_path(folder)):
        run = load(folder)
        if run.get("ended") not in ("finished", "narrowed"):  # a narrowed run is over
            if "site" not in run and site:
                raise ValueError("unfinished run %s has no site in run.json; ask the user to continue it or end it first" % run.get("run_id"))
            if (run.get("host"), run.get("scope"), origin(run.get("site"))) != (host, scope, origin(site)):
                raise ValueError("unfinished run %s on %s (scope %s, site %s); continue it or end it first" % (run.get("run_id"), run.get("host"), run.get("scope"), run.get("site")))
            return run["run_id"]
    rid = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    if os.path.exists(os.path.join(folder, "findings.csv")):  # a new run replays every finding the last one made
        shutil.copyfile(os.path.join(folder, "findings.csv"), os.path.join(folder, "previous-findings.csv"))
    _save(folder, {"run_id": rid, "tag": "SHINGAN-TEST-" + rid, "scope": scope, "host": host, "site": site, "attended": bool(attended),
                   "answers": {}, "timings": [], "ended": "in progress"})
    return rid

def answer(folder, key, value):
    if key not in ANSWERS or value not in ("yes", "no"): raise ValueError("answer must be one of %s with yes or no" % ", ".join(ANSWERS))
    run = load(folder); run["answers"][key] = value; _save(folder, run)

def add_timing(folder, seconds):
    run = load(folder); run["timings"].append(float(seconds)); _save(folder, run)

def end(folder, how):
    if how not in ENDS: raise ValueError("end must be one of: " + ", ".join(ENDS))
    run = load(folder); run["ended"] = how; _save(folder, run)

def estimate(stages_left, timings):
    n = stages_left
    if n <= 0: return (0, 0)
    if not timings: return (math.ceil(1.5 * n), math.ceil(4 * n))  # first guess: 1.5 to 4 minutes a stage
    m = sum(timings) / len(timings)
    return (max(1, round(0.8 * m * n / 60)), max(1, math.ceil(1.5 * m * n / 60)))

if __name__ == "__main__":
    cmd, folder, *rest = sys.argv[1:]
    if cmd == "init":
        try: print(init(folder, rest[0], rest[1], rest[2] == "yes", rest[3] if len(rest) > 3 else None))
        except ValueError as e: sys.exit(str(e))
    elif cmd == "answer":
        try: answer(folder, rest[0], rest[1])
        except ValueError as e: sys.exit(str(e))
    elif cmd == "time": add_timing(folder, rest[0])
    elif cmd == "estimate": print("about %d–%d minutes" % estimate(int(rest[0]), load(folder)["timings"]))
    elif cmd == "end": end(folder, rest[0])
    else: sys.exit("unknown command: " + cmd)
