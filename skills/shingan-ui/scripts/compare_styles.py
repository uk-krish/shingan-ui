#!/usr/bin/env python3
"""Compare every captured screen and list what looks different where it should look the same.
Usage: python3 scripts/compare_styles.py shingan-ui/
Reads evidence/<module>/<screen>-checks-<width>.json (from page-checks.js), <screen>-states.json and
<screen>-console-network.log. Writes evidence/consistency.json and prints one plain line per result.
Style comparison uses the 1280 and 375 views; layout, leftovers and images use every width."""
import glob, json, os, re, sys
from collections import Counter, defaultdict

PROPS = {"fontFamily", "fontSize", "fontWeight", "lineHeight", "color", "radius"}
SIZED = {"button": {"height", "padding"}, "input": {"height"}, "icon": {"width", "height"}}
MIN_SCREENS, MAJORITY, ODD = 3, 0.6, 0.25
DESTRUCTIVE = re.compile(r"\b(delete|remove|destroy|discard|deactivate|revoke)\b", re.I)  # a danger button is styled apart on purpose
SYNONYMS = [("delete", "remove"), ("edit", "modify"), ("close", "dismiss"), ("add", "create"), ("search", "find"), ("cancel", "discard")]

def _load(path):
    with open(path, encoding="utf-8") as f: return json.load(f)

def _screens(root, skipped=None):
    """{screen id: {width: checks}} with screen id '<module>/<screen>'. A capture whose real browser width
    differs from its file name (the window lagged the resize) is left out and noted in `skipped`."""
    out = defaultdict(dict)
    for p in glob.glob(os.path.join(root, "evidence", "*", "*-checks-*.json")):
        m = re.match(r"(.+)-checks-(\d+)\.json$", os.path.basename(p))
        if not m: continue
        sid, width, data = "%s/%s" % (os.path.basename(os.path.dirname(p)), m.group(1)), int(m.group(2)), _load(p)
        real = (data.get("viewport") or [width])[0]
        if real != width:
            if skipped is not None: skipped.append("%s at %d (browser was %d wide)" % (sid, width, real))
            continue
        out[sid][width] = data
    return out

def _sid(path, suffix):
    return "%s/%s" % (os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-len(suffix)])

def style_mismatches(screens, width=1280):
    per = defaultdict(dict)  # (role, prop) -> {screen: most common value on that screen}
    for sid, views in screens.items():
        rows = [r for r in (views.get(width) or {}).get("styles", []) if not (r["role"] == "button" and DESTRUCTIVE.search(r.get("text", "")))]
        for role in {s["role"] for s in rows}:
            for prop in PROPS | SIZED.get(role, set()):
                vals = [str(s[prop]) for s in rows if s["role"] == role and prop in s]
                if prop == "lineHeight": vals = [v for v in vals if v not in ("normal", "0px")]  # keyword and zero cannot be compared with px
                if vals: per[(role, prop)][sid] = Counter(vals).most_common(1)[0][0]
    out = []
    for (role, prop), by in sorted(per.items()):
        n = len(by)
        if n < MIN_SCREENS: continue
        major, cnt = Counter(by.values()).most_common(1)[0]
        if cnt / n < MAJORITY: continue
        odd = [{"value": v, "screens": sorted(s for s, x in by.items() if x == v)} for v in sorted(set(by.values()) - {major})]
        odd = [o for o in odd if len(o["screens"]) == 1 or len(o["screens"]) / n <= ODD]
        if odd: out.append({"role": role, "prop": prop, "majority": major, "majority_screens": cnt, "odd": odd})
    return out

LAYOUT = (("cutOff", "cut_off"), ("brokenWords", "broken_words"), ("duplicateTitles", "duplicate_titles"), ("overlaps", "overlaps"))

