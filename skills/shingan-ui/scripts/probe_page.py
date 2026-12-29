#!/usr/bin/env python3
"""Capture one page: screenshots, DOM probe, heading order, control styles, console and network logs.
Usage: python3 scripts/probe_page.py <url> <evidence_dir> <name> [storage_state.json]
Exit 3 means the page redirected to a login; nothing is kept and the screen is Not verified.
Default: 375, 768 and 1280 light; set SHINGAN_DEEP=1 for 1920 and dark too. 200% zoom only when the user asks: SHINGAN_BIG_TEXT=1.
Writes <name>-<width>-<scheme>.png, <name>-checks-<width>.json (page-checks.js: probe, styles, leftovers, images, links,
formats), <name>-dom-<width>.json, <name>-headings.json, <name>-controls.json, <name>-states.json (hover and focus),
<name>-axe.json (axe-core WCAG rules, at 1280),
<name>-console-network.log (console, failed requests, `otherhost <url>` for requests to a host that is not allowed, dead links) and appends lines to actions.log. Local and staging pages only."""
import json, os, re, sys, time
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "..", "references", "sources", "generic-ui-tells", "scripts", "dom-probe.js")
DEEP_SHOTS = [(375, "light"), (768, "light"), (1280, "light"), (1920, "light"), (375, "dark"), (1280, "dark")]
BIG_TEXT_SHOT = (640, "light-zoom200")  # only when the user asked for big text (SHINGAN_BIG_TEXT=1)

RESPONSIVE_SHOTS = [(w, "light") for w in (320, 375, 768, 1024, 1280)]  # only when the user asked for a responsive-only run (SHINGAN_RESPONSIVE=1)

def shots(deep, big_text=False, responsive=False):
    """Default: three sizes (375, 768, 1280). Deep Drill (SHINGAN_DEEP=1): plus 1920 and dark. Big text (SHINGAN_BIG_TEXT=1, only when the user asked): plus 200% zoom."""
    if responsive: return RESPONSIVE_SHOTS
    return (DEEP_SHOTS if deep else [(375, "light"), (768, "light"), (1280, "light")]) + ([BIG_TEXT_SHOT] if big_text else [])
AXE = os.path.join(HERE, "..", "references", "sources", "axe-core", "axe.min.js")
AXE_JS = """async () => (await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}, resultTypes: ['violations']}))
  .violations.map(v => ({rule: v.id, impact: v.impact, help: v.help, targets: v.nodes.slice(0, 5).map(n => n.target.join(' '))}))"""
CHECKS_JS = open(os.path.join(HERE, "page-checks.js"), encoding="utf-8").read()
LOOK_JS = """e => { const s = getComputedStyle(e); return [s.color, s.backgroundColor, s.textDecorationLine, s.boxShadow, s.borderColor, s.opacity, s.outlineStyle, s.outlineWidth].join('|'); }"""
STATE_ROLES = [("button", "button,[role=button]"), ("link", "a[href]:not([role=button])"), ("input", "input:not([type=hidden]),select,textarea")]
DESTRUCTIVE = re.compile(r"log-?(out|off)|sign-?(out|off)|exit|leave|delete|remove|destroy|unsubscribe|reset|cancel|archive|approve|reject|confirm|verify|activate|deactivate|toggle|publish|revoke|disable|mark-?read|impersonate", re.I)
RISKY = re.compile(DESTRUCTIVE.pattern + "|/api/", re.I)

def check_states(page):
    """Hover and keyboard focus on up to 3 controls per role: does the look change?"""
    rows = []
    page.add_style_tag(content="*,*::before,*::after{transition:none!important;animation:none!important}")  # a fade-in must not hide a real hover style
    for role, sel in STATE_ROLES:
        for el in [e for e in page.query_selector_all(sel) if e.is_visible()][:3]:
            try:
                page.mouse.move(0, 0); base = el.evaluate(LOOK_JS)
                el.hover(timeout=2000); hovered = el.evaluate(LOOK_JS); page.mouse.move(0, 0)
                page.keyboard.press("Shift"); el.focus(); focused = el.evaluate(LOOK_JS); el.evaluate("e => e.blur()")
            except Exception: continue
            rows.append({"role": role, "text": (el.inner_text() or el.get_attribute("value") or el.get_attribute("aria-label") or "").strip()[:30],
                         "hover_changed": hovered != base, "focus_visible": focused != base})
    return rows

