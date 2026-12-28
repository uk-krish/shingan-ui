"""Phase A1: the Android driver (tap, type, back, swipe, rotate, wait) tested against a fake adb. No real device was used."""
import os, stat, sys, tempfile, unittest, textwrap
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "shingan-ui", "scripts"))
import android_device as ad
import android_checks as ck

FAKE = textwrap.dedent('''\
    #!/usr/bin/env python3
    import os, sys
    a = sys.argv[1:]
    if a[:2] == ["-s", "EMU1"]: a = a[2:]
    open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + "\\n")
    j = " ".join(a)
    if a[0] == "devices": print("List of devices attached\\nEMU1\\tdevice")
    elif a[:3] == ["shell", "wm", "size"] and len(a) == 4:
        st = os.environ["FAKE_LOG"] + ".size"
        if a[3] == "reset" and os.path.exists(st): os.remove(st)
        elif a[3] != "reset": open(st, "w").write(a[3])
    elif j == "shell wm size":
        st = os.environ["FAKE_LOG"] + ".size"
        print("Physical size: 1080x2400" + (os.environ.get("FAKE_OVERRIDE") or ("\\nOverride size: " + open(st).read() if os.path.exists(st) else "")))
    elif j == "shell date +%m-%d\\ %H:%M:%S.000": print("12-20 10:00:00.000")
    elif a[0] == "logcat": print(open(os.environ["FAKE_LOGCAT"]).read() if os.environ.get("FAKE_LOGCAT") else "")
    elif a[:3] == ["shell", "dumpsys", "package"]: print(open(os.environ["FAKE_PKG"]).read())
    elif j == "shell dumpsys window policy": print(os.environ.get("FAKE_POLICY", ""))
    elif j == "shell wm density": print("Physical density: 420")
    elif "uiautomator" in j: print(open(os.environ["FAKE_DUMP"]).read())
    elif "user_rotation" in j and "get" in j: print("0")
    elif "accelerometer_rotation" in j and "get" in j: print("1")
    elif "screencap" in j: sys.stdout.buffer.write(open(os.environ["FAKE_PNG"], "rb").read())
''')
DUMP = ('<hierarchy><node text="Save" content-desc="" clickable="true" password="false" focused="false" bounds="[100,200][300,280]"/>'
        '<node text="" content-desc="Open menu" clickable="true" password="false" focused="false" bounds="[0,0][100,100]"/>'
        '<node text="" content-desc="" clickable="false" password="true" focused="%s" bounds="[0,300][500,380]"/></hierarchy>')

class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.adb = os.path.join(self.t, "adb"); open(self.adb, "w").write(FAKE); os.chmod(self.adb, 0o755)
        os.environ["FAKE_LOG"] = os.path.join(self.t, "calls"); os.environ["FAKE_DUMP"] = os.path.join(self.t, "dump.xml")
        open(os.environ["FAKE_DUMP"], "w").write(DUMP % "false")
        from PIL import Image
        im = Image.new("RGB", (4, 4), "white"); im.putpixel((0, 0), (0, 0, 0)); os.environ["FAKE_PNG"] = os.path.join(self.t, "s.png"); im.save(os.environ["FAKE_PNG"])
        self.d = ad.Device(adb=self.adb, serial="EMU1", out=os.path.join(self.t, "ev"), staging_confirmed=True)
        from unittest import mock
        pt = mock.patch.object(ad.time, "sleep", lambda s: None); pt.start(); self.addCleanup(pt.stop)
    def calls(self): return open(os.environ["FAKE_LOG"]).read().splitlines() if os.path.exists(os.environ["FAKE_LOG"]) else []

class Actions(Base):
    def test_tap_sends_input_tap_and_logs_it(self):
        self.d.tap(10, 20, "Save")
        self.assertIn("shell input tap 10 20", self.calls())
        self.assertIn("tap 10 20 Save", open(os.path.join(self.d.out, "actions.log")).read())
    def test_tap_by_label_finds_the_centre(self):
        self.d.tap_label("Save", self.d.ui_dump("s1"))
        self.assertIn("shell input tap 200 240", self.calls())
    def test_tap_by_content_desc(self):
        self.d.tap_label("Open menu", self.d.ui_dump("s1"))
        self.assertIn("shell input tap 50 50", self.calls())
    def test_missing_label_is_not_verified(self):
        with self.assertRaisesRegex(ad.NotVerified, "no control labelled"):
            self.d.tap_label("Delete", self.d.ui_dump("s1"))
    def test_back_swipe_and_keys(self):
        self.d.back(); self.d.swipe(1, 2, 3, 4); self.d.key("ENTER")
        c = self.calls()
        self.assertIn("shell input keyevent KEYCODE_BACK", c)
        self.assertIn("shell input swipe 1 2 3 4 300", c)
        self.assertIn("shell input keyevent KEYCODE_ENTER", c)
    def test_unknown_key_is_refused(self):
        with self.assertRaises(ad.NotVerified): self.d.key("POWER")
    def test_no_action_without_the_staging_sentence(self):
        d = ad.Device(adb=self.adb, serial="EMU1", out=self.d.out)
        for fn in (lambda: d.tap(1, 1), d.back, lambda: d.type_text("a"), lambda: d.swipe(1, 2, 3, 4)):
            with self.assertRaisesRegex(ad.NotVerified, "staging"): fn()
        self.assertEqual(self.calls(), [])

