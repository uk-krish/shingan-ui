#!/usr/bin/env python3
"""adb wrapper for shingan-ui: screenshots, UI tree, dark theme, font scale, rotation, a press-and-hold that is always cancelled,
and the drive actions tap, type_text, key, back, swipe and wait_for (staging only; every one is logged).
Every adb call is appended to <out>/actions.log. System settings it changes are restored even when a step fails.
App-touching commands (screenshot, ui_dump, press_hold) need staging_confirmed=True: the user said in words that the
installed build uses a staging or test backend."""
import json, os, re, shlex, subprocess, time
import android_checks as ck

class NotVerified(Exception):
    """A live check could not run; the message is the reason to write in coverage.md."""

class Device:
    def __init__(self, adb="adb", serial=None, out=".", staging_confirmed=False):
        self.adb, self.serial, self.out, self.staging, self.role = adb, serial, out, staging_confirmed, None
        os.makedirs(out, exist_ok=True)

    @classmethod
    def for_run(cls, folder, **kw):
        """A Device whose staging sentence comes from run.json (answers.backend_confirmed == yes), never from the caller."""
        try: yes = json.load(open(os.path.join(folder, "run.json"), encoding="utf-8")).get("answers", {}).get("backend_confirmed") == "yes"
        except (OSError, ValueError, AttributeError): yes = False
        kw.setdefault("out", os.path.join(folder, "evidence", "android"))
        return cls(staging_confirmed=yes, **kw)

    def log(self, text):
        with open(os.path.join(self.out, "actions.log"), "a") as f: f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))

    def _run(self, args, binary=False, serial=True):
        cmd = [self.adb] + (["-s", self.serial] if serial and self.serial else []) + list(args)
        self.log("adb " + " ".join(args))
        try: r = subprocess.run(cmd, capture_output=True, timeout=60)
        except FileNotFoundError: raise NotVerified("adb was not found on this computer")
        except subprocess.TimeoutExpired: raise NotVerified("adb did not answer within 60 seconds (%s)" % " ".join(args))
        if r.returncode: raise NotVerified("adb %s failed: %s" % (" ".join(args), r.stderr.decode(errors="replace").strip()))
        return r.stdout if binary else r.stdout.decode(errors="replace")

    def _need_staging(self):
        if not self.staging: raise NotVerified("the user has not said the installed build uses a staging or test backend; no command that touches the app was run")

    def connect(self):
        serial = self._connect()
        self._mark_start()
        return serial

    def _connect(self):
        lines = [l.split() for l in self._run(["devices"], serial=False).splitlines()[1:] if l.strip()]
        if not lines: raise NotVerified("no device or emulator attached to adb")
        bad = [l for l in lines if l[1] != "device"]
        good = [l[0] for l in lines if l[1] == "device"]
        if self.serial:
            if self.serial in good: return self.serial
            st = next((l[1] for l in lines if l[0] == self.serial), "not attached")
            raise NotVerified("device %s is %s%s" % (self.serial, st, ": accept the USB debugging prompt on the phone" if st == "unauthorized" else ""))
        if not good and bad: raise NotVerified("device %s is %s%s" % (bad[0][0], bad[0][1], ": accept the USB debugging prompt on the phone" if bad[0][1] == "unauthorized" else ""))
        if len(good) > 1: raise NotVerified("two or more devices attached (%s); pass a serial" % ", ".join(good))
        self.serial = good[0]
        return self.serial

    def _mark_start(self):
        """Remember the device clock so logcat_errors reads only this run's lines."""
        t = self._run(["shell", "date", "+%m-%d\\ %H:%M:%S.000"]).strip()
        self.since = t if re.fullmatch(r"\d\d-\d\d \d\d:\d\d:\d\d\.\d+", t) else None

    def density(self):
        m = re.search(r"(\d+)", self._run(["shell", "wm", "density"]).split(":")[-1])
        return int(m.group(1)) / 160.0 if m else 1.0

    def start(self, target, package=None):
        """Open a screen without tapping: a deep link (contains ://) or an activity component (package/.Activity).
        The device shell re-parses the line, so the target is quoted. Pass package to pin a deep link to the staging build."""
        self._need_staging()
        if "://" in target:
            args = ["shell", "am", "start", "-a", "android.intent.action.VIEW"] + (["-p", package] if package else []) + ["-d", shlex.quote(target)]
        elif re.fullmatch(r"[\w.]+/[\w.$]+", target): args = ["shell", "am", "start", "-n", target]
        else: raise NotVerified("not a deep link or an activity name (package/.Activity): %r" % target)
        self._run(args)
        time.sleep(1.0)

    def _path(self, name, ext):
        if os.path.basename(name) != name: raise NotVerified("evidence name must be a plain file name: %r" % name)
        return os.path.join(self.out, name if name.endswith(ext) else name + ext)

    def _save_png(self, name, data):
        path = self._path(name, ".png")
        try:
            import io
            from PIL import Image
            if len(Image.open(io.BytesIO(data)).convert("RGB").getcolors(maxcolors=2) or []) == 1:
                raise NotVerified("the screen came back as one flat colour (a secure window blocks screenshots)")
        except ImportError: pass
        open(path, "wb").write(data)
        return path

    def screenshot(self, name):
        self._need_staging()
        return self._save_png(name, self._run(["exec-out", "screencap", "-p"], binary=True))

    def ui_dump(self, name):
        self._need_staging()
        xml = re.sub(r"UI hierchary dumped to:.*$", "", self._run(["exec-out", "uiautomator", "dump", "/dev/tty"]), flags=re.S).strip()
        if not xml.lstrip().startswith("<"): raise NotVerified("uiautomator gave no UI tree: %s" % xml[:120])
        path = self._path(name, ".xml")
        open(path, "w", encoding="utf-8").write(xml)
        return path

    def _restore(self, args, what):
        try: self._run(args)
        except NotVerified: raise NotVerified("could not restore %s; run on the device: adb shell %s" % (what, " ".join(args[1:])))

    def with_dark(self, fn):
        self._need_staging()
        m = re.search(r"Night mode:\s*(\w+)", self._run(["shell", "cmd", "uimode", "night"]))
        orig = m.group(1) if m else "no"
        if orig not in ("yes", "no", "auto"): raise NotVerified("night mode is %r (custom); left untouched, dark pass not run" % orig)
        self._run(["shell", "cmd", "uimode", "night", "yes"])
        try: return fn()
        finally: self._restore(["shell", "cmd", "uimode", "night", orig], "night mode (%s)" % orig)

    def with_font_scale(self, scale, fn):
        self._need_staging()
        orig = self._run(["shell", "settings", "get", "system", "font_scale"]).strip()
        self._run(["shell", "settings", "put", "system", "font_scale", str(scale)])
        try: return fn()
        finally:
            if orig in ("", "null"): self._restore(["shell", "settings", "delete", "system", "font_scale"], "font scale (unset)")
            else: self._restore(["shell", "settings", "put", "system", "font_scale", orig], "font scale (%s)" % orig)

    def press_hold(self, x, y, name):
        self._need_staging()
        sdk = int(self._run(["shell", "getprop", "ro.build.version.sdk"]).strip() or 0)
        if sdk < 29: raise NotVerified("pressed look needs Android 10 (API 29) or newer; this device is API %d" % sdk)
        # One on-device command: DOWN, a short wait, screenshot, CANCEL. Python never sits between DOWN and CANCEL, so the
        # finger is down for roughly one screenshot (about half a second on most phones). A very slow device can still
        # reach its long-press time (about 0.5 s); the doc says so.
        chain = "input motionevent DOWN %d %d; sleep 0.1; screencap -p; input motionevent CANCEL %d %d" % (x, y, x, y)
        try: data = self._run(["exec-out", "sh", "-c", shlex.quote(chain)], binary=True)
        finally: self._run(["shell", "input", "motionevent", "CANCEL", str(x), str(y)])
        return self._save_png(name, data)

    # ---- drive actions (A1). All need the staging sentence and are logged to actions.log. ----
    KEYS = {"BACK", "ENTER", "TAB", "DEL", "DPAD_DOWN", "DPAD_UP", "DPAD_LEFT", "DPAD_RIGHT", "MENU", "SEARCH"}

    def tap(self, x, y, label=""):
        self._need_staging()
        self.log("tap %d %d %s" % (x, y, label))
        self._run(["shell", "input", "tap", str(int(x)), str(int(y))])
        time.sleep(0.5)

    def tap_label(self, label, dump_path):
        """Tap the control whose text or content-desc is `label` in a dump made by ui_dump."""
        pos = ck.find_label(open(dump_path, encoding="utf-8").read(), label)
        if not pos: raise NotVerified("no control labelled %r in the UI tree" % label)
        self.tap(pos[0], pos[1], label)

    def key(self, name):
        self._need_staging()
        if name not in self.KEYS: raise NotVerified("key %r is not allowed (use one of %s)" % (name, ", ".join(sorted(self.KEYS))))
        self.log("key " + name)
        self._run(["shell", "input", "keyevent", "KEYCODE_" + name])
        time.sleep(0.4)

    def back(self): self.key("BACK")

    def swipe(self, x1, y1, x2, y2, ms=300):
        self._need_staging()
        self.log("swipe %d %d %d %d" % (x1, y1, x2, y2))
        self._run(["shell", "input", "swipe"] + [str(int(v)) for v in (x1, y1, x2, y2, ms)])
        time.sleep(0.5)

    def type_text(self, text, dump_path=None):
        """Type into the focused field. Refuses a focused password field (when the latest dump is given) and non-ASCII text."""
        self._need_staging()
        if not text.isascii(): raise NotVerified("adb can type ASCII only; %r was not typed" % text[:20])
        if dump_path and re.search(r'<node\b[^>]*password="true"[^>]*focused="true"|<node\b[^>]*focused="true"[^>]*password="true"', open(dump_path, encoding="utf-8").read()):
            raise NotVerified("the focused field is a password field; the skill never types passwords")
        self.log("type %d characters" % len(text))
        self._run(["shell", "input", "text", shlex.quote(text.replace(" ", "%s"))])

    def wait_for(self, text, timeout=10, poll=1.0):
        """Poll the UI tree until some node shows `text`; Not verified on timeout."""
        end = time.monotonic() + timeout
        while True:
            xml = open(self.ui_dump("wait"), encoding="utf-8").read()
            if ck.find_label(xml, text) or ('text="%s"' % text) in xml: return True
            if time.monotonic() >= end: raise NotVerified("%r did not show within %s seconds" % (text, timeout))
            time.sleep(poll)

    CRASH = re.compile(r"FATAL EXCEPTION|ANR in |has died|AndroidRuntime")

    def logcat_errors(self, package=None, limit=20):
        """Read-only. Error lines since connect() that look like a crash, an ANR or a dead process (or that name the package). Never clears the log."""
        self._need_staging()
        args = ["logcat", "-d", "-v", "brief", "-b", "main,crash"] + (["-T", self.since] if getattr(self, "since", None) else []) + ["*:E"]
        hits = [l.strip() for l in self._run(args).splitlines() if l.strip() and (self.CRASH.search(l) or (package and package in l))][:limit]
        self.log("logcat %d error lines" % len(hits))
        for l in hits: self.log("logcat error: " + l[:160])
        return hits

    def home_and_return(self, package, wait=3):
        """Lifecycle check: send the app to the background with Home, wait, bring it back to the front. Does not restart it."""
        self._need_staging()
        if not re.fullmatch(r"[\w.]+", package): raise NotVerified("not a package name: %r" % package)
        self.log("home and return " + package)
        self._run(["shell", "input", "keyevent", "KEYCODE_HOME"]); time.sleep(wait)
        self._run(["shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"]); time.sleep(1)

    def sleep_and_wake(self, wait=2):
        """Lifecycle check: screen off, wait, screen on. Refused on a phone with a PIN, pattern or password (or when that cannot be told): it would stay locked."""
        self._need_staging()
        if set(re.findall(r"\bsecure=(true|false)", self._run(["shell", "dumpsys", "window", "policy"]))) != {"false"}:
            raise NotVerified("the phone has a PIN, pattern or password, or it could not be read; it was not put to sleep, because the skill never unlocks a phone")
        self.log("sleep and wake")
        self._run(["shell", "input", "keyevent", "KEYCODE_SLEEP"])
        try: time.sleep(wait)
        finally:
            self._run(["shell", "input", "keyevent", "KEYCODE_WAKEUP"])
            self._run(["shell", "wm", "dismiss-keyguard"])

    def permissions(self, package):
        """Read-only: which permissions the app asks for, and which of the runtime ones are granted. Changes nothing."""
        self._need_staging()
        if not re.fullmatch(r"[\w.]+", package): raise NotVerified("not a package name: %r" % package)
        text = self._run(["shell", "dumpsys", "package", package])
        req, inreq = [], False
        for l in text.splitlines():
            if l.strip() == "requested permissions:": inreq = True; continue
            if inreq:
                if l.startswith("    ") and not l.startswith("     ") and re.fullmatch(r"[\w.]+", l.strip()): req.append(l.strip())
                else: inreq = False
        run = re.findall(r"^\s+([\w.]+): granted=(true|false)", text.split("runtime permissions:", 1)[1] if "runtime permissions:" in text else "", re.M)
        got, den = [n for n, g in run if g == "true"], [n for n, g in run if g == "false"]
        self.log("permissions %s: %d requested, %d granted, %d denied" % (package, len(req), len(got), len(den)))
        return {"requested": req, "granted": got, "denied": den}

    def double_tap(self, x, y, label=""):
        self.tap(x, y, label); self.tap(x, y, label)

    def keyboard_shown(self):
        self._need_staging()
        return "mInputShown=true" in self._run(["shell", "dumpsys", "input_method"])

    def restart(self, package, target):
        """The Android 'refresh': force-stop the app, then open `target` again. Never clears app data."""
        self._need_staging()
        if not re.fullmatch(r"[\w.]+", package): raise NotVerified("not a package name: %r" % package)
        self._run(["shell", "am", "force-stop", package])
        self.start(target, package=package)

    def _size(self):
        """(width px, height px, override 'WxH' or None) from `wm size`."""
        t = self._run(["shell", "wm", "size"])
        phys = re.search(r"Physical size:\s*(\d+)x(\d+)", t); over = re.search(r"Override size:\s*(\d+)x(\d+)", t)
        if not phys: raise NotVerified("wm size gave no screen size: %s" % t.strip()[:80])
        w, h = map(int, (over or phys).groups())
        return w, h, ("%sx%s" % over.groups()) if over else None

    def with_width_dp(self, dp, fn):
        """Run fn with the screen `dp` wide (360 small phone, 411 phone, 800 tablet); the old size comes back even when fn fails."""
        self._need_staging()
        w, h, over = self._size()
        self._run(["shell", "wm", "size", "%dx%d" % (round(dp * self.density()), h)])
        try: return fn()
        finally: self._restore(["shell", "wm", "size", over or "reset"], "screen size (%s)" % (over or "reset"))

    def as_role(self, role):
        """Say which role is signed in now (the user signs in, never the skill). Probe files are then named <screen>@<role>-<W>dp."""
        slug = re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")
        if not slug: raise NotVerified("not a role name: %r" % role)
        self.role = slug; self.log("role " + slug)

    def probe(self, name):
        """Screenshot and UI tree at the current width, then touch-target and label counts, logged as `probe <name> <W>dp: ...`."""
        w, _, _ = self._size()
        dp = round(w / self.density())
        fn = "%s%s-%ddp" % (re.sub(r"[^\w.-]+", "-", name).strip("-") or "screen", "@" + self.role if self.role else "", dp)  # a route like /patients/new is not a file name
        self.screenshot(fn); xml = open(self.ui_dump(fn), encoding="utf-8").read()
        small, nolabel = ck.touch_target(xml, self.density()), ck.no_label(xml)
        lay = dict(ck.layout(xml, w, self._size()[1]), lowercase=ck.lowercase_labels(xml), raw=ck.raw_values(xml))
        extra = "".join(", %d %s" % (len(lay[k]), s) for k, s in (("cut_off", "cut-off"), ("double_titles", "double titles"), ("lowercase", "lowercase labels"), ("raw", "raw values")) if lay[k])
        self.log("probe %s %ddp: %d small targets, %d unlabeled controls%s" % (name, dp, len(small), len(nolabel), extra))
        self.layout_hits = lay
        return small, nolabel

    def variants(self, name, options, before=None):
        """Open each option of a chooser (call `before()` first to open it, when it is a sheet), dump the screen, and list fields only some options show.
        Logs `variants <name>: N options, G differ`. Nothing is submitted."""
        from variants import gaps
        self._need_staging(); sigs = {}; slug = re.sub(r"[^\w.-]+", "-", name).strip("-") or "x"
        for i, opt in enumerate(options):
            if before: before()
            self.tap_label(opt, self.ui_dump("variant-%s-%d" % (slug, i)))
            sigs[opt] = ck.texts(open(self.ui_dump("variant-%s-%d-after" % (slug, i)), encoding="utf-8").read()) - set(options)
        found = gaps(sigs)
        self.log("variants %s: %d options, %d differ" % (name, len(options), len(found)))
        return found

    def year_range(self, name, limit=60):
        """With a year list open, scroll it to both ends and return (first, last). Chooses nothing. Logs `years <name>: F to L`.
        A dump holds only the rows on the screen, so one dump is never enough."""
        self._need_staging(); seen = set()
        def look():
            ys, box = ck.years(open(self.ui_dump("years"), encoding="utf-8").read())
            if not ys: raise NotVerified("no list of years is open on this screen (%s)" % name)
            seen.update(ys); return ys, box
        now, box = look()
        for up in (True, False):
            for _ in range(limit):
                x, hi, lo = (box[0] + box[2]) // 2, box[1] + (box[3] - box[1]) // 5, box[3] - (box[3] - box[1]) // 5
                self.swipe(x, lo if up else hi, x, hi if up else lo)
                before = now; now, box = look()
                if now == before: break
            else: raise NotVerified("the year list did not reach the end after %d swipes (seen %d to %d)" % (limit, min(seen), max(seen)))
        self.log("years %s: %d to %d" % (name, min(seen), max(seen)))
        return min(seen), max(seen)

    def with_rotation(self, fn):
        """Landscape for fn, then back to the original auto-rotate and rotation, even when fn fails."""
        self._need_staging()
        auto = self._run(["shell", "settings", "get", "system", "accelerometer_rotation"]).strip() or "1"
        rot = self._run(["shell", "settings", "get", "system", "user_rotation"]).strip()
        rot = rot if rot.isdigit() else "0"
        self._run(["shell", "settings", "put", "system", "accelerometer_rotation", "0"])
        self._run(["shell", "settings", "put", "system", "user_rotation", "1"])
        try: return fn()
        finally:
            self._restore(["shell", "settings", "put", "system", "user_rotation", rot], "rotation (%s)" % rot)
            self._restore(["shell", "settings", "put", "system", "accelerometer_rotation", auto], "auto-rotate (%s)" % auto)
