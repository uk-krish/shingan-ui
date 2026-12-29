#!/usr/bin/env python3
"""Live checks on what android_device.py captured: a uiautomator dump (XML) and screenshots.
touch_target and no_label read the dump; pressed_corners compares a normal and a pressed screenshot of one control."""
import html, re
import xml.etree.ElementTree as ET

def _bounds(node):
    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", ""))
    return tuple(int(x) for x in m.groups()) if m else None

def _clickable(xml_text):
    return [n for n in ET.fromstring(xml_text).iter("node") if n.get("clickable") == "true" and _bounds(n)]

def touch_target(dump_xml, density):
    hits = []
    for n in _clickable(dump_xml):
        l, t, r, b = _bounds(n)
        size = min(r - l, b - t) / density
        if size < 48: hits.append(dict(check="touch_target", resource_id=n.get("resource-id", ""), bounds=(l, t, r, b), size_dp=size))
    return hits

def _has_label(node):
    return any(x.get("text") or x.get("content-desc") for x in node.iter("node"))

def no_label(dump_xml):
    return [dict(check="no_label", resource_id=n.get("resource-id", ""), bounds=_bounds(n)) for n in _clickable(dump_xml) if not _has_label(n)]

def layout(dump_xml, width, height):
    """Text cut off by the screen edge or by a parent that does not scroll, and the same title twice in the top third.
    shortcut: a row inside a scrollable parent may peek on purpose, so it is skipped; the agent judges those by eye."""
    cut, tops = [], {}
    def walk(n, parent_b, scrolls):
        b, text = _bounds(n), (n.get("text") or "").strip()
        if text and b and b[2] > b[0] and not scrolls:
            l, t, r, _ = b
            if (r > width + 1 and l < width - 1) or (l < -1 and r > 1) or (parent_b and r > parent_b[2] + 1 and l < parent_b[2] - 1):
                cut.append(dict(check="cut_off", text=text[:40], bounds=b))
            if 1 < len(text) <= 40 and b[1] < height / 3 and n.get("clickable") != "true" and not n.get("_in_click"): tops.setdefault(text.lower(), []).append(text)
        for c in n.findall("node"):
            if n.get("clickable") == "true": c.set("_in_click", "1")
            walk(c, b or parent_b, scrolls or n.get("scrollable") == "true")
    walk(ET.fromstring(dump_xml), None, False)
    return dict(cut_off=cut, double_titles=[dict(check="double_title", text=v[0]) for v in tops.values() if len(v) > 1])

def texts(dump_xml):
    """Every text and content description on the screen (the fields and buttons a form shows)."""
    return {(n.get("text") or n.get("content-desc") or "").strip() for n in ET.fromstring(dump_xml).iter("node")} - {""}

def control_names(dump_xml):
    """What each control on the screen is called: its own text or description, else the first one inside it."""
    out = set()
    for n in _clickable(dump_xml):
        t = next((x.get("text") or x.get("content-desc") for x in n.iter("node") if (x.get("text") or x.get("content-desc") or "").strip()), None)
        if t: out.add(t.strip()[:40])
    return out

def years(dump_xml):
    """({years}, box around them) for a list of years on the screen; an empty set when fewer than three are shown."""
    hits = [(int(t), _bounds(n)) for n in ET.fromstring(dump_xml).iter("node") for t in [(n.get("text") or n.get("content-desc") or "").strip()]
            if re.fullmatch(r"(19|20|21)\d\d", t) and _bounds(n)]
    if len({y for y, _ in hits}) < 3: return set(), None
    bs = [b for _, b in hits]
    return {y for y, _ in hits}, (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))

def lowercase_labels(dump_xml):
    """Texts that start in a lowercase letter. shortcut: same rule as compare_styles._lower_start, kept apart so each script stands alone."""
    return [dict(check="lowercase_label", text=t[:40]) for t in sorted(texts(dump_xml))
            if re.match(r"[a-z]", t) and len(t) >= 3 and not t[1].isupper() and not re.search(r"[@/]", t)]

RAW = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d|^[A-Z]+(_[A-Z0-9]+)+$|^[A-Z]{6,}$")

def raw_values(dump_xml):
    """Machine values shown to people: ISO timestamps, CODE_NAMES and ALL-CAPS states. Buttons are left out; the agent judges the rest."""
    buttons = {t for t in ((n.get("text") or n.get("content-desc") or "").strip() for n in _clickable(dump_xml)) if "\n" not in t}
    lines = {l.strip() for t in texts(dump_xml) - buttons for l in t.split("\n")}  # Flutter merges a whole row into one text
    return [dict(check="raw_value", text=l[:40]) for l in sorted(lines) if RAW.search(l)]

def _differs(a, b, tol=40): return sum(abs(x - y) for x, y in zip(a[:3], b[:3])) > tol

def pressed_corners(normal_png, pressed_png, bounds):
    """Count corners where the pressed look shows the control's own fill instead of the page behind a rounded corner.
    Judged only for a control that is rounded in the normal image: each corner differs from a point on the left edge
    (which is fill, never the label). A corner counts when, in the pressed image, it matches that same edge point."""
    from PIL import Image
    n, p = Image.open(normal_png).convert("RGB"), Image.open(pressed_png).convert("RGB")
    l, t, r, b = bounds
    ref = (l + 3, (t + b) // 2)
    corners = [(l + 1, t + 1), (r - 2, t + 1), (l + 1, b - 2), (r - 2, b - 2)]
    if not all(_differs(n.getpixel(c), n.getpixel(ref)) for c in corners): return None
    square = sum(1 for c in corners if not _differs(p.getpixel(c), p.getpixel(ref)))
    return dict(check="pressed_corners", square_corners=square) if square else None

def empty_tree_reason(dump_xml):
    """A reason string when part of the UI tree cannot support touch-target and label checks, else None.
    Covers a Flutter view with no clickable node inside it (also beside native views) and a dump that cannot be parsed."""
    import xml.etree.ElementTree as ET
    try: root = ET.fromstring(dump_xml)
    except ET.ParseError as e: return "the UI tree could not be read (%s); touch target and label checks not verified on this screen" % e
    for n in root.iter("node"):
        if n.get("class", "").rsplit(".", 1)[-1] in ("FlutterView", "FlutterSurfaceView", "FlutterTextureView", "FlutterImageView") and not any(x.get("clickable") == "true" for x in n.iter("node")):
            return "Flutter view exposes no clickable nodes in the accessibility tree; touch target and label checks not verified for the Flutter part of this screen (use the source scan F04 and F06)"
    return None


def find_label(dump_xml, label):
    """Centre (x, y) of the first node whose text, content-desc or hint equals label (clickable nodes first), or None."""
    hits = []
    for n in re.findall(r"<node\b[^>]*>", dump_xml):
        t = re.search(r'\btext="([^"]*)"', n); c = re.search(r'content-desc="([^"]*)"', n)
        h = re.search(r'\bhint="([^"]*)"', n)  # a filled text field is known by its hint
        values = [x.group(1) if x else "" for x in (t, c, h)]
        flat = [" ".join(html.unescape(v).split()) for v in values]  # as screen_map lists it: unescaped, one line, cut at 40
        if label in values or (label and any(label in (v, v[:40].strip()) for v in flat)):
            b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
            if b: hits.append(('clickable="true"' in n, tuple(map(int, b.groups()))))
    if not hits: return None
    x1, y1, x2, y2 = sorted(hits, key=lambda h: not h[0])[0][1]
    return (x1 + x2) // 2, (y1 + y2) // 2
