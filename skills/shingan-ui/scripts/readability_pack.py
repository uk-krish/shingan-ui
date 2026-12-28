#!/usr/bin/env python3
"""Cold-read helper. `readability_pack.py <report folder> [--size N]` prints the cards without their technical tail, in batches,
each with the reader's instructions. `readability_pack.py --check < answers.txt` lists the cards the reader could not follow."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lint_report import HEAD, cards, field

KEEP = ["Problem", "Impact", "Where", "Steps to verify", "Expected", "Actual", "Fix idea", "Done when", "Status"]
PROMPT = """You are a reader who has never seen this app and cannot see its source code. Below are findings from an audit.
For each finding answer in exactly four short lines, using only what the card says:
Feature: what the feature or screen does
Wrong: what is actually wrong
Check: how I would check it myself
Change: what needs to change
If you cannot answer a line from the card alone, write "CAN'T TELL: <what is missing>" on that line. Do not guess. Start each answer with the finding id.
After the last finding write one line: "Conflicts: <ids and what they disagree on>" when two findings say opposite things (one says a thing was not measured, another gives its number), or "Conflicts: none".
"""

def all_cards(folder):
    seen = {}
    mods = [os.path.join(folder, "modules", f) for f in sorted(os.listdir(os.path.join(folder, "modules")))] if os.path.isdir(os.path.join(folder, "modules")) else []
    files = [os.path.join(folder, "report.md"), os.path.join(folder, "leads.md")] + mods
    for f in files:
        if not os.path.exists(f): continue
        t = open(f, encoding="utf-8").read()
        titles = {m.group(1): (m.group(5) or "").strip() for m in HEAD.finditer(t)}
        for gid, body, conf in cards(t):
            if body.strip().startswith("Full card:") and gid in seen: continue
            if gid not in seen or not body.strip().startswith("Full card:"): seen[gid] = (titles.get(gid, ""), body)
    return seen

def render(gid, title, body):
    out = ["### %s · %s" % (gid, title)]
    for lab in KEEP:
        v = field(body, lab)
        if v is not None: out.append("**%s:** %s" % (lab, v))
    return "\n".join(out)

def pack(folder, size=12):
    items = [render(g, t, b) for g, (t, b) in sorted(all_cards(folder).items()) if not b.strip().startswith("Full card:")]
    return [PROMPT + "\n" + "\n\n".join(items[i:i + size]) for i in range(0, len(items), size)]

def answer_problems(answers, ids):
    """The cold reader must answer every card once: no answer, or two answers, means the check did not run."""
    n = {}
    for line in answers.splitlines():
        m = re.match(r"^\s*(?:#+\s*)?\**(G-\d+)\**\b", line)
        if m: n[m.group(1)] = n.get(m.group(1), 0) + 1
    return ["%s: no answer" % g for g in ids if g not in n] + ["%s: %d answers" % (g, c) for g, c in sorted(n.items()) if c > 1]

def flagged(answers):
    out, cur = {}, None
    for line in answers.splitlines():
        m = re.match(r"^\s*(?:#+\s*)?\**(G-\d+)\**\b", line)
        if m: cur = m.group(1)
        if cur and re.search(r"CAN'?T TELL", line, re.I): out.setdefault(cur, []).append(line.strip())
    return out

def conflicts(answers):
    """What the reader wrote after 'Conflicts:', without the 'none' lines (one line per batch)."""
    return [c.strip() for c in re.findall(r"^\W*Conflicts:\W*(\S.*)$", answers, re.M | re.I) if c.strip(" .*").lower() != "none"]

if __name__ == "__main__":
    if "--check" in sys.argv:
        text = sys.stdin.read(); f = flagged(text)
        miss = answer_problems(text, sorted(g for g, (_, b) in all_cards(sys.argv[1]).items() if not b.strip().startswith("Full card:"))) if len(sys.argv) > 2 else []
        for g, ls in f.items(): print(g, "|", " ".join(ls))
        for m in miss: print(m)
        clash = conflicts(text)
        for c in clash: print("conflict:", c)
        print("unclear cards: %d, cards without exactly one answer: %d" % (len(f), len(miss))); sys.exit(1 if f or miss or clash else 0)
    size = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 12
    bs = pack(sys.argv[1], size)
    for i, b in enumerate(bs, 1): print("=== BATCH %d of %d ===\n%s\n" % (i, len(bs), b))