def dead_links(ctx, links, limit=30, allowed=()):
    """GET same-host links (never state-changing looking ones or /api/); a redirect counts as alive and is not followed,
    so a link can never send a request off the local or staging host. Returns (checked count, 'deadlink <status> <url>' lines)."""
    out = []; todo = [l for l in links if host_ok(l, allowed=allowed) and not RISKY.search(l)][:limit]
    for u in todo:
        try: st = ctx.request.get(u, timeout=10000, max_redirects=0).status
        except Exception: continue
        if st >= 400: out.append("deadlink %d %s" % (st, u))
    return len(todo), out

def intake_hosts(out):
    """The staging site named at intake: run.json (in the run folder above the evidence folder) when its host is staging."""
    d = os.path.abspath(out)
    for _ in range(4):
        f = os.path.join(d, "run.json")
        if os.path.exists(f):
            try: run = json.load(open(f, encoding="utf-8"))
            except Exception: return set()
            h = (urlparse(run.get("site") or "").hostname or "").lower()
            return {h} if run.get("host") == "staging" and h else set()
        d = os.path.dirname(d)
    return set()

def host_ok(url, env=os.environ, allowed=()):
    """Local hosts, the staging site given at intake (`allowed`), and hosts named in SHINGAN_STAGING (comma list; "1" trusts none)."""
    if "\\" in url or "@" in urlparse(url).netloc: return False  # Chromium reads \ as /, so the real host differs
    h = (urlparse(url).hostname or "").lower()
    if h in ("localhost", "127.0.0.1", "::1") or h.endswith((".local", ".localhost", ".test")): return True
    named = {x.strip().lower() for x in env.get("SHINGAN_STAGING", "").split(",") if x.strip() and x.strip() != "1"}
    return h in named or h in allowed

def summarize(path, width, controls, headings, no_name):
    """One proof line per measured page, kept in actions.log when evidence files are pruned."""
    small = sum(1 for c in controls if c["w"] < 44 or c["h"] < 44)
    bare = len(no_name)  # the page check's list of controls with no accessible name; empty visible text is not the same
    levels = [h["level"] for h in headings]
    jump = next(("heading jump h%d to h%d" % (a, b) for a, b in zip(levels, levels[1:]) if b > a + 1), "headings ok")
    return "probe %s %dpx: %d small target%s, %d unlabeled control%s, %s" % (path, width, small, "" if small == 1 else "s", bare, "" if bare == 1 else "s", jump)

def _dump(obj, out, fname):
    with open(os.path.join(out, fname), "w", encoding="utf-8") as f: json.dump(obj, f, indent=1, ensure_ascii=False)

def clean(text):
    """Logs keep no query string and no long token-like text; both can hold a session or a person's data."""
    return re.sub(r"(?=[A-Za-z0-9_\-+=]*\d)[A-Za-z0-9_\-+=]{32,}", "<token>", re.sub(r"\?[^\s\"']*", "?", text))

def log_action(out, text):
    with open(os.path.join(out, "actions.log"), "a") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))

GATE = re.compile(r"/(log-?in|sign-?in|signin|auth|sso|session/new)\b", re.I)

def is_gated(requested, final):
    """True when the page we asked for sent us to a login page instead."""
    return bool(GATE.search(urlparse(final).path)) and not GATE.search(urlparse(requested).path)

HOP = "meta[name=shingan-hop]"

def serve(route, allowed=()):
    """Answer a read from the server, checking every redirect: the router is not asked again about a redirected request."""
    r, url = route.request, route.request.url
    try:
        for _ in range(6):
            resp = route.fetch(url=url, max_redirects=0)
            to = resp.headers.get("location")
            if not (300 <= resp.status < 400 and to): return route.fulfill(response=resp)
            url = urljoin(url, to)
            if not host_ok(url, allowed=allowed) or DESTRUCTIVE.search(url): break
            if r.is_navigation_request():  # hand the next address back to the browser, so it is routed and the address bar is right
                return route.fulfill(status=200, content_type="text/html", body='<meta name="shingan-hop"><script>location.replace(%s)</script>' % json.dumps(url).replace("<", "\\u003c"))
        route.abort()
    except Exception:
        try: route.abort()
        except Exception: pass

def goto(page, url, **kw):
    """page.goto that also waits out the redirects serve() replays."""
    page.goto(url, **kw)
    page.wait_for_function("() => !document.querySelector('%s')" % HOP, timeout=8000)
    page.wait_for_load_state("load")

def launch(p):
    try: return p.chromium.launch()
    except Exception: return p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

