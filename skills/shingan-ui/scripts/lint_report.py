#!/usr/bin/env python3
"""Lint a shingan-ui report folder. Exit 0 if clean, 1 with a list of problems."""
import glob, csv, json, os, re, sys
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I hides this folder; ledger.py and run_state.py live here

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
VERSION = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VERSION"), encoding="utf-8").read().strip()
HEAD = re.compile(r"^## (G-\d+) · (Blocker|Major|Minor) · (Confirmed|Suspected|Not verified) · (UI|UX|Workflow|Accessibility)(?: · (.*?))?\s*$", re.M | re.I)
CSV_HEADER = "id,type,module,severity,confidence,title,where,source_file,evidence,found_by"
STATUS = {"Reviewed", "Partly reviewed", "Opened only", "Sampled", "Not verified", "Not started"}
REVIEWED_WORDS = ["probe", "state", "control", "source", "task"]

def coverage_problems(text):
    out = []
    for line in text.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not line.startswith("|") or len(cells) != 4 or cells[0] == "Module" or set(cells[0]) <= {"-"}: continue
        st, note = cells[2], cells[3]
        if st not in STATUS: out.append("coverage.md: bad status '%s'" % st)
        elif st == "Reviewed":
            gone = [w for w in REVIEWED_WORDS if w not in note.lower()]
            if gone: out.append("coverage.md: %s is Reviewed but its note does not cover: %s" % (cells[1], ", ".join(gone)))
        elif st == "Partly reviewed" and "missing:" not in note: out.append("coverage.md: %s is Partly reviewed; the note must say 'missing:' and what" % cells[1])
        elif st == "Partly reviewed" and not any(w in note.lower().split("missing:", 1)[1] for w in REVIEWED_WORDS):
            out.append("coverage.md: %s is Partly reviewed; after 'missing:' name what was not done, one of: probe, states, controls, source, tasks" % cells[1])
        elif st == "Sampled" and not re.search(r"\d+ of \d+", note): out.append("coverage.md: %s is Sampled; the note must say how many were opened (N of M)" % cells[1])
    return out

NEGATED = re.compile(r"\b(?:no|not|never|without)\s+(?:\w+\s+){0,2}(probe|state|control|task)")

def coverage_log_problems(text, log):
    """A Reviewed row is backed by the log: probe lines at 375 and 1280, and a note that does not deny the check."""
    out = []
    for line in text.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not line.startswith("|") or len(cells) != 4 or cells[2] != "Reviewed": continue
        for m in NEGATED.finditer(cells[3].lower()): out.append("coverage.md: %s is Reviewed but the note says it did not do '%s'" % (cells[1], m.group(1)))
        for w in (375, 1280):
            if not re.search(r"\bprobe \S+ %dpx\b" % w, log): out.append("coverage.md: %s is Reviewed but actions.log has no 'probe' line at %dpx (run scripts/probe_page.py)" % (cells[1], w))
    return out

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

TASK_HEAD = re.compile(r"^## (T-\d+) (.+?) \(role: (.+?), entry: ([^,)]+?)(?:, needs: (T-\d+(?:, *T-\d+)*))?\)\s*$")
STAGE_OK = {"Driven", "Stopped by rule", "Not applicable"}

def workflow_problems(text, extra=()):
    out, blocks = [], re.split(r"(?m)^(?=## )", text)
    tasks = [b for b in blocks if b.startswith("## T-")]
    if not tasks: return ["workflows.md: no tasks listed (## T-01 Name (role: X, entry: Y))"]
    for b in tasks:
        first = b.splitlines()[0]; m = TASK_HEAD.match(first)
        if not m: out.append("workflows.md: task heading must read '## T-NN Name (role: X, entry: Y)': %s" % first); continue
        tid, n = m.group(1), 0
        for line in b.splitlines()[1:]:
            if not line.startswith("|"): continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if set(cells[0]) <= {"-"} or cells[0] == "Stage": continue
            if len(cells) != 4: out.append("workflows.md %s: row '%s' must have 4 cells (Stage, Status, Evidence, Note); write a pipe in a note as \\|" % (tid, cells[0])); n += 1; continue
            n += 1; st, ev = cells[1], cells[2]
            if st.startswith("Blocked"):
                if not st.startswith("Blocked:") or not st[len("Blocked:"):].strip(): out.append("workflows.md %s: stage '%s' is Blocked with no reason; write 'Blocked: <what is needed>'" % (tid, cells[0]))
            elif st not in STAGE_OK and st not in extra and not (extra and st.startswith("Stopped by rule")): out.append("workflows.md %s: bad stage status '%s' (Driven, Stopped by rule, Blocked: <reason>, Not applicable)" % (tid, st))
            elif st == "Driven" and ev.lower() in ("", "none"): out.append("workflows.md %s: stage '%s' is Driven but cites no evidence" % (tid, cells[0]))
        if not n: out.append("workflows.md %s: task has no stages" % tid)
    return out + needs_problems(tasks)

def needs_problems(blocks):
    """`needs: T-NN` must name a task in the file, listed earlier, and the needs must not loop."""
    heads = [m for m in (TASK_HEAD.match(b.splitlines()[0]) for b in blocks) if m]
    order = [m.group(1) for m in heads]
    needs = {m.group(1): re.findall(r"T-\d+", m.group(5) or "") for m in heads}
    out = []
    for tid, ns in needs.items():
        for n in ns:
            if n not in needs: out.append("workflows.md: %s needs %s, which is not in workflows.md" % (tid, n))
            elif order.index(n) > order.index(tid): out.append("workflows.md: %s needs %s, which comes later; list and drive it first" % (tid, n))
    def loops(t, seen):
        return t in seen or any(loops(n, seen | {t}) for n in needs.get(t, []) if n in needs)
    if any(loops(t, frozenset()) for t in needs): out.append("workflows.md: the needs: lines form a loop")
    return out

CHECKS = {"measure": ["measure"], "back-next": ["back-next"], "refresh": ["refresh", "restart", "background"],  # restart: Android force-stop and relaunch
          "cancel": ["cancel-button", "escape", "click-outside", "close-x", "browser-back", "system-back"], "invalid": ["invalid"], "empty-long": ["empty-long", "boundary"],
          "double-click": ["double-click", "double-tap"], "loading": ["loading"], "keyboard": ["keyboard"], "result": ["result", "readback"], "search-back": ["search-back"], "resize": ["resize", "rotate"]}