def layout(screens):
    """Text cut off, broken in the middle of a word, shown as a title twice or drawn over other text, over every width of every screen."""
    seen = {}
    for sid, views in sorted(screens.items()):
        for w, data in sorted(views.items()):
            for src, key in LAYOUT:
                for it in (data.get("layout") or {}).get(src, []):
                    e = seen.setdefault((key, it["text"], it.get("why", it.get("other", ""))), dict(it, screens=[], widths=[]))
                    if sid not in e["screens"]: e["screens"].append(sid)
                    if w not in e["widths"]: e["widths"].append(w)
    return {key: [v for (k, *_), v in seen.items() if k == key] for _, key in LAYOUT}

def _lower_start(t):
    """A label that starts in a lowercase letter. Brand words (iPhone, eBay), addresses and numbers are not."""
    return bool(re.match(r"[a-z]", t)) and len(t) >= 3 and not t[1].isupper() and not re.search(r"[@/]", t)

def lowercase_labels(screens):
    seen = {}
    for sid, views in sorted(screens.items()):
        for data in views.values():
            for it in list(data.get("labels") or []) + [{"text": h["text"]} for h in data.get("headings") or []]:
                if _lower_start(it["text"]):
                    e = seen.setdefault(it["text"], {"text": it["text"], "screens": []})
                    if sid not in e["screens"]: e["screens"].append(sid)
    return sorted(seen.values(), key=lambda x: x["text"])

def variant_gaps(root):
    """Fields that only some options of a dropdown, radio group or tab row show (from variants.py)."""
    seen = {}
    for p in sorted(glob.glob(os.path.join(root, "evidence", "*", "*-variants.json"))):
        sid = _sid(p, "-variants.json")
        for g in _load(p):
            e = seen.setdefault((g["chooser"], g["field"]), dict(g, screens=[]))
            if sid not in e["screens"]: e["screens"].append(sid)
    return list(seen.values())

def role_gaps(root):
    """Android: which roles opened each screen, and controls only some of them have (files <screen>@<role>-<W>dp.xml from Device.probe).
    A screen every role opened is listed too: a role that sees what it should not is a problem that no difference shows."""
    import android_checks as ck
    from variants import gaps
    seen = defaultdict(lambda: defaultdict(set))
    for p in glob.glob(os.path.join(root, "evidence", "*", "*@*dp.xml")):
        m = re.match(r"(.+)@([a-z0-9-]+)-\d+dp\.xml$", os.path.basename(p))
        if not m: continue
        with open(p, encoding="utf-8") as f: seen[m.group(1)][m.group(2)] |= ck.control_names(f.read())
    roles = sorted({r for by in seen.values() for r in by}); out = []
    if len(roles) < 2: return out
    for s in sorted(seen):
        by = {r: seen[s][r] for r in roles if r in seen[s]}
        out.append({"screen": s, "what": "screen", "text": s, "has": list(by), "lacks": [r for r in roles if r not in by]})
        out += [{"screen": s, "what": "control", "text": g["field"], "has": g["has"], "lacks": g["lacks"]} for g in gaps(by)]
    return out

def scale(screens):
    """Too many type sizes, families or weights over all screens, and sizes 1px apart that are both used on 3+ screens."""
    sizes, fams, weights = defaultdict(set), set(), set()
    for sid, views in screens.items():
        for st in (views.get(1280) or {}).get("styles", []):
            m = re.match(r"([\d.]+)px", str(st.get("fontSize", "")))
            if m: sizes[float(m.group(1))].add(sid)
            if st.get("fontFamily"): fams.add(str(st["fontFamily"]).split(",")[0].strip(" \"'").lower())
            if st.get("fontWeight"): weights.add(str(st["fontWeight"]))
    out = []
    for name, vals, limit in (("text sizes", sorted(sizes), 7), ("font families", sorted(fams), 2), ("font weights", sorted(weights), 4)):
        if len(vals) > limit: out.append({"kind": name, "count": len(vals), "limit": limit, "values": [str(v) for v in vals]})
    close = [[a, b] for a in sizes for b in sizes if b - a == 1 and len(sizes[a]) >= 3 and len(sizes[b]) >= 3]
    if close: out.append({"kind": "sizes 1px apart", "count": len(close), "limit": 0, "values": ["%gpx and %gpx" % tuple(c) for c in sorted(close)]})
    return out

