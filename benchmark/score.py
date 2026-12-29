#!/usr/bin/env python3
"""Measure Shingan UI on the planted-bug app. Usage:
  python3 benchmark/score.py [--runs 3] [--out benchmark/results.md]      run the scripted checks N times and score them
  python3 benchmark/score.py --findings <folder>/findings.csv             score an agent run's findings against planted.json
Scripted checks = probe_page.py + compare_styles.py. A flag that maps to no planted bug is a false alarm."""
import csv, functools, glob, http.server, json, os, re, sys, tempfile, threading, time
from urllib.parse import urlparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "shingan-ui", "scripts"))
PLANTED = json.load(open(os.path.join(HERE, "planted.json"), encoding="utf-8"))
PAGES = ("index", "list", "form", "cards", "leave", "alerts", "inbox", "review", "letter", "attendance")
DRIVEN = ("save", "save-ok", "items", "items-ok")  # screens for the scripted drill, not probed

def jl(path):
    with open(path, encoding="utf-8") as f: return json.load(f)

def flags(out):
    """[(key, detail)] from the files the scripts wrote under <out>/evidence/main."""
    ev, fl = os.path.join(out, "evidence", "main"), []
    for pg in PAGES:
        hs = [h["level"] for h in jl(os.path.join(ev, pg + "-headings.json"))]
        if any(b > a + 1 for a, b in zip(hs, hs[1:])): fl.append(("heading_jump:" + pg, "h%s" % hs))
        for f in glob.glob(os.path.join(ev, pg + "-checks-*.json")):
            d = jl(f); pr = d["probe"]
            for s in pr["small"]: fl.append(("small:" + s.rsplit(" ", 1)[0], s))
            if pr["noName"]: fl.append(("noname:" + pg, str(pr["noName"])))
            if pr["imgNoAlt"]: fl.append(("noalt:" + pg, "%d images" % pr["imgNoAlt"]))
            if pr["pageOverflow"] > 0: fl.append(("overflow:" + pg, "%spx" % pr["pageOverflow"]))
            for c in pr["contrastFails"]: fl.append(("contrast:%s:%s" % (c["sample"], pg), "ratio %s" % c["ratio"]))
        for l in open(os.path.join(ev, pg + "-console-network.log"), encoding="utf-8"):
            l = l.strip()
            if l.startswith("deadlink"): fl.append(("deadlink:" + urlparse(l.split()[-1]).path, l))
            elif l.startswith("console error: Failed to load"): continue  # the matching `response` line says which file
            elif l.startswith("console error:"): fl.append(("console:" + l[15:].split(":")[0], l))
            elif l.startswith(("response", "otherhost")): fl.append((l.split()[0] + ":" + urlparse(l.split()[-1]).path, l))
    c = jl(os.path.join(out, "evidence", "consistency.json"))
    for m in c["style_mismatches"]: fl.append(("style:" + m["prop"], "%s odd: %s" % (m["role"], json.dumps(m["odd"]))))
    for k in ("near_colors", "scale", "capitalization", "synonyms", "failed_fonts", "money_formats", "no_focus"):
        if c.get(k): fl.append((k, json.dumps(c[k])[:120]))
    if c["date_formats"] and len(c["date_formats"]) > 1: fl.append(("dates", json.dumps(c["date_formats"])))
    for h in c["hover_gaps"]: fl.append(("nohover:" + ", ".join(h["no_hover"]), json.dumps(h)))
    for x in c["leftovers"]: fl.append(("leftover:" + x["match"], x["text"]))
    for x in c["stretched_images"]: fl.append(("stretched:" + x["id"], json.dumps(x)))
    for x in c["broken_images"]: fl.append(("brokenimg:" + x["id"], json.dumps(x)))
    for x in c.get("cut_off", []): fl.append(("cutoff:" + x["text"], json.dumps(x)))
    for x in c.get("broken_words", []): fl.append(("midword:" + x["text"], json.dumps(x)))
    for x in c.get("duplicate_titles", []): fl.append(("duptitle:" + x["text"].lower(), json.dumps(x)))
    for x in c.get("overlaps", []): fl.append(("overlap:" + x["text"], json.dumps(x)))
    for x in c.get("axe_violations", []): fl.append(("axe:" + x["text"], json.dumps(x)[:200]))
    for pg, check in re.findall(r" drive:([a-z-]+) s1 ([a-z-]+) -> [^\n]*\[problem\]", open(os.path.join(ev, "actions.log"), encoding="utf-8").read()):
        fl.append(("drive:%s:%s" % (pg, check), ""))
    for x in c.get("variant_gaps", []): fl.append(("variantgap:" + x["field"], json.dumps(x)))
    for x in c.get("year_ranges", []): fl.append(("years:" + x["label"], json.dumps(x)))
    for x in c.get("lowercase_labels", []): fl.append(("lowercase:" + x["text"], json.dumps(x)))
    return fl

def score(fl):
    bugs = [b for b in PLANTED["bugs"] if b["how"] == "script"]
    sig = {s: b["id"] for b in bugs for s in b["signals"]}
    found = {sig[k] for k, _ in fl if k in sig}
    false = sorted({(k, d) for k, d in fl if k not in sig})
    hits = [c["id"] for c in PLANTED["controls"] for k, d in fl
            if c["key_prefix"] and any(k.startswith(p) for p in c["key_prefix"]) and c["detail_has"] in d]
    return found, false, sorted(set(hits)), len(bugs)