DEPTHS = ("Basic", "Deep", "Deep Drill")
BASIC_CHECKS = ("back-next", "refresh", "invalid", "result")

def check_state(log, tid, num, name):
    """'ran', 'skipped' (with a reason) or 'missing' for one drill check on one stage."""
    aliases = CHECKS[name]
    if any(re.search(r"(?<![\w-])%s s%s %s\b" % (re.escape(tid), num, re.escape(a)), log) for a in aliases): return "ran"
    if any(re.search(r"(?<![\w-])%s s%s skipped %s: \S" % (re.escape(tid), num, re.escape(a)), log) for a in aliases + [name]): return "skipped"
    return "missing"

def missing_checks(log, tid, num, names=None):
    """Drill checks with no log line for this stage. `<task> s<N> skipped <check>: <reason>` counts as an answer."""
    return [n for n in CHECKS if (not names or n in names) and check_state(log, tid, num, n) == "missing"]

def skip_counts(log, driven, names=None):
    """(skipped, slots) over the Driven stages: a slot is one check on one stage."""
    st = [check_state(log, t, n, c) for t, n in driven for c in CHECKS if not names or c in names]
    return st.count("skipped"), len(st)

STOP_REASONS = ["database not confirmed disposable", "staging data not allowed", "would notify a real person", "stop-before", "not a record this run created"]
WEB_EXTRA = {"Not started", "Not applicable (stopped earlier)"}
NOT_REACHED = "Blocked: not reached in this run"

def _tasks(text):
    """Yield (task id, [(stage cell, status)]) from workflows.md."""
    for b in re.split(r"(?m)^(?=## )", text):
        m = TASK_HEAD.match(b.splitlines()[0]) if b.startswith("## T-") else None
        if not m: continue
        stages = []
        for line in b.splitlines()[1:]:
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] if line.startswith("|") else []
            if len(cells) == 4 and cells[0] != "Stage" and not set(cells[0]) <= {"-"}: stages.append((cells[0], cells[1]))
        yield m.group(1), stages

def _stopped(st): return st.startswith("Stopped by rule: ") and st[len("Stopped by rule: "):].strip() in STOP_REASONS

def reason_fits(reason, run):
    """A stop reason must be true under the check-screen answers. An unanswered question counts as no."""
    if run is None: return True
    a = run.get("answers") if isinstance(run.get("answers"), dict) else {}
    if reason == "database not confirmed disposable": return run.get("host") == "local" and a.get("disposable") != "yes"
    if reason == "staging data not allowed": return run.get("host") == "staging" and (a.get("allow_records") != "yes" or a.get("shared") != "no")
    if reason == "would notify a real person": return run.get("host") == "staging" and a.get("notify") != "no"
    return True

def completion(text):
    """(tasks driven to the end, all tasks): the last stage is Driven or stopped for an allowed reason."""
    ts = list(_tasks(text))
    return sum(1 for _, st in ts if st and (st[-1][1] == "Driven" or _stopped(st[-1][1]))), len(ts)

def _logs(folder):
    out = []
    for root, _, files in os.walk(os.path.join(folder, "evidence")):
        if "actions.log" in files:
            with open(os.path.join(root, "actions.log"), encoding="utf-8") as f: out.append(f.read())
    return "\n".join(out)

def platform(folder):
    log = _logs(folder)
    if re.search(r"\bopen\s+https?://", log, re.I): return "web"
    return "android" if LIVE.search(log) else "none"

def load_run(folder):
    try:
        with open(os.path.join(folder, "run.json"), encoding="utf-8") as f: run = json.load(f)
    except (OSError, ValueError): return None
    return run if isinstance(run, dict) else None