def _rgb(c):
    m = re.match(r"rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)", c or "")
    if not m or (m.group(4) is not None and float(m.group(4)) == 0): return None
    return tuple(int(m.group(i)) for i in (1, 2, 3))

def near_colors(screens):
    cols = sorted({s[k] for v in screens.values() for s in (v.get(1280) or {}).get("styles", []) for k in ("color", "bg") if _rgb(s.get(k))})
    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            d = sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5
            if 0 < d <= 12: pairs.append([a, b])
    return pairs[:10]

def _collect(screens, pick, key):
    """Merge items from every width of every screen, de-duplicated by key, with the screens they were seen on."""
    seen = {}
    for sid, views in sorted(screens.items()):
        for data in views.values():
            for item in pick(data):
                k = key(item); e = seen.setdefault(k, dict(item, screens=[]))
                if sid not in e["screens"]: e["screens"].append(sid)
    return list(seen.values())

def _case(label):
    words = [w for w in re.findall(r"[A-Za-z]+", label)]
    if len(words) < 2: return None
    if all(w.isupper() for w in words): return "UPPER CASE"
    if all(w[0].isupper() for w in words if len(w) > 3): return "Title Case" if words[1][0].isupper() else "Sentence case"
    return "Sentence case" if words[0][0].isupper() else None

def capitalization(screens):
    labels = {s["text"] for v in screens.values() for s in (v.get(1280) or {}).get("styles", []) if s["role"] == "button" and s.get("text")}
    styles = defaultdict(list)
    for l in sorted(labels):
        c = _case(l)
        if c: styles[c].append(l)
    big = {k: v[:5] for k, v in styles.items() if len(v) >= 2}
    return big if len(big) > 1 else {}

def synonyms(screens):
    labels = sorted({s["text"] for v in screens.values() for s in (v.get(1280) or {}).get("styles", []) if s["role"] in ("button", "link") and s.get("text")})
    first = defaultdict(list)
    for l in labels: first[l.split()[0].lower()].append(l)
    return [{"words": [a, b], "examples": [first[a][0], first[b][0]]} for a, b in SYNONYMS if first.get(a) and first.get(b)]

def _date_kind(d):
    if re.match(r"\d{4}-\d{2}-\d{2}$", d): return "year-month-day"
    if re.match(r"\d", d): return "day/month/year numbers" if re.match(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}$", d) else "day month-name year"
    return "month-name day, year"

def _money_kind(m):
    sym = re.match(r"(₹|Rs\.?|INR|\$|€|£)", m)
    sym = sym.group(1).rstrip(".") if sym else re.search(r"(INR|USD|EUR)", m).group(1)
    dec = re.search(r"\.(\d+)", m)
    return "%s, %s" % (sym, "%d decimals" % len(dec.group(1)) if dec else "no decimals")

def _kinds(screens, field, kind):
    out = defaultdict(list)
    for sid, views in sorted(screens.items()):
        for data in views.values():
            for x in data.get("formats", {}).get(field, []):
                k = kind(x)
                if x not in out[k]: out[k].append(x)
    return {k: v[:3] for k, v in out.items()} if len(out) > 1 else {}

def states(root):
    hover, focus = [], []
    for p in sorted(glob.glob(os.path.join(root, "evidence", "*", "*-states.json"))):
        sid, rows = _sid(p, "-states.json"), _load(p)
        for role in sorted({r["role"] for r in rows}):
            rr = [r for r in rows if r["role"] == role]
            no = [r["text"] for r in rr if not r["hover_changed"]]
            if no and len(no) < len(rr): hover.append({"role": role, "no_hover": no, "with_hover": len(rr) - len(no), "screens": [sid]})
        focus += [{"role": r["role"], "text": r["text"], "screen": sid} for r in rows if not r["focus_visible"]]
    return hover, focus

