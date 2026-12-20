import json, os, tempfile, unittest
import helpers  # noqa: F401
import compare_styles as cs

def style(role, **kw):
    s = {"role": role, "text": kw.pop("text", "x"), "fontFamily": "Roboto", "fontSize": "16px", "fontWeight": "400", "lineHeight": "24px",
         "color": "rgb(17, 24, 39)", "bg": "rgba(0, 0, 0, 0)", "radius": "0px", "padding": "0px", "height": 20, "width": 50}
    s.update(kw); return s

def checks(styles, **kw):
    d = {"styles": styles, "fonts": {"used": [], "failed": []}, "leftovers": [], "images": {"broken": [], "stretched": []},
         "links": [], "formats": {"dates": [], "money": []}}
    d.update(kw); return d

class Compare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = self.tmp.name
    def tearDown(self): self.tmp.cleanup()

    def put(self, screen, data, width=1280, module="main", name="checks"):
        d = os.path.join(self.root, "evidence", module); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "%s-%s-%d.json" % (screen, name, width) if name == "checks" else "%s-%s.json" % (screen, name)), "w") as f: json.dump(data, f)

    def five_screens(self, odd=None):
        for i in range(5):
            size = odd if (odd and i == 4) else "24px"
            self.put("s%d" % i, checks([style("h1", fontSize=size), style("button", height=40, text="Save")]))

    def test_odd_one_out_flagged(self):
        self.five_screens(odd="20px")
        m = [x for x in cs.compare(self.root)["style_mismatches"] if (x["role"], x["prop"]) == ("h1", "fontSize")]
        self.assertEqual(m[0]["majority"], "24px"); self.assertEqual(m[0]["odd"], [{"value": "20px", "screens": ["main/s4"]}])

    def test_a_difference_that_shows_only_at_375_is_found(self):
        for i in range(4):
            self.put("s%d" % i, checks([style("h1", fontSize="24px")]))
            self.put("s%d" % i, checks([style("h1", fontSize="14px" if i == 3 else "20px")]), width=375)
        m = cs.compare(self.root)["style_mismatches"]
        self.assertEqual([(x["prop"], x.get("width"), x["odd"][0]["screens"]) for x in m], [("fontSize", 375, ["main/s3"])])

    def test_odd_one_out_with_exactly_three_screens(self):
        for i in range(3): self.put("s%d" % i, checks([style("h1", fontSize="20px" if i == 2 else "24px")]))
        self.assertTrue(any(m["prop"] == "fontSize" for m in cs.compare(self.root)["style_mismatches"]))

    def test_capture_with_wrong_real_width_is_ignored(self):
        for i in range(4): self.put("s%d" % i, checks([style("h1")]))
        bad = checks([style("h1", fontSize="12px")]); bad["viewport"] = [375, 900]  # file says 1280, browser was still at 375
        self.put("s4", bad)
        r = cs.compare(self.root)
        self.assertEqual(r["style_mismatches"], [])
        self.assertEqual(r["skipped_views"], ["main/s4 at 1280 (browser was 375 wide)"])
        self.assertTrue(any("skipped" in l for l in cs.main(self.root)))

    def test_no_1280_captures_is_not_reported_as_clean(self):
        for i in range(3): self.put("s%d" % i, checks([style("h1")]), width=375)
        self.assertTrue(any("no 1280" in l for l in cs.main(self.root)))
        self.assertFalse(any("no consistency problems" in l for l in cs.main(self.root)))

    def test_no_flag_when_all_same(self):
        self.five_screens()
        self.assertEqual(cs.compare(self.root)["style_mismatches"], [])

    def test_no_flag_under_three_screens(self):
        self.put("a", checks([style("h1", fontSize="24px")])); self.put("b", checks([style("h1", fontSize="20px")]))
        self.assertEqual(cs.compare(self.root)["style_mismatches"], [])

    def test_no_flag_without_clear_majority(self):
        for i, v in enumerate(["24px", "24px", "20px", "20px", "18px"]): self.put("s%d" % i, checks([style("h1", fontSize=v)]))
        self.assertEqual(cs.compare(self.root)["style_mismatches"], [])

    def test_font_family_mismatch(self):
        for i in range(4): self.put("s%d" % i, checks([style("body", fontFamily="Arial" if i == 3 else "Roboto")]))
        m = cs.compare(self.root)["style_mismatches"]
        self.assertEqual((m[0]["prop"], m[0]["odd"][0]["value"]), ("fontFamily", "Arial"))

    def test_near_duplicate_colors(self):
        self.put("a", checks([style("body", color="rgb(51, 51, 51)"), style("h1", color="rgb(52, 52, 52)"), style("h2", color="rgb(200, 0, 0)")]))
        near = cs.compare(self.root)["near_colors"]
        self.assertEqual(near, [["rgb(51, 51, 51)", "rgb(52, 52, 52)"]])

    def test_leftovers_and_images_from_all_widths(self):
        self.put("a", checks([], leftovers=[{"match": "undefined", "text": "Total: undefined"}]), width=375)
        self.put("a", checks([], leftovers=[{"match": "undefined", "text": "Total: undefined"}], images={"broken": [{"id": "logo", "alt": ""}], "stretched": []}))
        r = cs.compare(self.root)
        self.assertEqual(r["leftovers"], [{"match": "undefined", "text": "Total: undefined", "screens": ["main/a"]}])
        self.assertEqual(r["broken_images"], [{"id": "logo", "screens": ["main/a"]}])

    def test_failed_fonts(self):
        self.put("a", checks([], fonts={"used": [], "failed": ["Poppins"]}))
        self.assertEqual(cs.compare(self.root)["failed_fonts"], [{"family": "Poppins", "screens": ["main/a"]}])

    def test_capitalization_mix(self):
        labels = ["Save Changes", "Add New Patient", "Delete patient", "Export all records"]
        self.put("a", checks([style("button", text=t) for t in labels]))
        cap = cs.compare(self.root)["capitalization"]
        self.assertEqual(set(cap), {"Title Case", "Sentence case"})

    def test_synonym_actions(self):
        self.put("a", checks([style("button", text="Delete patient")])); self.put("b", checks([style("button", text="Remove invoice")]))
        self.assertEqual(cs.compare(self.root)["synonyms"], [{"words": ["delete", "remove"], "examples": ["Delete patient", "Remove invoice"]}])

    def test_date_and_money_formats(self):
        self.put("a", checks([], formats={"dates": ["19/12/2026"], "money": ["₹1,200.00"]}))
        self.put("b", checks([], formats={"dates": ["2026-12-20"], "money": ["Rs 500"]}))
        r = cs.compare(self.root)
        self.assertEqual(sorted(r["date_formats"]), ["day/month/year numbers", "year-month-day"])
        self.assertEqual(sorted(r["money_formats"]), ["Rs, no decimals", "₹, 2 decimals"])

    def test_states_and_dead_links(self):
        self.put("a", [{"role": "button", "text": "Save", "hover_changed": True, "focus_visible": True},
                       {"role": "button", "text": "Cancel", "hover_changed": False, "focus_visible": False}], name="states")
        with open(os.path.join(self.root, "evidence", "main", "a-console-network.log"), "w") as f: f.write("deadlink 404 http://localhost:3000/help\n")
        r = cs.compare(self.root)
        self.assertEqual(r["hover_gaps"], [{"role": "button", "no_hover": ["Cancel"], "with_hover": 1, "screens": ["main/a"]}])
        self.assertEqual(r["no_focus"], [{"role": "button", "text": "Cancel", "screen": "main/a"}])
        self.assertEqual(r["dead_links"], [{"status": "404", "url": "http://localhost:3000/help", "screens": ["main/a"]}])

    def test_writes_json_and_lines(self):
        self.five_screens(odd="20px")
        lines = cs.main(self.root)
        self.assertTrue(os.path.exists(os.path.join(self.root, "evidence", "consistency.json")))
        self.assertTrue(any("h1 fontSize: 24px on 4 screens; 20px on main/s4" in l for l in lines), lines)

    def test_empty_folder(self):
        self.assertEqual(cs.compare(self.root)["style_mismatches"], [])

