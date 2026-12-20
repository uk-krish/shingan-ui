#!/usr/bin/env python3
"""Data added by a run: <folder>/created-records.md, one row per record, written the moment it is created.
Usage:
  ledger.py add <folder> <task> <stage> <what> <where it shows> <how to remove>   prints the id (D-01, ...)
  ledger.py pending <folder> <task> <stage> <what> <where it shows> <how to remove>   same, written BEFORE the final button is pressed
  ledger.py created <folder> <id>                                                 the press worked; the record now exists
  ledger.py deleted <folder> <id>                                                 the run removed it with the app's own Delete
`what` must contain the run tag, so the record in the app is visibly ours."""
import os, re, sys
import run_state

COLS = ["ID", "Task", "Stage", "What", "Where it shows", "Tag", "How to remove", "Deleted by run", "State"]
HEADER = "# Data added\n\n| " + " | ".join(COLS) + " |\n|" + "---|" * len(COLS) + "\n"

def _path(folder): return os.path.join(folder, "created-records.md")

def _cell(v): return " ".join(str(v).replace("|", "\\|").split())  # one line per record

def rows(folder):
    if not os.path.exists(_path(folder)): return []
    with open(_path(folder), encoding="utf-8") as f: lines = f.read().splitlines()
    out = []
    for line in lines:
        if line.startswith("| D-") and len(re.split(r"(?<!\\)\|", line.strip().strip("|"))) not in (len(COLS) - 1, len(COLS)):
            raise ValueError("created-records.md has a row that does not fit the table: " + line[:60])
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if line.startswith("| D-") and len(cells) == len(COLS) - 1: cells.append("created")  # a file written before 2.7.1 has no State column
        if line.startswith("| D-") and len(cells) == len(COLS): out.append(dict(zip(COLS, cells)))
    return out

def _write(folder, rs):
    run_state.atomic_write(_path(folder), HEADER + "".join("| " + " | ".join(_cell(r[c]) for c in COLS) + " |\n" for r in rs))

def add(folder, task, stage, what, where, remove, state="created"):
    rs, tag = rows(folder), run_state.load(folder)["tag"]
    if tag not in what: raise ValueError("what must contain the run tag %s" % tag)
    rid = "D-%02d" % (max([int(r["ID"][2:]) for r in rs], default=0) + 1)
    rs.append(dict(zip(COLS, [rid, task, stage, what, where, tag, remove, "no", state])))
    _write(folder, rs); return rid

def pending(folder, task, stage, what, where, remove): return add(folder, task, stage, what, where, remove, "pending")

def created(folder, rid):
    rs = rows(folder); hit = [r for r in rs if r["ID"] == rid]
    if not hit: raise KeyError(rid)
    hit[0]["State"] = "created"; _write(folder, rs)

def mark_deleted(folder, rid):
    rs = rows(folder)
    hit = [r for r in rs if r["ID"] == rid]
    if not hit: raise KeyError(rid)
    hit[0]["Deleted by run"] = "yes (app Delete)"; _write(folder, rs)

if __name__ == "__main__":
    cmd, folder, *rest = sys.argv[1:]
    if cmd == "add": print(add(folder, *rest[:5]))
    elif cmd == "pending": print(pending(folder, *rest[:5]))
    elif cmd == "created": created(folder, rest[0])
    elif cmd == "deleted": mark_deleted(folder, rest[0])
    else: sys.exit("unknown command: " + cmd)