def dead_links(root):
    seen = {}
    for p in sorted(glob.glob(os.path.join(root, "evidence", "*", "*-console-network.log"))):
        sid = _sid(p, "-console-network.log")
        with open(p, encoding="utf-8") as f:
            for m in re.finditer(r"^deadlink (\d+) (\S+)", f.read(), re.M):
                e = seen.setdefault(m.group(2), {"status": m.group(1), "url": m.group(2), "screens": []})
                if sid not in e["screens"]: e["screens"].append(sid)
    return list(seen.values())

def style_all(sc):
    """Style differences at 1280, plus those that show only at 375 (a difference seen at both widths is listed once)."""
    wide = style_mismatches(sc); same = {(m["role"], m["prop"], json.dumps(m["odd"], sort_keys=True)) for m in wide}
    return wide + [dict(m, width=375) for m in style_mismatches(sc, 375) if (m["role"], m["prop"], json.dumps(m["odd"], sort_keys=True)) not in same]

def axe_violations(root):
    """One row per broken axe rule, with the screens it was seen on."""
    got = {}
    for d, _, files in os.walk(os.path.join(root, "evidence")):
        for f in sorted(files):
            if not f.endswith("-axe.json"): continue
            for v in json.load(open(os.path.join(d, f), encoding="utf-8")):
                row = got.setdefault(v["rule"], {"text": v["rule"], "impact": v["impact"], "help": v["help"], "screens": [], "targets": []})
                row["screens"].append("%s/%s" % (os.path.basename(d), f[:-len("-axe.json")])); row["targets"] += v["targets"][:2]
    return [got[k] for k in sorted(got)]

def compare(root):
    skipped = []; sc = _screens(root, skipped)
    hover, focus = states(root)
    lefts = _collect(sc, lambda d: d.get("leftovers", []), lambda i: (i["match"], i["text"]))
    return {
        "screens": len(sc),
        "skipped_views": sorted(skipped),
        "has_1280": any(1280 in v for v in sc.values()),
        "style_mismatches": style_all(sc),
        "near_colors": near_colors(sc),
        **layout(sc),
        "scale": scale(sc),
        "failed_fonts": [{"family": i["family"], "screens": i["screens"]} for i in _collect(sc, lambda d: [{"family": f} for f in d.get("fonts", {}).get("failed", [])], lambda i: i["family"])],
        "leftovers": lefts,
        "broken_images": [{"id": i["id"], "screens": i["screens"]} for i in _collect(sc, lambda d: d.get("images", {}).get("broken", []), lambda i: i["id"])],
        "stretched_images": _collect(sc, lambda d: d.get("images", {}).get("stretched", []), lambda i: i["id"]),
        "capitalization": capitalization(sc),
        "lowercase_labels": lowercase_labels(sc),
        "variant_gaps": variant_gaps(root),
        "role_gaps": role_gaps(root),
        "axe_violations": axe_violations(root),
        "year_ranges": _collect(sc, lambda d: d.get("yearLists", []), lambda i: (i["label"], i["first"], i["last"])),
        "synonyms": synonyms(sc),
        "date_formats": _kinds(sc, "dates", _date_kind),
        "money_formats": _kinds(sc, "money", _money_kind),
        "hover_gaps": hover,
        "no_focus": focus,
        "dead_links": dead_links(root),
    }

