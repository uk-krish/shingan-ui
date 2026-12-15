#!/usr/bin/env python3
"""adb wrapper for shingan-ui. Read-only: screenshots, UI tree, dark theme, font scale, and a press-and-hold that is always cancelled.
Every adb call is appended to <out>/actions.log. System settings it changes are restored even when a step fails.
App-touching commands (screenshot, ui_dump, press_hold) need staging_confirmed=True: the user said in words that the
installed build uses a staging or test backend."""
import os, re, shlex, subprocess, time

class NotVerified(Exception):
    """A live check could not run; the message is the reason to write in coverage.md."""

class Device:
    def __init__(self, adb="adb", serial=None, out=".", staging_confirmed=False):
        self.adb, self.serial, self.out, self.staging = adb, serial, out, staging_confirmed
        os.makedirs(out, exist_ok=True)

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