def capture(url, out, name, storage_state=None):
    os.makedirs(out, exist_ok=True); allowed = intake_hosts(out)
    if not host_ok(url, allowed=allowed):
        log_action(out, "NOT VERIFIED %s: not a local or staging host; nothing captured" % url); return None
    events, saved = [], 0
    with sync_playwright() as p:
        b = launch(p)
        for width, scheme in shots(os.environ.get("SHINGAN_DEEP") == "1", os.environ.get("SHINGAN_BIG_TEXT") == "1", os.environ.get("SHINGAN_RESPONSIVE") == "1"):
            ctx = b.new_context(viewport={"width": width, "height": 900}, color_scheme="dark" if scheme == "dark" else "light", storage_state=storage_state)
            page = ctx.new_page(); bad = []
            page.on("request", lambda r, bad=bad: bad.append(r.url) if r.is_navigation_request() and not host_ok(r.url, allowed=allowed) else None)
            if (width, scheme) == (1280, "light"):
                page.on("console", lambda m: events.append("console %s: %s" % (m.type, m.text)))
                page.on("response", lambda r: events.append("response %s %s" % (r.status, r.url)) if r.status >= 400 else None)
                page.on("requestfailed", lambda r: events.append("requestfailed %s" % r.url))
                # any request (image, script, fetch) to a host that is not allowed: logged, never blocked, so the page still renders
                page.on("request", lambda r: events.append("otherhost %s" % r.url) if r.url.startswith("http") and not host_ok(r.url, allowed=allowed) and "otherhost %s" % r.url not in events else None)
            try: page.goto(url, wait_until="load")
            except Exception as ex:
                if bad:
                    log_action(out, "NOT VERIFIED %s: redirected to %s, not a local or staging host; nothing captured" % (url, bad[0])); ctx.close(); b.close(); return None
                log_action(out, "NOT VERIFIED %s: page did not load (%s)" % (url, str(ex)[:80])); ctx.close(); continue
            if bad:
                log_action(out, "NOT VERIFIED %s: redirected to %s, not a local or staging host; nothing captured" % (url, bad[0])); ctx.close(); b.close(); return None
            if is_gated(url, page.url):
                log_action(out, "NOT VERIFIED %s: redirected to %s (login wall or expired session); no screenshots kept" % (url, page.url))
                ctx.close(); b.close(); return False
            log_action(out, "open %s at %dpx %s" % (url, width, scheme))
            page.screenshot(path=os.path.join(out, "%s-%d-%s.png" % (name, width, scheme)), full_page=True); saved += 1
            if scheme == "light" and width in (375, 768, 1280):
                page.add_script_tag(path=PROBE)
                data = page.evaluate(CHECKS_JS)
                _dump(data, out, "%s-checks-%d.json" % (name, width)); _dump(data["probe"], out, "%s-dom-%d.json" % (name, width))
                log_action(out, summarize(urlparse(url).path or "/", width, data["controls"], data["headings"], data["probe"]["noName"]))
                if width == 1280:
                    _dump(data["headings"], out, "%s-headings.json" % name); _dump(data["controls"], out, "%s-controls.json" % name)
                    try:  # a page's content security policy can refuse the script
                        page.add_script_tag(path=AXE); found = page.evaluate(AXE_JS); _dump(found, out, "%s-axe.json" % name)
                        log_action(out, "axe %s 1280px: %d rules broken" % (urlparse(url).path or "/", len(found)))
                    except Exception as ex: log_action(out, "axe %s: not run (%s)" % (urlparse(url).path or "/", str(ex).splitlines()[0][:80]))
                    states = check_states(page); _dump(states, out, "%s-states.json" % name)
                    log_action(out, "states %s 1280px: hover and focus checked on %d controls" % (urlparse(url).path or "/", len(states)))
                    checked, dead = dead_links(ctx, data["links"], allowed=allowed); events.extend(dead)
                    log_action(out, "links %s: %d same-host links checked, %d dead" % (urlparse(url).path or "/", checked, len(dead)))
            ctx.close()
        b.close()
    if not saved:
        log_action(out, "NOT VERIFIED %s: no view could be saved" % url); return False
    open(os.path.join(out, "%s-console-network.log" % name), "w").write(clean("\n".join(events)) + "\n")
    return True

if __name__ == "__main__":
    # optional 4th argument: a Playwright storage-state file the user saved after signing in themselves
    ok = capture(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    if ok is None: print("NOT VERIFIED: not a local or staging host (the staging site is the one given at intake; SHINGAN_STAGING=host1,host2 may add more)"); sys.exit(4)
    if not ok: print("NOT VERIFIED: login wall, expired session or page did not load; see actions.log"); sys.exit(3)
