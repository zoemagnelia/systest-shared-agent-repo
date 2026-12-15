import importlib.util, json, os, sys, tempfile, unittest
import openpyxl

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("ai", os.path.join(ROOT, "adrian_import.py"))
AI = importlib.util.module_from_spec(spec); spec.loader.exec_module(AI)


def sheet(path, head, rows, tabs=("latest", "older")):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = tabs[0]
    ws.append(head)
    for r in rows:
        ws.append(r)
    wb.create_sheet(tabs[1]).append(["ID"])
    wb.save(path)


class Adrian(unittest.TestCase):
    def test_header_name_mapping_cells_and_labs(self):
        with tempfile.TemporaryDirectory() as d:
            sheet(os.path.join(d, "CRITL Feature File Testing.xlsx"),
                  ["ID", "Title", "Subsystem", "Status", "Low_speed", "Mid_speed", "High_speed"],
                  [["S4SYSV-1", "t1", "Flight Sensors", "Claimed", "Passes*", "N/A", None],
                   ["S4SYSV-2", "t2", "Powered Network", "Claimed", "Passes (SCITL2)", "Handling limits issue", "KeyError: x"]])
            # SCITL2 has two extra columns BEFORE the speeds: mapped by name, not index
            sheet(os.path.join(d, "SCITL2 Feature File Testing.xlsx"),
                  ["ID", "Title", "Type", "Subsystem", "Status", "Toyota?", "TC Link", "Low_speed", "Mid_speed", "High_speed"],
                  [["S4SYSV-2", "t2", "x", "Powered Network", "Claimed", None, "Link", "Passes", "Sim Monitor fault", "Failed lab setup"]])
            base = os.path.join(d, "base.json")
            json.dump({"summary": {"eff_pass_pct": 93}, "tests": {"1": {"iters": [{"speed": "low", "result": "Passes*", "lab": "CRITL"}]},
                                                                     "2": {"iters": [{"speed": "low", "result": "Passes (SCITL2)", "lab": "SCITL2"},
                                                                                     {"speed": "mid", "result": "Handling limits issue", "lab": "CRITL"},
                                                                                     {"speed": "high", "result": "KeyError: x", "lab": "CRITL"}]}}}, open(base, "w"))
            out = os.path.join(d, "out.json")
            AI.main(["--src", d, "--base", base, "--out", out])
            r = json.load(open(out))
        self.assertEqual(r["summary"], {"eff_pass_pct": 93})                       # headline untouched
        c, s = r["by_lab"]["CRITL"], r["by_lab"]["SCITL2"]
        self.assertTrue(c["matches_headline_cells"])
        self.assertEqual((c["tests"], c["pass"], c["handling"], c["review"], c["cells_from_other_lab"]), (2, 1, 1, 1, 1))   # "Passes (SCITL2)" left out
        self.assertEqual(c["tests_detail"]["2"]["verdict"], "review")
        self.assertEqual((s["pass"], s["setup_abort"], s["real_fail"], s["verification_runs"], s["eff_pass_pct"]), (1, 1, 1, 2, 50))
        self.assertEqual(s["tests_detail"]["2"]["iters"][1]["category"], "setup_abort")

    def test_missing_column_fails_loud(self):
        with tempfile.TemporaryDirectory() as d:
            sheet(os.path.join(d, "CRITL Feature File Testing.xlsx"), ["ID", "Title"], [])
            with self.assertRaises(SystemExit):
                AI.read_sheet(os.path.join(d, "CRITL Feature File Testing.xlsx"), "CRITL")


if __name__ == "__main__":
    unittest.main()