class Scale(Compare):
    def test_too_many_sizes_families_weights(self):
        for i in range(8): self.put("s%d" % i, checks([style("p", fontSize="%dpx" % (10 + 2 * i), fontFamily="F%d, sans" % (i % 3), fontWeight=str(100 * (i % 6 + 1)))]))
        kinds = {x["kind"] for x in cs.compare(self.root)["scale"]}
        self.assertEqual(kinds, {"text sizes", "font families", "font weights"})

    def test_sizes_one_px_apart_on_three_screens(self):
        for i in range(3): self.put("s%d" % i, checks([style("p", fontSize="14px"), style("p", fontSize="15px")]))
        self.assertEqual([x["kind"] for x in cs.compare(self.root)["scale"]], ["sizes 1px apart"])

    def test_one_px_apart_on_two_screens_is_fine(self):
        for i in range(2): self.put("s%d" % i, checks([style("p", fontSize="14px"), style("p", fontSize="15px")]))
        self.assertEqual(cs.compare(self.root)["scale"], [])

    def test_line_height_normal_and_zero_not_compared(self):
        for i in range(5): self.put("s%d" % i, checks([style("h1", lineHeight="normal" if i == 4 else ("0px" if i == 3 else "24px"))]))
        self.assertFalse(any(m["prop"] == "lineHeight" for m in cs.compare(self.root)["style_mismatches"]))

if __name__ == "__main__":
    unittest.main()