def gate_problems(folder, wf_text, run, plat="web"):
    """Web live runs: every task driven to the end, or stopped where and why the rules allow."""
    out = []
    if run is None: out.append("run.json missing or unreadable")
    if wf_text is None: return out + ["workflows.md is required for a live run"]
    log = _logs(folder)
    rp = os.path.join(folder, "report.md")
    rep = _read(rp) or ""
    run_line = re.search(r"^Run: .*· (Basic|Deep Drill|Deep)\s*$", rep, re.M)
    depth = run_line.group(1) if run_line else None
    if os.path.exists(rp) and not depth: out.append("report.md: the Run line must end with Basic, Deep or Deep Drill (the depth word the user chose; Deep if none)")
    cov = _read(os.path.join(folder, "coverage.md"))
    if cov is not None and not re.search(r"^Browser can: \S", cov, re.M):
        out.append("coverage.md: add 'Browser can: <what the browser can do>' (and 'cannot: <what it cannot>'); a check that needs a missing power is Blocked, not Driven")
    names = BASIC_CHECKS if depth == "Basic" else None
    if depth == "Basic" and not re.search(r"^Basic did not run: \S", rep, re.M):
        out.append("report.md: a Basic run needs the line 'Basic did not run: <checks>' naming the %d checks it left out" % (len(CHECKS) - len(BASIC_CHECKS)))
    views = ("view", " dark") if plat == "android" else ("at 1920px", " dark")
    if depth == "Deep Drill" and not (all(x in log for x in views) or re.search(r"^Deep Drill views: Not verified: \S", rep + (_read(os.path.join(folder, "coverage.md")) or ""), re.M)):
        out.append("report.md: Deep Drill needs views at %s in actions.log, or the line 'Deep Drill views: Not verified: <reason>'" % ("dark" if plat == "android" else "1920px and dark"))
    big = "font200" if plat == "android" else "zoom200"  # 200% zoom or text runs only when the user asks (run.json answers.big_text = yes)
    ans = (run or {}).get("answers"); ans = ans if isinstance(ans, dict) else {}
    if ans.get("big_text") == "yes" and big not in log and not re.search(r"^Big text: Not verified: \S", rep + (_read(os.path.join(folder, "coverage.md")) or ""), re.M):
        out.append("report.md: the user asked for big text (200%%); actions.log needs a %s view, or the line 'Big text: Not verified: <reason>'" % big)
    resp = ans.get("responsive_only") == "yes" and plat != "android"  # the user asked for a responsive-only run: sizes are the work, other checks may be skipped
    rw = (320, 375, 768, 1024, 1280)
    if resp and not (all(re.search(r"\bprobe \S+ %dpx\b" % w, log) for w in rw) or re.search(r"^Sizes: Not verified: \S", rep + (_read(os.path.join(folder, "coverage.md")) or ""), re.M)):
        out.append("report.md: Responsive only needs probe lines at 320, 375, 768, 1024 and 1280 px in actions.log, or the line 'Sizes: Not verified: <reason>'")
    driven = []
    for tid, stages in _tasks(wf_text):
        stop_at = None
        for i, (cell, st) in enumerate(stages):
            where = "workflows.md %s: stage '%s'" % (tid, cell)
            num = re.match(r"(\d+)\b", cell)
            if not num: out.append(where + " has no number"); continue
            if st == "Driven": driven.append((tid, num.group(1)))
            if stop_at is not None and st != "Not applicable (stopped earlier)":
                out.append(where + " comes after a stop; mark it 'Not applicable (stopped earlier)'"); continue
            if st == "Not applicable (stopped earlier)":
                if stop_at is None: out.append(where + " says stopped earlier but no earlier stage stopped")
            elif st == "Not started": out.append(where + " is Not started; drive it or mark it Blocked")
            elif st.startswith("Stopped by rule"):
                if not _stopped(st): out.append(where + " has an unknown stop reason; use 'Stopped by rule: <reason>' with one of: " + "; ".join(STOP_REASONS))
                elif run is not None and not reason_fits(st[len("Stopped by rule: "):].strip(), run):
                    out.append(where + " is stopped for '%s', which does not fit the check-screen answers in run.json" % st[len("Stopped by rule: "):].strip())
                elif i < len(stages) - 1: stop_at = i
            elif st == "Driven" and not re.search(r"(?<![\w-])%s s%s\b" % (re.escape(tid), num.group(1)), log):
                out.append(where + " is Driven with no log line")
            elif st == "Driven" and missing_checks(log, tid, num.group(1), names):
                out.append(where + " is Driven but the log has no line for: %s (write the check, or '%s s%s skipped <check>: <reason>')" % (", ".join(missing_checks(log, tid, num.group(1), names)), tid, num.group(1)))
            elif st == NOT_REACHED and run is not None and run.get("ended") not in ("interrupted", "narrowed", "in progress"):
                out.append(where + " is '%s' but run.json says the run finished" % NOT_REACHED)
    n, m = completion(wf_text)
    if os.path.exists(rp):
        if "Driven to the end: %d of %d tasks" % (n, m) not in rep:
            out.append("report.md: completion line must read 'Driven to the end: %d of %d tasks'" % (n, m))
        charter = re.search(r"^Charter: \S", rep, re.M) or resp
        sk, slots = skip_counts(log, driven, names)
        got = re.search(r"^Checks skipped: (\d+) of (\d+)\b", rep, re.M)
        if driven and (not got or (int(got.group(1)), int(got.group(2))) != (sk, slots)):
            out.append("report.md: add the line 'Checks skipped: %d of %d' (counted from actions.log; a skipped check is one logged as 'skipped <check>: <reason>')" % (sk, slots))
        if driven and depth in ("Deep", "Deep Drill") and not charter and slots and sk / slots > 0.25:
            out.append("report.md: %s skipped %d of %d checks; a %s run runs most of them. Drive the checks, use Basic, or name one task with a Charter line" % (depth, sk, slots, depth))
        widths, unit = ((360, 411, 800), "dp") if plat == "android" else ((375, 768, 1280), "px")
        if depth in ("Deep", "Deep Drill") and not charter and driven and not (all(re.search(r"\bprobe \S+ %d%s\b" % (w, unit), log) for w in widths)
                                                                              or re.search(r"^Sizes: Not verified: \S", rep + (_read(os.path.join(folder, "coverage.md")) or ""), re.M)):
            out.append("report.md: Deep needs probe lines at %s in actions.log, or the line 'Sizes: Not verified: <reason>' (a Charter run is exempt)" % (", ".join(map(str, widths[:-1])) + " and %d %s" % (widths[-1], unit) if unit == "dp" else "375, 768 and 1280"))
        k = sum(1 for _, sts in _tasks(wf_text) if any(st.startswith("Stopped by rule") for _, st in sts))
        if not re.search(r"^Stopped before the final button: %d\b" % k, rep, re.M):
            out.append("report.md: completion line must be followed by 'Stopped before the final button: %d'" % k)
    return out

def consistency_problems(folder):
    """Style data must be compared (compare_styles.py), or coverage.md must say plainly that it was Not verified."""
    have = any(f.endswith(".json") and "-checks-" in f for _, _, fs in os.walk(os.path.join(folder, "evidence")) for f in fs)
    if have:
        return [] if os.path.exists(os.path.join(folder, "evidence", "consistency.json")) else ["evidence has style data (*-checks-*.json) but no evidence/consistency.json; run scripts/compare_styles.py shingan-ui/"]
    cov = _read(os.path.join(folder, "coverage.md"))
    if re.search(r"^Consistency: Not verified: \S", cov or "", re.M): return weak_not_verified(cov, cov, "Consistency")
    return ["no style data was captured; run scripts/page-checks.js on every screen, or write 'Consistency: Not verified: <reason>' in coverage.md"]

REPLAY_ROW = re.compile(r"^\|\s*(G-\d+)\s*\|[^|]*\|\s*([^|]+?)\s*\|\s*$", re.M)

