#!/usr/bin/env python3
"""Run the drill checks a script can prove on one screen, and write their log lines.
Usage: python3 scripts/drive_checks.py <url> <evidence/module folder> <task id> <stage number> [--state <storage_state.json>] [--form <CSS selector>]
Form checks: refresh, invalid, empty-long, double-click, loading, server-error. List checks (a screen that fetches data): state-empty, state-error.
A line ending [problem] needs a card (Found by: drive <check> <task> s<N>) or 'Drive <check>: ignored|checked, fine: <reason>' in coverage.md.
Nothing that could write reaches the server: every POST, PUT, PATCH and DELETE is answered by this script, from the first load on.
Web and shared workers are replaced by ones that do nothing.
So no test record is made, and only the screen is proven; `result` still needs one real save by the agent.
Needs Playwright 1.48 or later. Exit 3: login wall or redirect. Exit 4: host not allowed. Exit 5: nothing to check by script."""
import argparse, json, os, sys
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import probe_page

TAG = "SHINGAN-TEST"
FIELDS = "input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]):not([type=file]):not([type=checkbox]):not([type=radio]),textarea"
BUTTON = "button[type=submit], button:not([type]), input[type=submit], input[type=image]"
GOOD = {"email": "shingan@example.test", "number": "1", "tel": "5550100", "date": "2026-01-15", "time": "10:00", "month": "2026-01", "url": "http://example.test"}
BAD = {"email": "not-an-email", "tel": "abcdef", "url": "nope"}
STATIC, READS = ("stylesheet", "image", "font", "script"), ("GET", "HEAD", "OPTIONS")

# A request sent while a page is being left (beacon, keepalive, or any send racing the browser's close) can reach the server
# without the router seeing it. So, before any script of the page runs: beacon and keepalive become ordinary requests the
# router does see, and once the page starts to leave, nothing but a read is sent at all.
NO_LEAVING_SENDS = """(() => {
  // workers can save and open sockets where the router cannot see: the page gets one that does nothing
  const quiet = function () { const q = {postMessage() {}, addEventListener() {}, removeEventListener() {}, terminate() {}, start() {}, close() {}}; q.port = q; return q; };
  for (const k of ['Worker', 'SharedWorker']) if (k in window) Object.defineProperty(window, k, {value: quiet, writable: false, configurable: false});
  const send = window.fetch.bind(window), Req = window.Request, reads = ['GET', 'HEAD', 'OPTIONS'];
  let leaving = false;
  for (const e of ['beforeunload', 'pagehide', 'unload']) addEventListener(e, () => { leaving = true; }, true);
  addEventListener('pageshow', () => { leaving = false; }, true);
  const gone = () => leaving || document.visibilityState === 'hidden';
  const plain = (i, o) => {
    const method = String((o && o.method) || (i instanceof Req && i.method) || 'GET').toUpperCase();
    if (gone() && !reads.includes(method)) return new Promise(() => {});
    return send(i instanceof Req && i.keepalive ? new Req(i, {keepalive: false}) : i, o && o.keepalive ? {...o, keepalive: false} : o); };
  const fixed = (o, k, v) => Object.defineProperty(o, k, {value: v, writable: false, configurable: false});
  fixed(window, 'fetch', plain);
  fixed(Navigator.prototype, 'sendBeacon', function (u, d) { plain(u, {method: 'POST', body: d}).catch(() => {}); return true; });
  if ('fetchLater' in window) fixed(window, 'fetchLater', () => ({activated: false}));
  const open = XMLHttpRequest.prototype.open, xsend = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, ...a) { this.shinganWrite = !reads.includes(String(m).toUpperCase()); return open.call(this, m, ...a); };
  XMLHttpRequest.prototype.send = function (b) { if (!(gone() && this.shinganWrite)) return xsend.call(this, b); };
})();"""

class Lost(Exception): pass