def lines(r):
    out = ["%s%s %s: %s on %d screens; %s" % (("(at 375 px) " if m.get("width") == 375 else ""), m["role"], m["prop"], m["majority"], m["majority_screens"],
           "; ".join("%s on %s" % (o["value"], ", ".join(o["screens"])) for o in m["odd"])) for m in r["style_mismatches"]]
    out += ["near-duplicate colours: %s and %s" % tuple(p) for p in r["near_colors"]]
    at = lambda x: "%s at %s px" % (", ".join(x["screens"]), ", ".join(str(w) for w in x["widths"]))
    out += ["label starts in lowercase: '%s' on %s" % (x["text"], ", ".join(x["screens"])) for x in r["lowercase_labels"]]
    out += ["'%s' shows for %s but not for %s in '%s' on %s" % (x["field"], ", ".join(x["has"]), ", ".join(x["lacks"]), x["chooser"], ", ".join(x["screens"])) for x in r["variant_gaps"]]
    out += ["year list '%s': %d to %d on %s; does this range fit what the field is for?" % (x["label"], x["first"], x["last"], ", ".join(x["screens"])) for x in r["year_ranges"]]
    out += ["control '%s' on '%s': %s, not %s" % (x["text"], x["screen"], ", ".join(x["has"]), ", ".join(x["lacks"])) if x["what"] == "control" else
            "screen '%s' was opened by %s" % (x["text"], "%s, not by %s" % (", ".join(x["has"]), ", ".join(x["lacks"])) if x["lacks"] else "every role (%s); should each of them see it?" % ", ".join(x["has"])) for x in r["role_gaps"]]
    out += ["accessibility rule %s (%s): %s on %s; at %s" % (x["text"], x["impact"], x["help"], ", ".join(x["screens"]), ", ".join(x["targets"][:3])) for x in r["axe_violations"]]
    out += ["text cut off: '%s' (%s) on %s" % (x["text"], x["why"], at(x)) for x in r["cut_off"]]
    out += ["word broken in the middle: '%s' on %s" % (x["text"], at(x)) for x in r["broken_words"]]
    out += ["the same title twice: '%s' (%s) on %s" % (x["text"], x["where"], at(x)) for x in r["duplicate_titles"]]
    out += ["text drawn over text: '%s' and '%s' on %s" % (x["text"], x["other"], at(x)) for x in r["overlaps"]]
    out += ["too many %s: %d (limit %d): %s" % (x["kind"], x["count"], x["limit"], ", ".join(x["values"])) if x["limit"] else
            "type sizes 1px apart, both used on 3+ screens: %s" % ", ".join(x["values"]) for x in r["scale"]]
    out += ["font failed to load: %s on %s" % (f["family"], ", ".join(f["screens"])) for f in r["failed_fonts"]]
    out += ["leftover text '%s' in \"%s\" on %s" % (l["match"], l["text"], ", ".join(l["screens"])) for l in r["leftovers"]]
    out += ["broken image %s on %s" % (i["id"], ", ".join(i["screens"])) for i in r["broken_images"]]
    out += ["stretched image %s (natural %s, shown %s) on %s" % (i["id"], i["natural"], i["shown"], ", ".join(i["screens"])) for i in r["stretched_images"]]
    if r["capitalization"]: out.append("button capitals mixed: " + "; ".join("%s (%s)" % (k, ", ".join(v)) for k, v in sorted(r["capitalization"].items())))
    out += ["same action, two names: %s / %s (%s)" % (s["words"][0], s["words"][1], ", ".join(s["examples"])) for s in r["synonyms"]]
    for key, what in (("date_formats", "dates"), ("money_formats", "money")):
        if r[key]: out.append("%s in different formats: %s" % (what, "; ".join("%s (%s)" % (k, ", ".join(v)) for k, v in sorted(r[key].items()))))
    out += ["no hover change on %s: %s (%d others change) on %s" % (h["role"], ", ".join(h["no_hover"]), h["with_hover"], ", ".join(h["screens"])) for h in r["hover_gaps"]]
    out += ["no visible focus on %s '%s' on %s" % (f["role"], f["text"], f["screen"]) for f in r["no_focus"]]
    out += ["dead link %s %s on %s" % (d["status"], d["url"], ", ".join(d["screens"])) for d in r["dead_links"]]
    out += ["skipped capture %s; capture it again" % v for v in r["skipped_views"]]
    if r["screens"] and not r["has_1280"]: out.append("no 1280 captures found, so styles were not compared; capture at 1280")
    return out

def main(root):
    r = compare(root)
    os.makedirs(os.path.join(root, "evidence"), exist_ok=True)
    with open(os.path.join(root, "evidence", "consistency.json"), "w", encoding="utf-8") as f: json.dump(r, f, indent=1, ensure_ascii=False)
    ls = lines(r) or ["no consistency problems found across %d screens" % r["screens"]]
    return ls

if __name__ == "__main__":
    for l in main(sys.argv[1]): print(l)
