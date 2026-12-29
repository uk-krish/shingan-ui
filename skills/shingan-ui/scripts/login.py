#!/usr/bin/env python3
"""Keep a signed-in browser session for the scripts. Usage: python3 scripts/login.py <url> <role> <shingan-ui folder>
A browser window opens. You sign in yourself, then close the window. The script never sees or types the password.
The session is written to <folder>/auth/<role>.json (readable by you only, ignored by git). Pass it with --state.
Needs a screen, so run it on your own computer. Use a test account: the file can sign in as you until it expires."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import probe_page

def allowed_only(state, allowed):
    """Drop cookies and storage of any other host, so a redirect to production during sign-in is not kept."""
    def ok(host): return probe_page.host_ok("http://%s/" % host, allowed=allowed) or any(a.endswith("." + host) for a in allowed)
    return {"cookies": [c for c in state.get("cookies", []) if ok(c["domain"].lstrip("."))],
            "origins": [o for o in state.get("origins", []) if probe_page.host_ok(o["origin"], allowed=allowed)]}

def login(url, role, folder, seconds=600, headless=False, on_open=None):
    """Path of the saved session, or None when the host is not allowed or nothing was signed in."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", role): raise ValueError("role: letters, digits, - and _ only")
    allowed = probe_page.intake_hosts(os.path.join(folder, "x"))
    if not probe_page.host_ok(url, allowed=allowed): return None
    state, end = None, time.time() + seconds
    with sync_playwright() as p:
        b = p.chromium.launch(headless=headless); ctx = b.new_context(); page = ctx.new_page()
        page.goto(url, wait_until="load")
        if on_open: on_open(page)
        while True:  # the session is read while the window is open; once it is closed it cannot be read
            try:
                state = ctx.storage_state()
                if not ctx.pages or time.time() > end: break
                ctx.pages[0].wait_for_timeout(500)
            except Exception: break
        try: b.close()
        except Exception: pass
    state = state and allowed_only(state, allowed)
    if not state or not (state.get("cookies") or state.get("origins")): return None
    auth = os.path.join(folder, "auth"); os.makedirs(auth, mode=0o700, exist_ok=True)
    with open(os.path.join(auth, ".gitignore"), "w") as f: f.write("*\n")
    path = os.path.join(auth, role + ".json")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(state, f)
    os.chmod(path, 0o600)
    return path

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    path = login(*sys.argv[1:])
    print("session saved: %s (cookies were saved; this does not prove you were signed in)" % path if path else "nothing saved: the host is not local or staging, or no one signed in"); sys.exit(0 if path else 3)
