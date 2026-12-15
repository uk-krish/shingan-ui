#!/usr/bin/env python3
"""Scan Android source (XML layouts/drawables, Kotlin/Java Compose) for the bugs in references/android-catalog.json.
Usage: python3 scripts/android_scan.py <project_root> > hits.json
Every hit is Suspected: a code pattern is a reason to look, not proof. build/, .gradle/ and node_modules/ are skipped."""
import bisect, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "..", "references", "android-catalog.json")
SKIP = {"build", ".gradle", "node_modules", ".git", ".idea", "generated", "out", "third_party", "vendor", "libs", ".dart_tool", "Pods", ".symlinks"}

def glob_re(g):
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i): out += "(?:.*/)?"; i += 3
        elif g[i] == "*": out += "[^/]*"; i += 1
        else: out += re.escape(g[i]); i += 1
    return re.compile("^" + out + "$")

def detect(root):
    """Frameworks present in a project folder: flutter, react-native, capacitor, native. Empty set when none is recognised."""
    found, gradle = set(), False
    if any(n.startswith("capacitor.config") for n in os.listdir(root)): found.add("capacitor")
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if "pubspec.yaml" in names and re.search(r"^\s*flutter:|sdk:\s*flutter", open(os.path.join(d, "pubspec.yaml"), errors="replace").read(), re.M): found.add("flutter")
        if "package.json" in names and re.search(r'"react-native"\s*:', open(os.path.join(d, "package.json"), errors="replace").read()): found.add("react-native")
        if any(n in ("build.gradle", "build.gradle.kts", "AndroidManifest.xml") for n in names): gradle = True
    if gradle and not found & {"flutter", "react-native"}: found.add("native")
    return found

def args_of(text, i, cap=4000):
    """Text inside the parentheses that open at text[i]. Empty when they do not close within cap characters."""
    depth = 0
    for j in range(i, min(len(text), i + cap)):
        c = text[j]
        if c == "(": depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0: return text[i + 1:j]
    return ""

def top_level(args):
    out, depth = [], 0
    for c in args:
        if c == "(": depth += 1
        elif c == ")": depth = max(0, depth - 1)
        elif depth == 0: out.append(c)
    return "".join(out)

def ancestors(text, i, cap=6000, limit=4):
    """Enclosing calls of the widget at text[i], nearest first, as (name, text of its arguments before i)."""
    out, depth, j = [], 0, i - 1
    while j >= max(0, i - cap) and len(out) < limit:
        c = text[j]
        if c == ")": depth += 1
        elif c == "(":
            if depth: depth -= 1
            else:
                k = j
                while k > 0 and (text[k - 1].isalnum() or text[k - 1] in "_."): k -= 1
                out.append((text[k:j], text[j + 1:i]))
        j -= 1
    return out

ROUND = re.compile(r"BorderRadius\.|RoundedRectangleBorder|StadiumBorder|CircleBorder|Radius\.circular|BoxShape\.circle")
CLIPPED = re.compile(r"clipBehavior:\s*Clip\.(?:antiAlias|hardEdge|antiAliasWithSaveLayer)")
PASS_THROUGH = {"Padding", "Center", "SizedBox", "Align", "Expanded", "Flexible", "Positioned", "Semantics", "Tooltip"}
LAYOUT = {"Column", "Row", "ListView", "Stack", "Wrap", "Flex", "Scaffold", "ListTile"}

def dart_round_context(text, i):
    for name, before in ancestors(text, i):
        if name in PASS_THROUGH: continue
        if name in ("ClipRRect", "ClipOval", "ClipPath"): return False
        if name in LAYOUT or name == "" or CLIPPED.search(before): return False
        if name == "Card": return True   # Card is rounded by default and does not clip ink unless clipBehavior is set
        return bool(ROUND.search(before))
    return False