def shield(ctx):
    """Close the ways to the server the router cannot see. False when this Playwright cannot block WebSockets."""
    if not hasattr(ctx, "route_web_socket"): return False
    ctx.route_web_socket("**/*", lambda ws: None)  # a socket is answered here, never connected
    ctx.add_init_script(NO_LEAVING_SENDS)
    return True

FIND_FORM = """sel => { const vis = e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden'; };
  const other = f => sel === 'form' && (f.closest('header,nav,footer,[role=search]') || [...f.querySelectorAll(%s)].filter(vis).every(e => e.type === 'search'));
  for (const f of document.querySelectorAll(sel)) if (!other(f) && [...f.querySelectorAll(%s)].some(vis) && [...f.querySelectorAll(%s)].some(vis)) { f.setAttribute('data-shingan-form', ''); return true; }
  return false; }""" % (json.dumps(FIELDS), json.dumps(FIELDS), json.dumps(BUTTON))

def _lines(page):
    """Visible text lines, without the ones that only say the page is still busy."""
    return {l.strip() for l in page.inner_text("body").splitlines() if l.strip() and not any(w in l.lower() for w in ("loading", "please wait"))}

def _state(page): return page.evaluate("() => document.body.innerText + '|' + [...document.querySelectorAll('button,input[type=submit],form,[aria-busy]')].map(b => [b.disabled, b.getAttribute('aria-busy')]).join()")

def _fields(page):
    form = page.query_selector("[data-shingan-form]")
    return [f for f in form.query_selector_all(FIELDS) if f.is_visible() and f.is_editable()] if form else []

def _fill(page, value):
    """value(type, element) -> text or None to leave the field alone. Returns how many fields took a value."""
    n = 0
    for f in _fields(page):
        v = value(f.get_attribute("type") or "text", f)
        if v is None: continue
        try: f.fill(v); n += 1
        except Exception: continue
    return n

def _good(kind, _=None): return GOOD.get(kind, TAG)

def _choose(page):
    """A filled form also needs its dropdowns chosen and its required boxes ticked."""
    form = page.query_selector("[data-shingan-form]")
    for s in form.query_selector_all("select"):
        v = s.evaluate("s => s.value || ([...s.options].find(o => o.value && !o.disabled) || {}).value || ''")
        if v and s.is_visible(): s.select_option(v)
    for c in form.query_selector_all("input[type=checkbox][required],input[type=radio][required]"):
        if c.is_visible() and not c.is_checked(): c.check()

def _run_folder(out):
    """The report folder: the one above evidence/, else the one with run.json."""
    d = os.path.abspath(out)
    for _ in range(4):
        if os.path.basename(d) == "evidence": return os.path.dirname(d)
        if os.path.exists(os.path.join(d, "run.json")): return d
        d = os.path.dirname(d)
    return os.path.abspath(out)

