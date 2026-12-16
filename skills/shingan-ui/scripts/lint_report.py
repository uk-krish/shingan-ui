#!/usr/bin/env python3
"""Lint a shingan-ui report folder. Exit 0 if clean, 1 with a list of problems."""
import csv, os, re, sys

LABELS = ["Problem", "Impact", "Where", "Steps to verify", "Expected", "Actual", "Fix idea", "Done when", "Status", "Evidence", "Source", "Environment", "Found by"]
READER_FIELDS = ["Problem", "Impact", "Steps to verify", "Expected", "Actual", "Fix idea", "Done when"]
# Status text allowed for each confidence
STATUS_FOR = {"Seen running in the app": {"confirmed"}, "From source only": {"confirmed", "suspected"}, "Seen running once": {"suspected"}, "Needs investigation": {"suspected", "not verified"}, "Not checked": {"not verified"}}
FILE = re.compile(r"\b[\w/-]+\.(?:tsx?|jsx?|vue|svelte|kt|java|dart|swift|xml|py|rb|php|s?css|json|ya?ml|gradle)\b")
CALL = re.compile(r"\b\w+\.\w+\(|\b\w+\(\)|\b[a-z]+[A-Z]\w*\(")
CAMEL = re.compile(r"\b[a-z]+(?:[A-Z][a-z0-9]*)+\b")
SNAKE = re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b")
TAG = re.compile(r"</?[a-z][\w-]*[ >/]")
BRANDS = {"iPhone", "iPad", "iOS", "iPadOS", "macOS", "iCloud", "iMessage", "eBay", "tvOS", "watchOS"}
TRACE = re.compile(r"\b(trace|grep|source code|cited source|open the (?:cited )?(?:source|file)|read the (?:code|source))\b", re.I)
BANNED = ["consider", "ensure", "seamless", "leverage", "robust", "it is important", "what works well", "best practice"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿✅❌]")
HEAD = re.compile(r"^## (G-\d+) · (Blocker|Major|Minor) · (Confirmed|Suspected|Not verified) · (UI|UX|Workflow|Accessibility)(?: · (.*?))?\s*$", re.M | re.I)
CSV_HEADER = "id,type,module,severity,confidence,title,where,source_file,evidence,found_by"
STATUS = {"Reviewed", "Partly reviewed", "Sampled", "Not verified", "Not started"}

def cards(text):
    ms = list(HEAD.finditer(text))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        nxt = re.search(r"^## ", text[m.end():end], re.M)
        yield m.group(1), text[m.end(): m.end() + nxt.start() if nxt else end], m.group(3)

def field(body, label):
    m = re.search(r"^\*\*%s:\*\*(.*?)(?=^\*\*[A-Z][A-Za-z ]*:\*\*|\Z)" % re.escape(label), body, re.M | re.S)
    return m.group(1).strip() if m else None

def words(t): return len(t.split())

def code_in(text):
    plain = re.sub(r'"[^"\n]*"|\u201c[^\u201d\n]*\u201d', " ", text)
    for rx in (FILE, CALL, TAG, SNAKE):
        m = rx.search(plain)
        if m: return m.group(0)
    for m in CAMEL.finditer(plain):
        if m.group(0) not in BRANDS: return m.group(0)
    return None