def replay_problems(folder, run, report_text, card_ids=(), csv_ids=()):
    """Every finding from the earlier run (previous-findings.csv) gets a result in report.md and a 'replay G-NNN' log line."""
    prev = os.path.join(folder, "previous-findings.csv")
    if not os.path.exists(prev): return []
    ids = [r["id"] for r in csv.DictReader(open(prev, encoding="utf-8"))]
    section = (report_text or "").split("## Earlier findings", 1)[1] if "## Earlier findings" in (report_text or "") else ""
    rows = {m.group(1): m.group(2) for m in REPLAY_ROW.finditer(section)}
    log, out = _logs(folder), []
    led = os.path.join(folder, "findings-ledger.csv")
    fixed = {r["id"] for r in csv.DictReader(open(led, encoding="utf-8"))
             if r.get("status") == "fixed"} if os.path.exists(led) else set()
    for gid in ids:
        res = rows.get(gid)
        if res is None: out.append("report.md: earlier finding %s has no row in '## Earlier findings' (| Earlier ID | Title | Result |)" % gid); continue
        if res.startswith("Not replayed"):
            if run is not None and run.get("ended") == "finished": out.append("report.md: earlier finding %s is 'Not replayed' but run.json says the run finished; replay it" % gid)
        elif res not in ("Still open", "Fixed", "Regressed"): out.append("report.md: earlier finding %s result must be Still open, Fixed, Regressed (fixed before, open again) or Not replayed: <reason>" % gid)
        elif res == "Regressed" and gid not in fixed:
            out.append("report.md: earlier finding %s is Regressed, but no earlier round marked it Fixed in findings-ledger.csv (Regressed needs a Fixed round first; otherwise write Still open)" % gid)
        elif not re.search(r"\breplay %s\b" % re.escape(gid), log): out.append("report.md: earlier finding %s is %s but no log line 'replay %s' shows the replay" % (gid, res, gid))
        elif res in ("Still open", "Regressed"):  # an open bug keeps its ID and is ranked with the new ones
            if gid not in card_ids: out.append("report.md: earlier finding %s is %s but has no card; keep its ID and write the card" % (gid, res))
            if gid not in csv_ids: out.append("findings.csv: earlier finding %s is %s but has no row" % (gid, res))
    return out

def logcat_problems(folder, texts, card_bodies):
    """Android: the run must read logcat (a `logcat N error lines` line), or say why not. Crash, ANR and dead-process lines need a card or a reason."""
    log, alltext = _logs(folder), "\n".join(t or "" for t in texts)
    if re.search(r"^Logcat: Not verified: \S", alltext, re.M): return []
    if not re.search(r"\blogcat \d+ error lines\b", log):
        return ["no logcat line in actions.log; call Device.logcat_errors() at the end of the drive, or write 'Logcat: Not verified: <reason>' in coverage.md"]
    if re.search(r"\blogcat error: \S", log) and not re.search(r"^Logcat: (ignored|checked), fine: \S", alltext, re.M) \
            and not any(re.search(r"\*\*found by:\*\*[^\n]*\blogcat\b", b.lower()) for b in card_bodies):
        return ["logcat showed errors (a crash, an ANR or a dead process); write a card (Found by: logcat) or the line 'Logcat: ignored|checked, fine: <reason>' in coverage.md"]
    return []

def role_problems(folder):
    """Evidence from two or more roles (<screen>@<role>-<W>dp.xml) must be compared."""
    roles = {m.group(1) for _, _, fs in os.walk(os.path.join(folder, "evidence")) for f in fs for m in [re.search(r"@([a-z0-9-]+)-\d+dp\.xml$", f)] if m}
    if len(roles) < 2 or os.path.exists(os.path.join(folder, "evidence", "consistency.json")): return []
    return ["evidence has two or more roles (%s) that were not compared; run scripts/compare_styles.py shingan-ui/" % ", ".join(sorted(roles))]

def _card_gate(folder, texts, card_bodies, count_pat, found_by, line, what):
    """Android: a log line that counts something for the agent to judge needs a card (Found by: <found_by>) or a line '<line>: ignored|checked, fine: <reason>'."""
    if not re.search(count_pat, _logs(folder)): return []
    if re.search(r"^%s: (ignored|checked), fine: \S" % line, "\n".join(t or "" for t in texts), re.M) or any(re.search(r"\*\*found by:\*\*[^\n]*\b%s\b" % found_by, b.lower()) for b in card_bodies): return []
    return ["%s; write a card (Found by: %s) or the line '%s: ignored|checked, fine: <reason>' in coverage.md" % (what, found_by, line)]

def layout_problems(folder, texts, card_bodies):
    """Android: probe lines that count cut-off text or double titles (layout), or lowercase labels (labels), and variants lines that differ."""
    return (_card_gate(folder, texts, card_bodies, r"\bprobe .*: .*\b[1-9]\d* (cut-off|double titles)", "layout", "Layout", "a probe line counts cut-off text or double titles")
            + _card_gate(folder, texts, card_bodies, r"\bprobe .*: .*\b[1-9]\d* lowercase labels", "labels", "Labels", "a probe line counts lowercase labels")
            + _card_gate(folder, texts, card_bodies, r"\bprobe .*: .*\b[1-9]\d* raw values", "raw-values", "Raw values", "a probe line counts raw values such as timestamps or codes")
            + _card_gate(folder, texts, card_bodies, r"\bvariants .*: \d+ options, [1-9]\d* differ", "variants", "Variants", "a variants line shows fields that only some options have")
            + _card_gate(folder, texts, card_bodies, r"\byears .*: \d{4} to \d{4}", "years", "Years", "a years line gives the range of a year list; judge it by what the field is for"))

FORM_PARTS = ("date order", "after expand", "heading")

def android_form_problems(folder, cov, report, card_list):
    """Android: each reviewed screen says what happened on three checks an agent tends to skip, and business doubts are listed."""
    out, ids = [], {c[0] for c in card_list}
    if not re.search(r"^## Questions for the owner\s*$", report, re.M): out.append("report.md: missing section '## Questions for the owner' (write None when there are none)")
    lines = []
    for screen in reviewed_screens(cov):
        m = re.search(r"^Form %s: ([^\n]*)" % re.escape(screen), cov, re.M)
        if not m: out.append("coverage.md: needs a line 'Form %s: date order ...; after expand ...; heading ...' (each: ok, none, problem G-NNN or Not verified: <reason>)" % screen); continue
        lines.append(m.group(1))
        for part in FORM_PARTS:
            v = re.search(r"\b%s (ok\b|none\b|problem (G-\d+)|Not verified: \S)" % part, m.group(1))
            if not v: out.append("coverage.md: Form %s: '%s' needs ok, none, problem G-NNN or Not verified: <reason>" % (screen, part))
            elif v.group(2) and v.group(2) not in ids: out.append("coverage.md: Form %s: %s has no card" % (screen, v.group(2)))
    dated = any(re.search(r'"(from|start) date', t, re.I) and re.search(r'"(to|end) date', t, re.I)
                for t in (_read(f) or "" for f in glob.glob(os.path.join(folder, "evidence", "**", "*.xml"), recursive=True)))
    if dated and lines and all("date order none" in l for l in lines): out.append("coverage.md: a screen has a start date and an end date, so 'date order none' is not true; try the end before the start")
    return out