def run_once(app=None):
    from playwright.sync_api import sync_playwright  # noqa: F401  (probe_page needs it)
    import probe_page, compare_styles
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=app or os.path.join(HERE, "app")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = tempfile.mkdtemp(prefix="shingan-bench-"); ev = os.path.join(out, "evidence", "main"); os.makedirs(ev)
    t0 = time.time()
    for pg in PAGES: probe_page.capture("http://127.0.0.1:%d/%s.html" % (srv.server_port, pg), ev, pg)
    import variants; variants.capture("http://127.0.0.1:%d/leave.html" % srv.server_port, ev, "leave")
    import drive_checks
    for pg in DRIVEN: drive_checks.run("http://127.0.0.1:%d/%s.html" % (srv.server_port, pg), ev, "drive:" + pg, 1)
    t1 = time.time(); lines = compare_styles.main(out); t2 = time.time(); srv.shutdown()
    read = os.path.getsize(os.path.join(ev, "actions.log")) + sum(len(l) + 1 for l in lines) + sum(os.path.getsize(f) for f in glob.glob(os.path.join(ev, "*-console-network.log")))
    miscount = []  # the log line counts inputs with no visible text as "unlabeled"; the real list is probe.noName
    for pg in PAGES:
        said = max(int(m) for m in re.findall(r"probe /%s.html \d+px: \d+ small targets?, (\d+) unlabeled" % pg, open(os.path.join(ev, "actions.log")).read()))
        real = len(jl(os.path.join(ev, pg + "-checks-375.json"))["probe"]["noName"])
        if said != real: miscount.append("%s: log says %d, probe finds %d" % (pg, said, real))
    return out, {"miscount": miscount, "probe_s": round(t1 - t0, 1), "compare_s": round(t2 - t1, 1), "text_bytes": read}

def agent(path):
    fs = list(csv.DictReader(open(path, encoding="utf-8")))
    bugs = [b for b in PLANTED["bugs"] if b["how"] == "agent"]
    text = lambda r: (r.get("title", "") + " " + r.get("what", "") + " " + " ".join(str(v) for v in r.values())).lower()
    found = {b["id"] for b in bugs for r in fs if sum(k in text(r) for k in b["keywords"]) >= 2}
    ctrl = [c["id"] for c in PLANTED["controls"] if c["agent_words"] for r in fs if any(w in r.get("title", "").lower() for w in c["agent_words"])]
    print("agent bugs found: %d of %d (%s)" % (len(found), len(bugs), ", ".join(sorted(found)) or "none"))
    print("controls wrongly reported:", sorted(set(ctrl)) or "none")
    print("findings that match no planted bug (check by hand):", sum(1 for r in fs if not any(sum(k in text(r) for k in b["keywords"]) >= 2 for b in bugs)))

def main(argv):
    if "--findings" in argv: return agent(argv[argv.index("--findings") + 1])
    n = int(argv[argv.index("--runs") + 1]) if "--runs" in argv else 3
    res = []
    for i in range(n):
        out, t = run_once(); found, false, hits, m = score(flags(out)); res.append((found, false, hits, m, t))
    m = res[0][3]; same = all(r[0] == res[0][0] and r[1] == res[0][1] for r in res)
    miss = sorted(b["id"] for b in PLANTED["bugs"] if b["how"] == "script" and b["id"] not in res[0][0])
    L = ["# Shingan UI benchmark: scripted checks", "", "App: `%s`. Runs: %d. Same result every run: %s." % (PLANTED["app"], n, "yes" if same else "NO"), "",
         "| Measure | Result |", "|---|---|",
         "| Planted bugs the scripts can see | %d |" % m,
         "| Found by the scripts | **%d of %d** (%s) |" % (len(res[0][0]), m, ", ".join(sorted(res[0][0]))),
         "| Missed | %s |" % (", ".join(miss) or "none"),
         "| False alarms (a flag that maps to no planted bug) | **%d** |" % len(res[0][1]),
         "| Correct controls wrongly flagged | %s |" % (", ".join(res[0][2]) or "none"),
         "| Log line `unlabeled control` vs the real list | %s |" % ("; ".join(res[0][4]["miscount"]) or "same"),
         "| Bugs only an agent can find (not measured here) | %d |" % sum(1 for b in PLANTED["bugs"] if b["how"] == "agent"),
         "| Time, %d pages probed and %d screens drilled | %s s |" % (len(PAGES), len(DRIVEN), ", ".join(str(r[4]["probe_s"]) for r in res)),
         "| Time, cross-page compare | %s s |" % ", ".join(str(r[4]["compare_s"]) for r in res),
         "| Text an agent reads from these files | %d bytes (a count of bytes, not tokens) |" % res[0][4]["text_bytes"], ""]
    if res[0][1]: L += ["## False alarms", "", "| Flag | Detail |", "|---|---|"] + ["| `%s` | %s |" % (k, d.replace("|", "/")[:110]) for k, d in res[0][1]] + [""]
    L += ["Not measured: the agent's own driving (clicks, wrong input, workflow bugs). Score an agent run with `python3 benchmark/score.py --findings <folder>/findings.csv`."]
    txt = "\n".join(L) + "\n"; o = argv[argv.index("--out") + 1] if "--out" in argv else None
    if o: open(o, "w", encoding="utf-8").write(txt)
    print(txt)

if __name__ == "__main__": main(sys.argv[1:])