def reader_problems(where, gid, title, body, conf):
    out = []
    if not title: out.append("%s %s: no title in the heading" % (where, gid))
    else:
        if not 4 <= words(title) <= 20: out.append("%s %s: title must be 4 to 20 words, it has %d" % (where, gid, words(title)))
        c = code_in(title)
        if c: out.append("%s %s: code or file name in the title ('%s'); name what the user sees" % (where, gid, c))
    for lab in READER_FIELDS:
        t = field(body, lab)
        if t is None: continue
        c = code_in(t)
        if c: out.append("%s %s: code or file name in %s ('%s'); move it to Source" % (where, gid, lab, c))
        for sent in re.split(r"(?<=[.!?])\s+|\n", t):
            if words(sent) > 35: out.append("%s %s: a sentence in %s has %d words; split it (35 at most)" % (where, gid, lab, words(sent))); break
    steps = field(body, "Steps to verify")
    if steps and TRACE.search(steps): out.append("%s %s: Steps to verify points at the source; user steps go here, source goes in Source" % (where, gid))
    for lab, n in (("Impact", 5), ("Done when", 3)):
        t = field(body, lab)
        if t is not None and words(t) < n: out.append("%s %s: %s is too short to say anything (%d words)" % (where, gid, lab, words(t)))
    st = field(body, "Status")
    if st is not None:
        key = next((k for k in STATUS_FOR if st.startswith(k)), None)
        if not key: out.append("%s %s: Status must start with one of: %s" % (where, gid, "; ".join(STATUS_FOR)))
        elif conf.lower() not in STATUS_FOR[key]: out.append("%s %s: Status '%s' does not fit confidence %s" % (where, gid, key, conf))
    return out

def lint(folder):
    problems, ids, card_titles = [], set(), {}
    files = [os.path.join(folder, f) for f in ("report.md", "coverage.md")]
    files += [os.path.join(folder, "modules", f) for f in sorted(os.listdir(os.path.join(folder, "modules")))] if os.path.isdir(os.path.join(folder, "modules")) else []
    for f in files:
        if not os.path.exists(f):
            problems.append("missing file: " + os.path.relpath(f, folder)); continue
        t = open(f, encoding="utf-8").read(); rel = os.path.relpath(f, folder)
        if EMOJI.search(t): problems.append("%s: emoji found" % rel)
        for w in BANNED:
            if re.search(r"\b" + re.escape(w), t, re.I): problems.append("%s: banned phrase '%s'" % (rel, w))
        titles = {m.group(1): (m.group(5) or "").strip() for m in HEAD.finditer(t)}
        for gid, body, conf in cards(t):
            ids.add(gid); card_titles[gid] = titles.get(gid, "")
            if conf.lower() == "confirmed" and re.search(r"not (seen|verified|checked) live", body, re.I): problems.append("%s %s: Confirmed but not seen live; a finding with no live replay is Suspected" % (rel, gid))
            if body.strip().startswith("Full card:"): continue
            pos = -1
            for lab in LABELS:
                i = body.find("**%s:**" % lab)
                if i < 0: problems.append("%s %s: missing field '%s'" % (rel, gid, lab)); continue
                if i < pos: problems.append("%s %s: field '%s' out of order" % (rel, gid, lab))
                pos = max(pos, i)
            if "**Steps to verify:**" in body and not re.search(r"^1\. ", body, re.M): problems.append("%s %s: Steps to verify has no numbered step" % (rel, gid))
            if "Start state:" not in body: problems.append("%s %s: no Start state" % (rel, gid))
            problems += reader_problems(rel, gid, titles.get(gid, ""), body, conf)
        if os.path.basename(f) == "coverage.md":
            for line in t.splitlines():
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if line.startswith("|") and len(cells) == 4 and cells[0] not in ("Module", "---") and not set(cells[0]) <= {"-"}:
                    if cells[2] not in STATUS: problems.append("coverage.md: bad status '%s'" % cells[2])
    csvp = os.path.join(folder, "findings.csv")
    if not os.path.exists(csvp): problems.append("missing file: findings.csv")
    else:
        rows = open(csvp, encoding="utf-8").read().splitlines()
        if not rows or rows[0] != CSV_HEADER: problems.append("findings.csv: header must be " + CSV_HEADER)
        for r in csv.DictReader(open(csvp, encoding="utf-8")):
            if r["id"] not in ids: problems.append("findings.csv: %s has no card" % r["id"])
            elif card_titles.get(r["id"], "").rstrip(".").strip() != r["title"].rstrip(".").strip() and card_titles.get(r["id"]): problems.append("findings.csv: %s title differs from the card title" % r["id"])
    return problems

if __name__ == "__main__":
    ps = lint(sys.argv[1])
    for p in ps: print(p)
    print("lint: %s" % ("clean" if not ps else "%d problems" % len(ps)))
    sys.exit(1 if ps else 0)