def drive_problems(folder, texts, card_bodies):
    """A scripted check line ending [problem] needs a card (Found by: drive <check>) or a reason."""
    out = []
    for check in sorted(set(re.findall(r"\bT-\d+ s\d+ ([a-z-]+) -> [^\n]*\[problem\]", _logs(folder)))):
        out += _card_gate(folder, texts, card_bodies, r" %s -> [^\n]*\[problem\]" % check, "drive " + check, "Drive " + check, "drive %s found a problem (actions.log)" % check)
    return out

RESULT_KEYS = ["style_mismatches", "near_colors", "scale", "failed_fonts", "leftovers", "broken_images", "stretched_images", "capitalization",
               "synonyms", "date_formats", "money_formats", "hover_gaps", "no_focus", "dead_links",
               "cut_off", "broken_words", "duplicate_titles", "overlaps", "variant_gaps", "lowercase_labels", "year_ranges", "role_gaps", "axe_violations"]

def weak_not_verified(cov, alltext, name):
    """'<name>: Not verified' is refused when the 'Browser can:' line says the browser can run scripts or read the page."""
    can = (re.search(r"^Browser can: ([^\n]*)", cov or "", re.M) or [0, ""])[1].split("cannot:")[0].lower()
    if re.search(r"^%s: Not verified: \S" % name, alltext, re.M) and re.search(r"javascript|\bjs\b|evaluate|\bdom\b|inspect|run scripts?|page-checks", can):
        return ["coverage.md: the 'Browser can:' line says the browser can run scripts or read the page, so '%s: Not verified' is not accepted; run page-checks.js / probe_page.py (Browser can run scripts)" % name]
    return []

def result_problems(folder, texts, card_bodies):
    """Every non-empty consistency.json result needs a card, or a line 'Consistency <result>: ignored|checked, fine: <reason>'.
    Page captures must also say so when hover/focus or dead links were not checked."""
    out, ev = [], os.path.join(folder, "evidence")
    try:
        with open(os.path.join(ev, "consistency.json"), encoding="utf-8") as f: res = json.load(f)
    except (OSError, ValueError): res = {}
    alltext = "\n".join(texts)
    for key in RESULT_KEYS:
        if not res.get(key): continue
        line = re.search(r"^Consistency %s: (ignored|checked), fine: \S" % key, alltext, re.M)
        if not line and not any(("consistency %s" % key) in b.lower() for b in card_bodies):
            out.append("consistency.json has %s results; write a card (Found by: consistency %s) or the line 'Consistency %s: ignored|checked, fine: <reason>'" % (key, key, key))
    net = "\n".join(_read(os.path.join(r, f)) for r, _, fs in os.walk(ev) for f in fs if f.endswith("-console-network.log"))
    for host in sorted({urlparse(u).netloc for u in re.findall(r"^otherhost (\S+)", net, re.M)}):  # the app talks to a server we did not allow: the user must see it
        if not re.search(r"^Other host %s: (ignored|checked), fine: \S" % re.escape(host), alltext, re.M):
            out.append("the app called another host, %s; write 'Other host %s: checked, fine: <reason>' in coverage.md, or a finding if it is a real server" % (host, host))
    # a console error or a failed request is a clue; the report shows it as a card, or says why it does not matter
    for label, key, found_by, pat in (("the page logged console errors", "Console errors", "console", r"^console error: (?!Failed to load resource)\S"),
                                      ("a request failed", "Failed requests", "network", r"^response \d+ (?!\S*/favicon\.ico\b)\S")):
        if re.search(pat, net, re.M) and not re.search(r"^%s: (ignored|checked), fine: \S" % key, alltext, re.M) \
                and not any(re.search(r"\*\*found by:\*\*[^\n]*\b%s\b" % found_by, b.lower()) for b in card_bodies):
            out.append("%s; write a card (Found by: %s) or the line '%s: ignored|checked, fine: <reason>' in coverage.md" % (label, found_by, key))
    files = [f for _, _, fs in os.walk(ev) for f in fs]
    if any("-checks-" in f for f in files):
        if not any(f.endswith("-states.json") for f in files):
            if not re.search(r"^Hover and focus: Not verified: \S", alltext, re.M): out.append("no hover and focus data; run probe_page.py or write 'Hover and focus: Not verified: <reason>'")
            else: out += weak_not_verified(_read(os.path.join(folder, "coverage.md")), alltext, "Hover and focus")
        if not re.search(r"\blinks \S+: \d+ same-host links checked", _logs(folder)) and not re.search(r"^Dead links: Not verified: \S", alltext, re.M):
            out.append("no dead-link check logged; run probe_page.py or write 'Dead links: Not verified: <reason>'")
    return out

def round_problems(folder, report_text):
    """Once findings-ledger.csv exists, the report names the round and the next step."""
    lp = os.path.join(folder, "findings-ledger.csv")
    if not os.path.exists(lp): return []
    with open(lp, encoding="utf-8") as f: rs = [int(r["round"]) for r in csv.DictReader(f)]
    n = max(rs or [0]); out = []
    m = re.search(r"^Round (\d+):", report_text or "", re.M)
    if not m: out.append("report.md: missing 'Round %d: <what this round found>' line (findings-ledger.csv exists)" % n)
    elif int(m.group(1)) != n: out.append("report.md: says Round %s but findings-ledger.csv is at round %d; run scripts/rounds.py update shingan-ui/" % (m.group(1), n))
    if not re.search(r"^Next round: \S", report_text or "", re.M): out.append("report.md: missing 'Next round: <hint>' line (copy it from rounds.py)")
    return out

FINAL_LINE = re.compile(r"(?<![\w-])(T-\d+) (s\d+) final\b")
DELETE_LINE = re.compile(r"(?<![\w-])T-\d+ s\d+ delete (D-\d+)\b")
GUESSED = "rule drafted by the skill"

RULE_HEAD = re.compile(r"## (?:(T-\d+)\b|App rules\s*$)")

