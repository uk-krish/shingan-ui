#!/usr/bin/env python3
"""Open every option of a chooser on a screen and compare the form each one shows.
Usage: python3 scripts/variants.py <url> <evidence/module folder> <screen name>
A chooser is a dropdown, a group of radio buttons or a row of tabs with 2 to 8 options. Nothing is submitted or saved: every POST, PUT, PATCH and DELETE is answered by this script.
An app that reads its data by POST shows nothing for those parts.
Writes <screen>-variants.json (a list of fields only some options show) and logs `variants <screen>: C choosers, G differ`.
A difference may be on purpose (Sick leave may need no document), so compare_styles.py lists it for the agent to judge."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CHOOSERS_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const name = e => ((e.labels && e.labels[0] && e.labels[0].innerText) || e.getAttribute('aria-label') || e.name || e.id || '').trim().slice(0, 40);
  const out = []; let n = 0;
  for (const s of document.querySelectorAll('select')) {
    const o = [...s.options].filter(x => x.value !== '' && !x.disabled);
    if (vis(s) && o.length >= 2 && o.length <= 8) { s.setAttribute('data-shingan-chooser', n); out.push({ id: n++, kind: 'select', label: name(s) || 'dropdown', options: o.map(x => ({ text: x.text.trim(), value: x.value })) }); }
  }
  const groups = {};
  for (const r of document.querySelectorAll('input[type=radio][name]')) if (vis(r) || (r.labels && r.labels[0] && vis(r.labels[0]))) (groups[r.name] = groups[r.name] || []).push(r);
  for (const [k, g] of Object.entries(groups)) if (g.length >= 2 && g.length <= 8) {
    g.forEach((r, j) => r.setAttribute('data-shingan-opt', n + '-' + j));
    out.push({ id: n++, kind: 'radio', label: k, options: g.map(r => ({ text: ((r.labels && r.labels[0] && r.labels[0].innerText) || r.value).trim().slice(0, 30) })) });
  }
  for (const t of document.querySelectorAll('[role=tablist]')) {
    const tabs = [...t.querySelectorAll('[role=tab]')].filter(vis);
    if (tabs.length >= 2 && tabs.length <= 8) { tabs.forEach((x, j) => x.setAttribute('data-shingan-opt', n + '-' + j)); out.push({ id: n++, kind: 'tab', label: name(t) || 'tabs', options: tabs.map(x => ({ text: x.innerText.trim().slice(0, 30) })) }); }
  }
  return out;
}"""

SIGNATURE_JS = """(skip) => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const t = new Set();
  for (const e of document.querySelectorAll('label,legend,button,[role=button],input:not([type=hidden]),textarea,select')) {
    if (!vis(e) && !(e.tagName === 'INPUT' && e.type === 'file')) continue;
    const x = (e.innerText || e.getAttribute('aria-label') || e.placeholder || '').trim().replace(/\\s+/g, ' ').slice(0, 40);
    if (x && !skip.includes(x) && !e.closest('[role=tablist]')) t.add(x);
  }
  return [...t];
}"""

def gaps(sigs):
    """{option: set of field texts} -> fields that some options show and others do not."""
    if len(sigs) < 2: return []
    opts = list(sigs)
    return [{"field": f, "has": [o for o in opts if f in sigs[o]], "lacks": [o for o in opts if f not in sigs[o]]}
            for f in sorted(set().union(*sigs.values())) if any(f not in sigs[o] for o in opts)]

def capture(url, out, name, storage_state=None):
    from playwright.sync_api import sync_playwright  # here, not at the top: Android and compare_styles.py need only gaps()
    import probe_page, drive_checks
    os.makedirs(out, exist_ok=True); allowed = probe_page.intake_hosts(out)
    if not probe_page.host_ok(url, allowed=allowed):
        probe_page.log_action(out, "NOT VERIFIED %s: not a local or staging host; nothing captured" % url); return None
    found, choosers, writes = [], 0, []
    with sync_playwright() as p:
        b = probe_page.launch(p); ctx = b.new_context(viewport={"width": 1280, "height": 900}, storage_state=storage_state, service_workers="block")
        if not drive_checks.shield(ctx):
            b.close(); probe_page.log_action(out, "NOT VERIFIED %s: Playwright is older than 1.48 and cannot block WebSockets; nothing captured" % url); return None
        page = ctx.new_page()
        def guard(route):  # reads reach allowed hosts, so an option can fetch its fields; writes never leave this script
            r = route.request
            if r.method not in drive_checks.READS:
                writes.append(r.url)
                if r.is_navigation_request(): return route.fulfill(status=204)  # a form post: the page stays
                return route.fulfill(status=200, content_type="application/json", body="{}")
            if not probe_page.host_ok(r.url, allowed=allowed):  # another host: only its styles, fonts, images and scripts
                return route.continue_() if r.resource_type in drive_checks.STATIC else route.abort()
            if r.resource_type not in drive_checks.STATIC and probe_page.DESTRUCTIVE.search(r.url) and not r.is_navigation_request(): return route.abort()
            probe_page.serve(route, allowed)
        ctx.route("**/*", guard)
        def left():
            """True when the browser is no longer on the screen we were asked about: another host or a login page."""
            if probe_page.host_ok(page.url, allowed=allowed) and not probe_page.is_gated(url, page.url): return False
            probe_page.log_action(out, "NOT VERIFIED %s: redirected to %s; the variants of this screen were not compared" % (url, probe_page.clean(page.url))); return True
        def load():
            try: probe_page.goto(page, url, wait_until="networkidle"); page.wait_for_timeout(300)
            except Exception as ex:
                probe_page.log_action(out, "NOT VERIFIED %s: page did not load (%s)" % (url, str(ex)[:80])); return False
            return not left()
        if not load(): b.close(); return None
        todo = page.evaluate(CHOOSERS_JS); choosers = len(todo)
        for c in todo:
            sigs = {}
            if not load(): b.close(); return None
            page.evaluate(CHOOSERS_JS)
            skip = [o["text"] for o in c["options"]] + [c["label"]]
            for j, o in enumerate(c["options"]):
                if c["kind"] == "select": page.select_option('[data-shingan-chooser="%d"]' % c["id"], o["value"])
                else: page.click('[data-shingan-opt="%d-%d"]' % (c["id"], j))
                page.wait_for_timeout(250)
                if left(): b.close(); return None
                sigs[o["text"] or str(j)] = set(page.evaluate(SIGNATURE_JS, skip))
            found += [dict(g, chooser=c["label"]) for g in gaps(sigs)]
        page.goto("about:blank"); page.wait_for_timeout(200); b.close()
    with open(os.path.join(out, "%s-variants.json" % name), "w", encoding="utf-8") as f: json.dump(found, f, indent=1, ensure_ascii=False)
    probe_page.log_action(out, "variants %s: %d choosers, %d differ" % (name, choosers, len({(g["chooser"], g["field"]) for g in found})))
    if writes: probe_page.log_action(out, "variants %s: %d writes blocked (answered by the script, nothing saved)" % (name, len(writes)))
    return found

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    capture(*sys.argv[1:])
