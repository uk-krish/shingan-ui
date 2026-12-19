#!/usr/bin/env python3
"""Run file for a shingan-ui drive: <folder>/run.json.
Usage:
  run_state.py init <folder> <local|staging> <scope> <yes|no>   prints the run id (an unfinished run is resumed)
  run_state.py answer <folder> <key> <value>                    a check-screen answer (disposable, shared, notify, allow_records)
  run_state.py time <folder> <seconds>                          time one stage took
  run_state.py estimate <folder> <stages_left>                  prints "about X–Y minutes"
  run_state.py end <folder> <finished|interrupted|narrowed>"""
import json, math, os, shutil, sys
from datetime import datetime

HOSTS, ENDS = ("local", "staging"), ("finished", "interrupted", "narrowed")

def _path(folder): return os.path.join(folder, "run.json")

def load(folder):
    with open(_path(folder), encoding="utf-8") as f: return json.load(f)

def _save(folder, run):
    os.makedirs(folder, exist_ok=True)
    with open(_path(folder), "w", encoding="utf-8") as f: json.dump(run, f, indent=2)

def init(folder, host, scope, attended, now=None):
    if host not in HOSTS: raise ValueError("host must be local or staging")
    if os.path.exists(_path(folder)):
        run = load(folder)
        if run.get("ended") != "finished":
            if (run.get("host"), run.get("scope")) != (host, scope):
                raise ValueError("unfinished run %s on %s (scope %s); continue it or end it first" % (run.get("run_id"), run.get("host"), run.get("scope")))
            return run["run_id"]
    rid = (now or datetime.now()).strftime("%Y%m%d-%H%M")
    if os.path.exists(os.path.join(folder, "findings.csv")):  # a new run replays every finding the last one made
        shutil.copyfile(os.path.join(folder, "findings.csv"), os.path.join(folder, "previous-findings.csv"))
    _save(folder, {"run_id": rid, "tag": "SHINGAN-TEST-" + rid, "scope": scope, "host": host, "attended": bool(attended),
                   "answers": {}, "timings": [], "ended": "in progress"})
    return rid

def answer(folder, key, value):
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
        try: print(init(folder, rest[0], rest[1], rest[2] == "yes"))
        except ValueError as e: sys.exit(str(e))
    elif cmd == "answer": answer(folder, rest[0], rest[1])
    elif cmd == "time": add_timing(folder, rest[0])
    elif cmd == "estimate": print("about %d–%d minutes" % estimate(int(rest[0]), load(folder)["timings"]))
    elif cmd == "end": end(folder, rest[0])
    else: sys.exit("unknown command: " + cmd)