def repeat_problems(cov, report_texts):
    """Two cards on one page whose titles share most words are one finding, unless coverage.md says why not."""
    seen, out = {}, []
    for _, t in report_texts:
        for m in HEAD.finditer(t): seen.setdefault(m.group(1), [m.group(5) or "", ""])
        for gid, body, _ in cards(t):
            p = re.search(r"^- Page: *(.+)$", body, re.M)
            if p: seen[gid][1] = p.group(1).strip().lower()
    small = {"the", "a", "an", "on", "in", "of", "to", "and", "is", "after", "for", "with"}
    ws = {g: set(re.findall(r"\w+", t.lower())) - small for g, (t, _) in seen.items()}
    ids = sorted(seen)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if not seen[a][1] or seen[a][1] != seen[b][1] or len(ws[a] & ws[b]) < 0.6 * len(ws[a] | ws[b]): continue
            if not re.search(r"^Not a repeat %s %s: \S" % (a, b), cov, re.M):
                out.append("%s and %s look like the same finding on the same page; merge them, or write 'Not a repeat %s %s: <reason>' in coverage.md" % (a, b, a, b))
    return out

def answer_line_problems(run, report_text):
    """A staging report prints the check-screen answers, so the reader knows what the run was allowed to do."""
    if run is None or run.get("host") != "staging": return []
    a = run.get("answers") if isinstance(run.get("answers"), dict) else {}
    want = "Staging answers: " + ", ".join("%s %s" % (k, a.get(k) or "not answered") for k in ("allow_records", "notify", "shared"))
    return [] if re.search("^" + re.escape(want) + r"\s*$", report_text, re.M) else ["report.md: add the line '%s' (from run.json)" % want]

def app_rule_problems(rules, cov, card_list):
    """Each owner rule for the whole app has a result line in coverage.md; a broken one has a card that cites it."""
    out = []
    for n in sorted(n for t, n in rules if t == "APP"):
        if rules[("APP", n)] != "yours": out.append("rules.md App rules: rule #%d must end with (yours); a rule you drafted belongs under its task" % n)
        m = re.search(r"^App rule #%d: (held|broken|Not verified): \S" % n, cov, re.M)
        if not m: out.append("coverage.md: rule APP #%d needs a line 'App rule #%d: held|broken|Not verified: <evidence or reason>'" % (n, n))
        elif m.group(1) == "broken" and not any(re.search(r"\brule APP #%d\b" % n, field(b, "Found by") or "", re.I) for _, b, _ in card_list):
            out.append("coverage.md: App rule #%d is broken but no card cites it (Found by: ..., rule APP #%d)" % (n, n))
    return out

def _rule_origins(text):
    """{(task or 'APP', number): 'yours'|'guessed'} for the rules in rules.md, numbered from 1 inside each section."""
    out, tid, n = {}, None, 0
    for line in text.splitlines():
        m = RULE_HEAD.match(line)
        if m: tid, n = m.group(1) or "APP", 0
        elif tid and line.startswith("- "):
            n += 1; o = re.search(r"\((yours|guessed)\)\s*$", line)
            if o: out[(tid, n)] = o.group(1)
    return out

def data_problems(folder, run, report_texts):
    """Web live runs: data added is listed, final buttons follow the check-screen answers, rules and checked rows are honest."""
    import ledger
    out, log, rs = [], _logs(folder), ledger.rows(folder)
    finals = FINAL_LINE.findall(log)
    for task, stage in finals:
        if not any(r["Task"] == task and _stage_no(r["Stage"]) == _stage_no(stage) for r in rs): out.append("final press %s %s has no row in created-records.md" % (task, stage))
    for rid in DELETE_LINE.findall(log):
        if not any(r["ID"] == rid and r["Deleted by run"] == "yes (app Delete)" for r in rs): out.append("delete %s has no row marked 'yes (app Delete)' in created-records.md" % rid)
    if finals and run is not None:
        answers = run.get("answers") if isinstance(run.get("answers"), dict) else {}
        need = {"disposable": "yes"} if run.get("host") == "local" else {"allow_records": "yes", "notify": "no", "shared": "no"}  # unanswered means no
        for k, v in need.items():
            if answers.get(k) != v: out.append("final button pressed without the check-screen answer (%s: %s)" % (k, v))
    if run is not None and run.get("ended") == "finished":
        out += ["created-records.md: %s is still pending; the final press was not confirmed, so check the app and mark it created" % r["ID"] for r in rs if r.get("State") == "pending"]
    rules = _rule_origins(_read(os.path.join(folder, "rules.md")) or "")
    for rel, t in report_texts:
        for gid, body, conf in cards(t):
            fb = field(body, "Found by") or ""
            m = re.search(r"\brule (T-\d+|APP) #(\d+)", fb)
            if m or "wrong-result" in fb.lower():
                if not m: out.append("%s %s: a wrong-result card must cite its rule in Found by, for example 'workflow pass, wrong-result, rule T-03 #2'" % (rel, gid))
                elif (m.group(1), int(m.group(2))) not in rules: out.append("%s %s: rule %s #%s is not in rules.md" % (rel, gid, m.group(1), m.group(2)))
                elif rules[(m.group(1), int(m.group(2)))] == "guessed" and conf.lower() == "confirmed":
                    out.append("%s %s: rule %s #%s is (guessed); a broken guessed rule cannot be Confirmed" % (rel, gid, m.group(1), m.group(2)))
            if conf.lower() == "confirmed" and GUESSED in body: out.append("%s %s: a broken rule drafted by the skill cannot be Confirmed" % (rel, gid))
    out += repeat_problems(_read(os.path.join(folder, "coverage.md")), report_texts) + answer_line_problems(run, _read(os.path.join(folder, "report.md")))
    out += app_rule_problems(rules, _read(os.path.join(folder, "coverage.md")), [c for _, t in report_texts for c in cards(t)])
    rp = os.path.join(folder, "rules.md")
    if os.path.exists(rp):
        tid = None
        for line in _read(rp).splitlines():
            m = RULE_HEAD.match(line)
            if m: tid = m.group(1) or "APP"
            elif tid and line.startswith("- ") and not re.search(r"\((yours|guessed)\)\s*$", line):
                out.append("rules.md %s: rule '%s' must end with (yours) or (guessed)" % (tid, line[2:].strip()))
    cp = os.path.join(folder, "coverage.md")
    if os.path.exists(cp):
        sec = _read(cp).split("## Checked, no problem found", 1)
        for line in (sec[1].split("\n## ", 1)[0].splitlines() if len(sec) > 1 else []):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if not line.startswith("|") or len(cells) != 5 or cells[0] == "Task" or set(cells[0]) <= {"-"}: continue
            if cells[4].lower() in ("", "none"): out.append("coverage.md: checked row '%s %s' has no evidence" % (cells[0], cells[1]))
    return out

