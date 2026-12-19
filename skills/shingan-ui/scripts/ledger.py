#!/usr/bin/env python3
"""Data added by a run: <folder>/created-records.md, one row per record, written the moment it is created.
Usage:
  ledger.py add <folder> <task> <stage> <what> <where it shows> <how to remove>   prints the id (D-01, ...)
  ledger.py deleted <folder> <id>                                                 the run removed it with the app's own Delete"""
import os, re, sys
import run_state

COLS = ["ID", "Task", "Stage", "What", "Where it shows", "Tag", "How to remove", "Deleted by run"]
HEADER = "# Data added\n\n| " + " | ".join(COLS) + " |\n|" + "---|" * len(COLS) + "\n"

def _path(folder): return os.path.join(folder, "created-records.md")

def _cell(v): return str(v).replace("|", "\\|")

def rows(folder):
    if not os.path.exists(_path(folder)): return []
    with open(_path(folder), encoding="utf-8") as f: lines = f.read().splitlines()
    out = []
    for line in lines:
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if line.startswith("| D-") and len(cells) == len(COLS): out.append(dict(zip(COLS, cells)))
    return out

def _write(folder, rs):
    with open(_path(folder), "w", encoding="utf-8") as f:
        f.write(HEADER + "".join("| " + " | ".join(_cell(r[c]) for c in COLS) + " |\n" for r in rs))

def add(folder, task, stage, what, where, remove):
    rs = rows(folder)
    rid = "D-%02d" % (len(rs) + 1)
    rs.append(dict(zip(COLS, [rid, task, stage, what, where, run_state.load(folder)["tag"], remove, "no"])))
    _write(folder, rs); return rid

def mark_deleted(folder, rid):
    rs = rows(folder)
    hit = [r for r in rs if r["ID"] == rid]
    if not hit: raise KeyError(rid)
    hit[0]["Deleted by run"] = "yes (app Delete)"; _write(folder, rs)

if __name__ == "__main__":
    cmd, folder, *rest = sys.argv[1:]
    if cmd == "add": print(add(folder, *rest[:5]))
    elif cmd == "deleted": mark_deleted(folder, rest[0])
    else: sys.exit("unknown command: " + cmd)
