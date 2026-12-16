#!/usr/bin/env python3
"""Capture one page: screenshots, DOM probe, heading order, control styles, console and network logs.
Usage: python3 scripts/probe_page.py <url> <evidence_dir> <name> [storage_state.json]
Exit 3 means the page redirected to a login; nothing is kept and the screen is Not verified.
Default: 375 and 1280 light only; set SHINGAN_DEEP=1 for 768, 1920, dark and 200% zoom too.
Writes <name>-<width>-<scheme>.png, <name>-dom-<width>.json, <name>-headings.json, <name>-controls.json,
<name>-console-network.log and appends lines to actions.log. Local and staging pages only."""
import json, os, re, sys, time
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "..", "references", "sources", "generic-ui-tells", "scripts", "dom-probe.js")
DEEP_SHOTS = [(375, "light"), (768, "light"), (1280, "light"), (1920, "light"), (375, "dark"), (1280, "dark"), (640, "light-zoom200")]

def shots(deep):
    """Default: two sizes. Deep (SHINGAN_DEEP=1): all seven views."""
    return DEEP_SHOTS if deep else [(375, "light"), (1280, "light")]
CONTROLS_JS = """() => [...document.querySelectorAll('button,a[href],input,select,textarea,[role=button]')].map(e => {
  const s = getComputedStyle(e), r = e.getBoundingClientRect();
  return {tag: e.tagName.toLowerCase(), text: (e.innerText || e.value || e.placeholder || '').trim().slice(0, 30),
          w: Math.round(r.width), h: Math.round(r.height), radius: s.borderRadius, bg: s.backgroundColor, fontSize: s.fontSize, outline: s.outlineStyle}; })"""
HEADINGS_JS = "() => [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => ({level: +h.tagName[1], text: h.innerText.trim().slice(0, 40)}))"

def host_ok(url, env=os.environ):
    """Local and staging hosts only. SHINGAN_STAGING=1 lets a named staging host through."""
    if "\\" in url or "@" in urlparse(url).netloc: return False  # Chromium reads \ as /, so the real host differs
    h = (urlparse(url).hostname or "").lower()
    if h in ("localhost", "127.0.0.1", "::1") or h.endswith((".local", ".localhost", ".test")): return True
    return env.get("SHINGAN_STAGING") == "1"

def summarize(path, width, controls, headings):
    """One proof line per measured page, kept in actions.log when evidence files are pruned."""
    small = sum(1 for c in controls if c["w"] < 44 or c["h"] < 44)
    bare = sum(1 for c in controls if not c["text"])
    levels = [h["level"] for h in headings]
    jump = next(("heading jump h%d to h%d" % (a, b) for a, b in zip(levels, levels[1:]) if b > a + 1), "headings ok")
    return "probe %s %dpx: %d small target%s, %d unlabeled control%s, %s" % (path, width, small, "" if small == 1 else "s", bare, "" if bare == 1 else "s", jump)

def log_action(out, text):
    with open(os.path.join(out, "actions.log"), "a") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))

GATE = re.compile(r"/(log-?in|sign-?in|signin|auth|sso|session/new)\b", re.I)

def is_gated(requested, final):
    """True when the page we asked for sent us to a login page instead."""
    return bool(GATE.search(urlparse(final).path)) and not GATE.search(urlparse(requested).path)

def launch(p):
    try: return p.chromium.launch()
    except Exception: return p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

def capture(url, out, name, storage_state=None):
    os.makedirs(out, exist_ok=True)
    if not host_ok(url):
        log_action(out, "NOT VERIFIED %s: not a local or staging host; nothing captured" % url); return None
    events, saved = [], 0
    with sync_playwright() as p:
        b = launch(p)
        for width, scheme in shots(os.environ.get("SHINGAN_DEEP") == "1"):
            ctx = b.new_context(viewport={"width": width, "height": 900}, color_scheme="dark" if scheme == "dark" else "light", storage_state=storage_state)
            page = ctx.new_page(); bad = []
            page.on("request", lambda r, bad=bad: bad.append(r.url) if r.is_navigation_request() and not host_ok(r.url) else None)
            if (width, scheme) == (1280, "light"):
                page.on("console", lambda m: events.append("console %s: %s" % (m.type, m.text)))
                page.on("response", lambda r: events.append("response %s %s" % (r.status, r.url)) if r.status >= 400 else None)
                page.on("requestfailed", lambda r: events.append("requestfailed %s" % r.url))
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
            if scheme == "light" and width in (375, 1280):
                page.add_script_tag(path=PROBE)
                json.dump(page.evaluate("() => window.tellsProbe({minTarget: 44})"), open(os.path.join(out, "%s-dom-%d.json" % (name, width)), "w"), indent=1)
            if scheme == "light" and width in (375, 1280):
                heads, ctrls = page.evaluate(HEADINGS_JS), page.evaluate(CONTROLS_JS)
                log_action(out, summarize(urlparse(url).path or "/", width, ctrls, heads))
                if width == 1280:
                    json.dump(heads, open(os.path.join(out, "%s-headings.json" % name), "w"), indent=1)
                    json.dump(ctrls, open(os.path.join(out, "%s-controls.json" % name), "w"), indent=1)
            ctx.close()
        b.close()
    if not saved:
        log_action(out, "NOT VERIFIED %s: no view could be saved" % url); return False
    open(os.path.join(out, "%s-console-network.log" % name), "w").write("\n".join(events) + "\n")
    return True

if __name__ == "__main__":
    # optional 4th argument: a Playwright storage-state file the user saved after signing in themselves
    ok = capture(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    if ok is None: print("NOT VERIFIED: not a local or staging host (set SHINGAN_STAGING=1 only for a staging copy)"); sys.exit(4)
    if not ok: print("NOT VERIFIED: login wall, expired session or page did not load; see actions.log"); sys.exit(3)