KINDS = ("bulk", "recovery", "freshness", "on behalf", "export", "find")

def proof_problems(cov, card_list, focused=False):
    """Every reviewed screen says in coverage.md what it can do, what is missing and what looks needless; each gap has a card for that screen or 'fine: <reason>'."""
    out = []
    for gid, body, conf in card_list:
        fb = (field(body, "Found by") or "").lower()
        if "missing-capability" in fb and not re.search(r"missing-capability (%s)\b" % "|".join(KINDS), fb):
            out.append("%s: Found by must name the kind after missing-capability, one of: %s" % (gid, ", ".join(KINDS)))
        if re.search(r"missing-capability|needless-element", fb) and conf.lower() == "confirmed" and not OWNER_RULE.search(fb):
            out.append("%s: a missing or needless element can be on purpose, so it must be Suspected unless Found by cites the owner's rule (rule APP #2)" % gid)
    if focused: return out
    for screen in reviewed_screens(cov):
        out += _proof_line(cov, card_list, screen, "Actions", (("has", None), ("missing", "missing-capability"), ("needless", "needless-element")))
        out += _proof_line(cov, card_list, screen, "Look", (("colours", None), ("colour problem", "colour-meaning"), ("required fields", "required-mark")))
    return out

OWNER_RULE = re.compile(r"\brule (T-\d+|APP) #\d+", re.I)

def replay_or_responsive(folder, report, run):
    replay = re.search(r"^Charter: replay of earlier findings", report, re.M | re.I) and os.path.exists(os.path.join(folder, "previous-findings.csv"))
    return bool(replay) or ((run or {}).get("answers") or {}).get("responsive_only") == "yes"

def map_problems(folder, cov, report, run):
    """Android: the app was mapped, the user approved a module plan, and each approved screen has an answer in coverage.md."""
    if replay_or_responsive(folder, report, run): return []
    def data(name):
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f: return json.load(f)
        except (OSError, ValueError): return None
    m = data("screens.json")
    if not m or not m.get("screens"): return ["screens.json: an Android run first maps the app; record each screen with scripts/screen_map.py see, then plan and approve"]
    out, screens = [], m["screens"]
    for name, s in screens.items():
        if not s.get("dump") or not os.path.exists(os.path.join(folder, s["dump"])): out.append("screens.json: %r has no saved UI tree" % name)
        if not s.get("module"): out.append("screens.json: %r has no module; use screen_map.py module (Other when it fits nowhere)" % name)
        for c, r in sorted(s.get("controls", {}).items()):
            if not r: out.append("screens.json: %r: '%s' has no result; open it or give a reason (screen_map.py link)" % (name, c))
            elif "to" in r and r["to"] not in screens: out.append("screens.json: %r: '%s' leads to '%s', which was never recorded" % (name, c, r["to"]))
    a = data("modules.json")
    if not a or not a.get("approved"): return out + ["modules.json: no approved module plan; show modules-plan.md to the user and record the answer with screen_map.py approve"]
    approved, skipped = a["approved"], a.get("skipped", [])
    new = sorted({s["module"] for s in screens.values() if s.get("module")} - set(approved) - set(skipped))
    out += ["modules.json: module %s was not in the approved plan; show the changes and approve again" % x for x in new]
    seen = a.get("screens", {})
    out += ["modules.json: screen '%s' under %s was not in the approved plan; show the changes and approve again" % (n, s["module"])
            for n, s in screens.items() if s.get("module") in set(approved) | set(skipped) and n not in seen.get(s["module"], [])]
    ch = re.search(r"^Charter: (.+?)\s*$", report, re.M)
    target = ch.group(1).lower() if ch else None
    if target and target in (x.lower() for x in skipped): return out + ["report.md: Charter names %s, which the user did not approve" % ch.group(1)]
    named = [x for x in approved if x.lower() == target]
    wanted = named or approved  # a Charter that names no module narrows nothing
    answered = set()
    for line in cov.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if line.startswith("|") and len(cells) == 4 and cells[2] in ("Reviewed", "Partly reviewed", "Sampled", "Not verified"): answered.add(cells[1].replace("\\|", "|"))
    for name, s in screens.items():
        if s.get("module") in wanted and name not in answered:
            out.append("coverage.md: screen '%s' of the approved module %s needs a row saying Reviewed, Partly reviewed, Sampled or Not verified" % (name, s["module"]))
    return out

def reviewed_screens(cov):
    for line in cov.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if line.startswith("|") and len(cells) == 4 and cells[2] in ("Reviewed", "Partly reviewed"): yield cells[1]

def _proof_line(cov, card_list, screen, word, parts):
    """`<word> <screen>: <key> <value>; <key> <value>`. A value is 'none', or ends in 'fine: <reason>', or has a card of the given type that names the screen."""
    head, want = "%s %s:" % (word, screen), "; ".join("%s <...>" % k for k, _ in parts)
    line = next((l[len(head):].strip() for l in cov.splitlines() if l.startswith(head)), None)
    if line is None: return ["coverage.md: %s has no '%s' line (%s %s)" % (screen, head, head, want)]
    if re.match(r"Not verified: \S", line): return []
    got, out = {}, []
    for part in line.split(";"):
        k = next((k for k, _ in parts if part.strip() == k or part.strip().startswith(k + " ")), None)
        if k: got[k] = part.strip()[len(k):].strip()
    for k, typ in parts:
        v = got.get(k)
        if not v: out.append("coverage.md: '%s' needs '%s <...>'%s" % (head, k, " (or none)" if typ else "")); continue
        if k == "colours" and not re.match(r"\d+\b", v): out.append("coverage.md: '%s' colours must be a number, the count of colours that carry a meaning" % head)
        if not typ or v.lower() in ("none", "marked", "no form"): continue
        if typ == "missing-capability":
            if not re.match("(%s): \\S" % "|".join(KINDS), v): out.append("coverage.md: '%s' a missing action starts with its kind, for example 'bulk: Mark all as read' (%s)" % (head, ", ".join(KINDS)))
            if "signal: " not in v: out.append("coverage.md: '%s' a missing action says why it is expected, '(signal: <unread badge, sibling screen or rule>)'" % head)
        if re.search(r"\bfine: \S", v): continue
        if not any(typ in (field(b, "Found by") or "").lower() and screen.lower() in b.lower() for _, b, _ in card_list):
            out.append("coverage.md: '%s %s %s' needs a card that names the screen (Found by: %s) or 'fine: <reason>'" % (head, k, v, typ))
    return out