def run(url, out, task, stage, storage_state=None, form="form", prefix=""):
    """Results by check name, or None when nothing could be checked (the reason is in actions.log)."""
    os.makedirs(out, exist_ok=True); allowed = probe_page.intake_hosts(out); run.code = 0
    def stop(why, code):
        probe_page.log_action(out, "NOT VERIFIED %s: %s" % (probe_page.clean(url), why)); run.code = code
    if not probe_page.host_ok(url, allowed=allowed): return stop("not a local or staging host; nothing checked", 4)
    with sync_playwright() as p:
        b = probe_page.launch(p)
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, storage_state=storage_state, service_workers="block")
        if not shield(ctx): b.close(); return stop("Playwright is older than 1.48 and cannot block WebSockets; nothing checked", 5)
        page = ctx.new_page()
        writes, held, reads, landed, mode = [], [], [], [], {"loading": True, "lists": None, "native": False}

        def guard(route):
            r = route.request; ok = probe_page.host_ok(r.url, allowed=allowed)
            if r.method in READS and r.resource_type in STATIC and (mode["loading"] or (ok and not probe_page.RISKY.search(r.url))):
                return probe_page.serve(route, allowed) if ok else route.continue_()
            if not ok: return route.abort()
            if mode["loading"]:
                if r.method not in READS: return route.fulfill(status=200, content_type="application/json", body="{}")
                if r.resource_type in ("fetch", "xhr"):
                    reads.append(r.url)
                    if mode["lists"]: return route.fulfill(status=mode["lists"], content_type="application/json", body="[]")
                return probe_page.serve(route, allowed)
            if r.is_navigation_request():  # a native form submit: the page stays where it is
                writes.append(r.url); mode["native"] = True; return route.fulfill(status=204)
            if r.method in READS and probe_page.DESTRUCTIVE.search(r.url): return route.abort()
            if r.method not in READS:
                writes.append(r.url); held.append(route); return  # answered later, so the screen can be seen while it waits
            route.fulfill(status=200, content_type="application/json", body="{}")
        ctx.route("**/*", guard)

        warned = []
        page.on("dialog", lambda d: (warned.append(d.type), d.accept()))

        def release(status=200):
            while held:
                try: held.pop(0).fulfill(status=status, content_type="application/json", body="{}")
                except Exception: pass

        def open_page(lists=None):
            release(); mode.update(loading=True, lists=lists, native=False); reads.clear()
            probe_page.goto(page, url, wait_until="load")
            try: page.wait_for_load_state("networkidle", timeout=3000)
            except Exception: pass
            page.wait_for_timeout(200)
            found = page.evaluate(FIND_FORM, form)
            mode["loading"] = False; writes.clear()
            if landed and (elsewhere() or found != landed[0]): raise Lost()
            return found

        def elsewhere():
            return (not probe_page.host_ok(page.url, allowed=allowed) or probe_page.is_gated(url, page.url)
                    or urlparse(page.url).path.rstrip("/") != urlparse(url).path.rstrip("/"))

        try: has_form = open_page()
        except Exception as ex: b.close(); return stop("page did not load (%s)" % str(ex)[:80], 3)
        landed.append(has_form)
        if elsewhere():
            b.close(); return stop("redirected to another screen, a login page or another host; nothing checked", 3)
        lists = bool(reads)
        if has_form and page.query_selector("[data-shingan-form] input[type=password]"): has_form = False  # a password is never typed
        if not has_form and not lists:
            b.close(); return stop("no form to fill and no list fetched by the page (a password form is never filled); drive this stage by hand", 5)

        probe_page.log_action(out, "open %s at 1280px light" % probe_page.clean(url))
        got = {}
        def log(check, problem, text):
            got[check] = {"problem": bool(problem), "writes": len(writes)}
            probe_page.log_action(out, "%s%s s%s %s -> %s (scripted, server reply faked)%s" % (prefix, task, stage, check, text, " [problem]" if problem else ""))
        def skip(check, why):
            got[check] = {"skipped": why}
            probe_page.log_action(out, "%s%s s%s skipped %s: %s" % (prefix, task, stage, check, why))
        def button():
            found = page.query_selector("[data-shingan-form]").query_selector_all(BUTTON)
            return next((x for x in found if x.is_visible()), found[0])
        def click(times=1):
            btn = button()
            for _ in range(times):
                try: btn.click(timeout=1000, force=True, no_wait_after=True)  # a disabled button takes the click and does nothing
                except Exception: pass
                page.wait_for_timeout(60)
            page.wait_for_timeout(300)
        def filled():
            open_page(); n = _fill(page, _good); _choose(page); writes.clear(); return n

        try:
            if has_form:
                typed = filled(); before = [f.input_value() for f in _fields(page)]; warned.clear()
                open_page(); kept = sum(1 for was, f in zip(before, _fields(page)) if was and f.input_value() == was)
                had = sum(1 for was in before if was)
                if not typed: skip("refresh", "no field took typed text")
                else:
                    log("refresh", kept < had and "beforeunload" not in warned, "kept %d of %d typed fields after reload%s" % (kept, had, ", with a warning first" if "beforeunload" in warned else ""))

                filled()
                wrong = _fill(page, lambda k, f: BAD.get(k) or ("-1" if k == "number" and f.get_attribute("min") in ("0", "1") else None))
                if not wrong: skip("invalid", "no field has a type with a known wrong value; try it by hand")
                else:
                    seen = _state(page); off = button().is_disabled(); writes.clear(); click()
                    said = off or _state(page) != seen or page.evaluate("() => !!document.querySelector(':user-invalid,[aria-invalid=true]')")
                    log("invalid", writes or not said, "wrong values: %d save request(s) sent, %s" % (len(writes), "the screen reacted" if said else "no message"))

                open_page(); _fill(page, lambda k, f: ""); seen = _state(page); off = button().is_disabled(); writes.clear(); click()
                said = off or _state(page) != seen or page.evaluate("() => !!document.querySelector(':user-invalid,[aria-invalid=true]')")
                empty = len(writes); silent = not writes and not said
                filled(); long = _fill(page, lambda k, f: "x" * 5000 if k in ("text", "search", "textarea") or f.evaluate("e => e.tagName") == "TEXTAREA" else None)
                writes.clear(); click()
                wide = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
                log("empty-long", empty or silent or wide, "empty fields: %d save request(s) sent%s; 5000 characters: %s" % (empty, ", no message" if silent else "", "not tried, no text field" if not long else "the page scrolls sideways" if wide else "the layout holds"))

                filled(); release(); click(2)
                if not writes: skip("double-click", "the filled form sent nothing")
                else: log("double-click", len(writes) > 1, "%d save request(s) for two clicks" % len(writes))

                filled(); start, seen = _lines(page), _state(page); click()
                if not writes or mode["native"]:
                    why = "the filled form sent nothing" if not writes else "native form submit; the browser shows its own progress"
                    skip("loading", why); skip("server-error", why)
                else:
                    changed = _state(page) != seen; busy = _lines(page)
                    page.screenshot(path=os.path.join(out, "%s-s%s-loading.png" % (task, stage)))
                    log("loading", not changed, "slow reply: %s" % ("the screen changed" if changed else "nothing on screen changed"))
                    release(500); page.wait_for_timeout(500)
                    new = _lines(page) - start - busy
                    page.screenshot(path=os.path.join(out, "%s-s%s-server-error.png" % (task, stage)))
                    log("server-error", not new, "error 500 reply: %s" % ("a new message appeared" if new else "no message"))

            if lists:
                open_page(); normal = _lines(page)
                for check, status, what in (("state-empty", 200, "empty list reply"), ("state-error", 500, "error 500 list reply")):
                    open_page(lists=status); new = _lines(page) - normal
                    page.screenshot(path=os.path.join(out, "%s-s%s-%s.png" % (task, stage, check)))
                    writes.clear(); log(check, not new, "%s: %s" % (what, "a message appeared" if new else "no message"))

        except Lost: stop("the screen did not come back the same on a later load; the remaining checks were not run", 5)

        release(); page.goto("about:blank"); page.wait_for_timeout(200); b.close()  # leave the page while the router is still in place
    if prefix: return got
    with open(os.path.join(_run_folder(out), "drive-commands.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"url": url, "out": os.path.relpath(out, _run_folder(out)), "task": task, "stage": str(stage), "state": storage_state and os.path.abspath(storage_state), "form": form}) + "\n")
    return got

def main(argv):
    a = argparse.ArgumentParser(usage=__doc__)
    for n in ("url", "out", "task", "stage"): a.add_argument(n)
    a.add_argument("--state"); a.add_argument("--form", default="form")
    x = a.parse_args(argv)
    res = run(x.url, x.out, x.task, x.stage, x.state, x.form)
    if res is None: print("NOT VERIFIED: see actions.log"); return run.code
    for name, data in res.items(): print(name, data)
    return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