def keep_dart(entry, m, text, ctx):
    i, a = entry["id"], args_of(text, m.end() - 1) if m.group(0).endswith("(") else ""
    if i == "F01": return bool(re.search(r"onTap|onPressed", a)) and not re.search(r"borderRadius:|customBorder:|shape:", top_level(a)) and (dart_round_context(text, m.start()) or bool(ROUND.search(top_level(a))))
    if i == "F02": return bool(re.search(r"Radius\.circular\(\s*(?:[2-9]\d|\d{3})|StadiumBorder|BorderRadius\.circular\(\s*[1-9]\d", text))
    if i == "F03":
        c = re.search(r"child:\s*Container\(", a)
        if not c: return False
        ca = args_of(a, c.end() - 1)
        fill = re.compile(r"(?<![A-Za-z])color:(?!\s*(?:const\s+)?Colors\.transparent)")
        b = re.search(r"BoxDecoration\(", ca)
        return bool(fill.search(top_level(ca)) or (b and fill.search(top_level(args_of(ca, b.end() - 1)))))
    if i == "F10": return True
    if i == "F04": return not re.search(r"tooltip:|semanticLabel", a) and not any(n in ("Tooltip", "Semantics") for n, _ in ancestors(text, m.start(), limit=5))
    if i == "F05": return "onTap" in a and bool(re.search(r"child:\s*(?:Container|Text|Icon|Image)\(", a)) and "InkWell(" not in a
    if i == "F06":
        v = [g for g in m.groups() if g]
        return not v or any(float(g) < 48 for g in v)
    if i == "F09":
        start = max(text.rfind(k, 0, m.start()) for k in ("\nclass ", "\nabstract class ", "\nfinal class ", "\nbase class ")) + 1
        nxt = re.search(r"\n(?:abstract\s+|final\s+)?class\s", text[m.end():])
        body = text[start:m.end() + nxt.start()] if nxt else text[start:]
        var = re.search(r"(\w+)\s*=\s*$", text[text.rfind("\n", 0, m.start()) + 1:m.start()])
        return bool(var) and (var.group(1) + ".dispose(") not in body.replace(" ", "")
    if i == "F11": return ctx.get("go_router", False)
    if i == "F12":
        if m.group(0).startswith(".when"): return "data:" in a and "loading:" in a and not re.search(r"\berror:", a)
        return not re.search(r"hasError|\.error\b|initialData:", a)
    if i == "F13": return bool(re.search(r"canPop:\s*false", a)) and "onPopInvoked" not in a
    if i == "F08": return ctx.get("dark_theme", False) and bool(re.search(r"(?<![A-Za-z])(?:backgroundColor|color):\s*(?:const\s+)?(?:Colors\.white\b|Color\(0xFFFFFFFF\))", top_level(a)))
    return True

def keep(entry, m, text, has_night, ctx=None):
    if entry["framework"] == "flutter": return keep_dart(entry, m, text, ctx or {})
    i = entry["id"]
    if i == "A01" and m.group(0).startswith(".background"):
        before = text[max(0, m.start() - 300):m.start()]
        return ".clip(" not in m.group(0) and ".clip(" not in before[before.rfind("Modifier"):]
    if i == "A02": return "<corners" in text
    if i == "A04": return m.group(1) != m.group(2)
    if i == "A05":
        v = next((g for g in m.groups() if g), None)
        return v is not None and int(v) < 48
    if i == "A09": return not has_night
    return True

def scan(root, catalog_path=None):
    catalog = json.load(open(catalog_path or CATALOG))
    frameworks = detect(root)
    pats = [(e, [glob_re(g) for g in e["globs"]], re.compile(e["pattern"])) for e in catalog if e["pattern"] and (e["framework"] != "flutter" or "flutter" in frameworks)]
    files, has_night = [], False
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        has_night = has_night or any(x.endswith("-night") or x.startswith("values-night") for x in dirs)
        files += [os.path.join(d, n) for n in names if n.endswith((".xml", ".kt", ".java", ".dart")) and not n.endswith((".g.dart", ".freezed.dart"))]
    dart_dark, dart_router = {}, {}
    def app_root(f):
        d = os.path.dirname(f)
        while True:
            if os.path.exists(os.path.join(d, "pubspec.yaml")) or d in (root, os.path.dirname(d)): return d
            d = os.path.dirname(d)
    for f in files:
        if f.endswith(".dart"):
            t = open(f, encoding="utf-8", errors="replace").read()
            if re.search(r"darkTheme:|ThemeMode\.", t): dart_dark[app_root(f)] = True
            if "package:go_router/" in t: dart_router[app_root(f)] = True
    hits, seen = [], set()
    for f in sorted(files):
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        text = open(f, encoding="utf-8", errors="replace").read()
        lines = text.splitlines()
        starts = [0] + [k + 1 for k, c in enumerate(text) if c == "\n"]
        for e, globs, rx in pats:
            if not any(g.match(rel) for g in globs): continue
            for m in rx.finditer(text):
                if not keep(e, m, text, has_night, {"dark_theme": dart_dark.get(app_root(f), False), "go_router": dart_router.get(app_root(f), False)}): continue
                line = bisect.bisect_right(starts, m.start())
                if (e["id"], f, line) in seen: continue
                seen.add((e["id"], f, line))
                hits.append(dict(id=e["id"], name=e["name"], file=f, line=line, snippet=(lines[line - 1].strip() if e["framework"] == "flutter" else m.group(0).strip().splitlines()[0])[:120],
                                 severity=e["severity"], type=e["type"], confidence="Suspected"))
    return hits

if __name__ == "__main__":
    fw = detect(sys.argv[1])
    print("frameworks: %s" % (", ".join(sorted(fw)) or "none recognised"), file=sys.stderr)
    for f in sorted(fw & {"react-native", "capacitor"}): print("%s: no source rules yet; live checks only" % f, file=sys.stderr)
    json.dump(scan(sys.argv[1]), sys.stdout, indent=1)
