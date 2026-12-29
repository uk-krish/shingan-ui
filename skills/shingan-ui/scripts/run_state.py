#!/usr/bin/env python3
"""Run file for a shingan-ui drive: <folder>/run.json.
Usage:
  run_state.py init <folder> <local|staging> <scope> <yes|no> <url>   prints the run id (an unfinished run is resumed only for the same host, scope and site)
  run_state.py answer <folder> <key> <yes|no>                   a check-screen answer; key is disposable, shared, notify or allow_records
  run_state.py time <folder> <seconds>                          time one stage took
  run_state.py estimate <folder> <stages_left>                  prints "about X–Y minutes"
  run_state.py end <folder> <finished|interrupted|narrowed>"""
import re, json, math, os, shutil, sys
from datetime import datetime
from urllib.parse import urlparse

HOSTS, ENDS = ("local", "staging"), ("finished", "interrupted", "narrowed")
ANSWERS = ("disposable", "shared", "notify", "allow_records", "backend_confirmed", "big_text", "responsive_only")  # big_text: the user asked for a 200% zoom or text-size run. backend_confirmed: Android only, the user said the installed build uses a staging or test backend

def origin(url):
    """scheme://host:port in lower case, default port filled in; None for no URL. A path or trailing slash never counts."""
    if not url: return None
    if url.startswith("android:"): return url.strip().lower()  # an Android app has a package id, not a URL
    u = urlparse(url); port = u.port or {"http": 80, "https": 443}.get(u.scheme)
    return "%s://%s:%s" % (u.scheme, (u.hostname or "").lower(), port)

def _path(folder): return os.path.join(folder, "run.json")

def load(folder):
    with open(_path(folder), encoding="utf-8") as f: return json.load(f)

def atomic_write(path, text):
    """Write then rename, so a crash never leaves a half-written file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: f.write(text)
    os.replace(tmp, path)

def _save(folder, run): atomic_write(_path(folder), json.dumps(run, indent=2))

def set_tag(folder, tag):
    """The user's own word for marking test records, in place of SHINGAN-TEST-<run id>."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{5,39}", tag): raise ValueError("tag: 6 to 40 letters, digits, - or _")
    run = load(folder); run["tag"] = tag; _save(folder, run)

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
    rid = base = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    old = load(folder)["run_id"] if os.path.exists(_path(folder)) else None
    n = 1
    while rid == old or os.path.exists(os.path.join(folder, "history", rid)):  # two runs in one second still get two ids
        n += 1; rid = "%s-%d" % (base, n)
    if old:  # keep the finished run's own files; the next run must not overwrite them
        h = os.path.join(folder, "history", old); os.makedirs(h, exist_ok=True)
        for f in ("run.json", "findings.csv", "created-records.md", "report.md"):
            if os.path.exists(os.path.join(folder, f)): shutil.copyfile(os.path.join(folder, f), os.path.join(h, f))
    if os.path.exists(os.path.join(folder, "findings.csv")):  # a new run replays every finding the last one made
        shutil.copyfile(os.path.join(folder, "findings.csv"), os.path.join(folder, "previous-findings.csv"))
        import rounds; rounds.carry_over(folder)  # and every earlier finding that is still open
    _save(folder, {"run_id": rid, "tag": "SHINGAN-TEST-" + rid, "scope": scope, "host": host, "site": site, "attended": bool(attended),
                   "answers": {}, "timings": [], "ended": "in progress"})
    return rid

def answer(folder, key, value):
    if key not in ANSWERS or value not in ("yes", "no"): raise ValueError("answer must be one of %s with yes or no" % ", ".join(ANSWERS))
    run = load(folder); run["answers"][key] = value; _save(folder, run)

def add_timing(folder, seconds):
    t = float(seconds)
    if not (math.isfinite(t) and t > 0): raise ValueError("seconds must be a number above 0")
    run = load(folder); run["timings"].append(t); _save(folder, run)

def end(folder, how):
    if how not in ENDS: raise ValueError("end must be one of: " + ", ".join(ENDS))
    run = load(folder)
    if run["ended"] in ("finished", "narrowed"): raise ValueError("run %s is already %s" % (run["run_id"], run["ended"]))
    run["ended"] = how; _save(folder, run)

def estimate(stages_left, timings):
    n = stages_left
    if n <= 0: return (0, 0)
    if not timings: return (math.ceil(1.5 * n), math.ceil(4 * n))  # first guess: 1.5 to 4 minutes a stage
    m = sum(timings) / len(timings)
    return (max(1, round(0.8 * m * n / 60)), max(1, math.ceil(1.5 * m * n / 60)))

if __name__ == "__main__":
    cmd, folder, *rest = sys.argv[1:]
    if cmd == "init":
        if rest[2] not in ("yes", "no"): sys.exit("attended must be yes or no")
        try: print(init(folder, rest[0], rest[1], rest[2] == "yes", rest[3] if len(rest) > 3 else None))
        except ValueError as e: sys.exit(str(e))
    elif cmd == "tag":
        try: set_tag(folder, rest[0])
        except ValueError as e: sys.exit(str(e))
    elif cmd == "answer":
        try: answer(folder, rest[0], rest[1])
        except ValueError as e: sys.exit(str(e))
    elif cmd == "time":
        try: add_timing(folder, rest[0])
        except ValueError as e: sys.exit(str(e))
    elif cmd == "estimate": print("about %d–%d minutes" % estimate(int(rest[0]), load(folder)["timings"]))
    elif cmd == "end":
        try: end(folder, rest[0])
        except ValueError as e: sys.exit(str(e))
    else: sys.exit("unknown command: " + cmd)