def _stage_no(v):
    """'s3', '3' and '3 Save' all name stage 3."""
    m = re.match(r"s?0*(\d+)", v.strip())
    return int(m.group(1)) if m else None

def _read(path):
    try:
        with open(path, encoding="utf-8") as f: return f.read()
    except OSError: return ""

LIVE = re.compile(r"\bopen\s+https?://|\blaunch\s+[a-z][\w]*\.[\w.]+|\badb\b.*\bam start\b", re.I)

def live_ran(folder):
    for root, _, files in os.walk(os.path.join(folder, "evidence")):
        if "actions.log" in files and LIVE.search(open(os.path.join(root, "actions.log"), encoding="utf-8").read()): return True
    return False

def lint(folder):
    problems, ids, card_titles = [], set(), {}
    leads_only = not live_ran(folder) and os.path.exists(os.path.join(folder, "leads.md")) and not os.path.exists(os.path.join(folder, "report.md"))
    if not leads_only and not live_ran(folder) and os.path.exists(os.path.join(folder, "report.md")):
        problems.append("report.md written but no live check ran (no open/launch line in any actions.log); write leads.md for a source-only run")
    files = [os.path.join(folder, f) for f in ("leads.md" if leads_only else "report.md", "coverage.md")]
    if not leads_only and os.path.exists(os.path.join(folder, "leads.md")): files.append(os.path.join(folder, "leads.md"))
    files += [os.path.join(folder, "modules", f) for f in sorted(os.listdir(os.path.join(folder, "modules")))] if os.path.isdir(os.path.join(folder, "modules")) else []
    for f in files:
        if not os.path.exists(f):
            problems.append("missing file: " + os.path.relpath(f, folder)); continue
        t = open(f, encoding="utf-8").read(); rel = os.path.relpath(f, folder)
        if EMOJI.search(t): problems.append("%s: emoji found" % rel)
        unquoted = re.sub(r'"[^"\n]*"|\u201c[^\u201d\n]*\u201d|`[^`\n]*`', "", t)  # the app's own words are not ours
        for w in BANNED:
            if re.search(r"\b" + re.escape(w), unquoted, re.I): problems.append("%s: banned phrase '%s'" % (rel, w))
        if os.path.basename(f) == "report.md":
            sk = re.search(r"^Skill: shingan-ui (\S+)\s*$", t, re.M)
            if not sk: problems.append("report.md: missing 'Skill: shingan-ui %s' line under the Run line" % VERSION)
            elif sk.group(1) != VERSION: problems.append("report.md: Skill: line says %s but the installed skill is %s; the run used a different copy" % (sk.group(1), VERSION))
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
        if os.path.basename(f) == "coverage.md": problems += coverage_problems(t)
    wf = os.path.join(folder, "workflows.md")
    wf_text = None
    if os.path.exists(wf):
        with open(wf, encoding="utf-8") as fh: wf_text = fh.read()
    plat = platform(folder)
    web, drive = plat == "web", plat in ("web", "android")
    if wf_text is not None: problems += workflow_problems(wf_text, WEB_EXTRA if drive else ())
    if drive:
        run = load_run(folder)
        problems += gate_problems(folder, wf_text, run, plat=plat)
        if not web and run is not None and (run.get("answers") or {}).get("backend_confirmed") != "yes":
            problems.append("run.json: an Android drive needs answers.backend_confirmed = yes (the user said the installed build uses a staging or test backend); run_state.py answer <folder> backend_confirmed yes")
        if web: problems += consistency_problems(folder)
        rtext = _read(os.path.join(folder, "report.md"))
        card_list = [c for f in files if os.path.exists(f) for c in cards(_read(f))]
        csv_ids = [r["id"] for r in csv.DictReader(open(os.path.join(folder, "findings.csv"), encoding="utf-8"))] if os.path.exists(os.path.join(folder, "findings.csv")) else []
        problems += replay_problems(folder, run, rtext, {c[0] for c in card_list}, csv_ids)
        problems += result_problems(folder, [rtext, _read(os.path.join(folder, "coverage.md"))], [c[1] for c in card_list])
        problems += round_problems(folder, rtext)
        problems += drive_problems(folder, [rtext, _read(os.path.join(folder, "coverage.md"))], [c[1] for c in card_list])
        if not web: problems += role_problems(folder) + android_form_problems(folder, _read(os.path.join(folder, "coverage.md")) or "", rtext or "", card_list)
        if not web: problems += logcat_problems(folder, [rtext, _read(os.path.join(folder, "coverage.md"))], [c[1] for c in card_list]) + layout_problems(folder, [rtext, _read(os.path.join(folder, "coverage.md"))], [c[1] for c in card_list])
        focused = bool(re.search(r"^Charter: \S", rtext, re.M)) or ((run or {}).get("answers") or {}).get("responsive_only") == "yes"
        if not web:  # on Android a module run is a Charter run, and it still has to say what is missing
            focused = replay_or_responsive(folder, rtext or "", run)
            problems += map_problems(folder, _read(os.path.join(folder, "coverage.md")) or "", rtext or "", run)
        problems += proof_problems(_read(os.path.join(folder, "coverage.md")), card_list, focused)
        if web: problems += coverage_log_problems(_read(os.path.join(folder, "coverage.md")) or "", _logs(folder))
        problems += data_problems(folder, run, [(os.path.relpath(f, folder), _read(f)) for f in files if os.path.exists(f)])
    csvp = os.path.join(folder, "findings.csv")
    if not os.path.exists(csvp):
        if not leads_only: problems.append("missing file: findings.csv")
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