class Typing(Base):
    def test_text_is_escaped_for_the_device_shell(self):
        self.d.type_text("Ann Lee & Co")
        self.assertTrue(any(c.startswith("shell input text ") and "Ann%sLee" in c for c in self.calls()))
    def test_typing_into_a_focused_password_field_is_refused(self):
        open(os.environ["FAKE_DUMP"], "w").write(DUMP % "true")
        with self.assertRaisesRegex(ad.NotVerified, "password"):
            self.d.type_text("secret", self.d.ui_dump("s1"))
        self.assertFalse(any("input text" in c for c in self.calls()))
    def test_text_that_adb_cannot_type_is_not_verified(self):
        with self.assertRaisesRegex(ad.NotVerified, "ASCII"): self.d.type_text("café")

class Waiting(Base):
    def test_wait_for_returns_when_the_text_shows(self):
        self.assertTrue(self.d.wait_for("Save", timeout=3, poll=0))
    def test_wait_for_times_out_as_not_verified(self):
        with self.assertRaisesRegex(ad.NotVerified, "did not show"): self.d.wait_for("Done", timeout=0, poll=0)

class Rotation(Base):
    def test_rotation_is_restored_even_when_the_step_fails(self):
        with self.assertRaises(RuntimeError):
            self.d.with_rotation(lambda: (_ for _ in ()).throw(RuntimeError("boom")))
        c = self.calls()
        self.assertIn("shell settings put system user_rotation 1", c)
        self.assertEqual(c[-2:], ["shell settings put system user_rotation 0", "shell settings put system accelerometer_rotation 1"])

class Finder(unittest.TestCase):
    def test_find_returns_none_for_no_match(self):
        self.assertIsNone(ck.find_label(DUMP % "false", "Nope"))
    def test_find_prefers_clickable_nodes(self):
        self.assertEqual(ck.find_label(DUMP % "false", "Save"), (200, 240))

if __name__ == "__main__": unittest.main()

def node(text, bounds, clickable="false", scroll="false"):
    return '<node text="%s" content-desc="" clickable="%s" scrollable="%s" bounds="[%d,%d][%d,%d]"/>' % ((text, clickable, scroll) + tuple(bounds))

class Layout(unittest.TestCase):
    W, H = 1080, 2000
    def lay(self, *nodes): return ck.layout("<hierarchy>%s</hierarchy>" % "".join(nodes), self.W, self.H)

    def test_text_past_the_screen_edge_is_cut_off(self):
        self.assertEqual([x["text"] for x in self.lay(node("Reports", (900, 300, 1300, 380)))["cut_off"]], ["Reports"])
    def test_text_inside_the_screen_is_fine(self):
        self.assertEqual(self.lay(node("Reports", (100, 300, 500, 380)))["cut_off"], [])
    def test_a_row_that_scrolls_may_peek_past_the_edge(self):
        scroller = '<node text="" clickable="false" scrollable="true" bounds="[0,300][1080,380]">%s</node>' % node("Reports", (900, 300, 1300, 380), "true")
        self.assertEqual(self.lay(scroller)["cut_off"], [])
    def test_text_wider_than_a_parent_that_does_not_scroll_is_cut_off(self):
        box = '<node text="" clickable="false" scrollable="false" bounds="[0,300][500,380]">%s</node>' % node("Collections", (300, 300, 800, 380))
        self.assertEqual([x["text"] for x in self.lay(box)["cut_off"]], ["Collections"])
    def test_the_same_title_twice_at_the_top_is_found(self):
        self.assertEqual([x["text"] for x in self.lay(node("Customers", (40, 100, 500, 180)), node("customers", (40, 200, 500, 280)))["double_titles"]], ["Customers"])
    def test_the_same_word_low_on_the_screen_or_on_buttons_is_fine(self):
        self.assertEqual(self.lay(node("Save", (40, 1500, 500, 1580)), node("Save", (40, 1700, 500, 1780)), node("Open", (40, 100, 500, 180), "true"), node("Open", (40, 200, 500, 280), "true"))["double_titles"], [])

class LayoutInLog(Base):
    def test_the_probe_line_counts_layout_problems_only_when_there_are_some(self):
        open(os.environ["FAKE_DUMP"], "w").write("<hierarchy>%s%s</hierarchy>" % (node("Customers", (40, 100, 500, 180)), node("Customers", (40, 200, 500, 280))))
        self.d.probe("home")
        self.assertRegex(open(os.path.join(self.d.out, "actions.log")).read(), r"probe home \d+dp: \d+ small targets, \d+ unlabeled controls, 1 double titles")
