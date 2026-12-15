import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, os.path.expanduser("~/lab-team/worktrees/dev-sandbox"))
os.environ["USID_TAG_CACHE"] = os.path.join(tempfile.mkdtemp(prefix="ptkb-"), "c.json")
import all_labs_functions as alf

class SelectHosts(unittest.TestCase):
    def test_real_hosts_json_picks_sim_not_mdc(self):
        sel = alf._select_lab_hosts([h for h in alf.HOSTS if h.get("type") == "host"])
        for lab in ("scitl1", "scitl2", "critl", "itl1"):
            self.assertTrue(sel[lab]["sim"]["label"].startswith("sim-"), (lab, sel[lab]["sim"]))
            self.assertEqual(sel[lab]["maint"]["user"], "itl.service")
        self.assertEqual(sel["scitl1"]["sim"]["ip"], "10.1.186.64")
        self.assertIsNone(sel["mcl"]["sim"])  # unchanged: mcl never had a joby host

    def test_order_independent_and_fallback(self):
        mk = lambda l, u: {"lab": "x", "label": l, "user": u, "ip": "1.1.1.1"}
        for order in ([mk("mdc2-x","joby"), mk("sim-x","joby"), mk("mdc1-x","joby")],
                      [mk("sim-x","joby"), mk("mdc1-x","joby"), mk("mdc2-x","joby")]):
            self.assertEqual(alf._select_lab_hosts(order)["x"]["sim"]["label"], "sim-x")
        # no sim- label: first non-mdc joby host, never an mdc
        fb = alf._select_lab_hosts([mk("mdc1-x","joby"), mk("simpc-x","joby")])
        self.assertEqual(fb["x"]["sim"]["label"], "simpc-x")
        self.assertIsNone(alf._select_lab_hosts([mk("mdc1-x","joby")])["x"]["sim"])

def S(tag, usid, ok=True, maint=True):
    return {"build_tag": tag, "usid": usid, "sim_ok": ok, "maint_ok": maint}

class Resolve(unittest.TestCase):
    def setUp(self):
        Path(os.environ["USID_TAG_CACHE"]).unlink(missing_ok=True)
        self.no_net = mock.patch.object(alf, "_usids_on_release_page", return_value=set())
        self.no_net.start(); self.addCleanup(self.no_net.stop)

    def test_crossfill_ticket_scenario(self):
        U3, U4 = "9bfcc81bed027628", "b3f4db06baeae748"
        ls = {"scitl1": S("s4tc-v4-b177", U4), "itl1": S("s4tc-v3-b284", U3),
              "scitl2": S("~/venvs/itl_venv/bin/python3: No such file", U3, ok=False),
              "critl":  S("~/venvs/itl_venv/bin/python3: No such file", U3, ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertEqual(ls["scitl1"]["build_tag"], "s4tc-v4-b177")
        self.assertEqual(ls["scitl1"]["tag_source"], "sim")
        for lab in ("scitl2", "critl"):
            self.assertEqual(ls[lab]["build_tag"], "s4tc-v3-b284")
            self.assertEqual(ls[lab]["tag_source"], "usid:itl1")
            self.assertTrue(ls[lab]["tag_inferred"])
            self.assertIn("No such file", ls[lab]["sim_error"])
        self.assertFalse(ls["itl1"]["tag_inferred"])

    def test_no_crossfill_across_different_usid_or_bad_usid(self):
        ls = {"a": S("s4tc-v3-b284", "1111111111111111"),
              "b": S("err", "2222222222222222", ok=False),
              "c": S("err", "unknown", ok=False),
              "d": S("err", "1111111111111111", ok=False, maint=False)}
        alf.resolve_missing_build_tags(ls)
        for lab in "bcd":
            self.assertFalse(ls[lab].get("tag_inferred"), lab)
            self.assertEqual(ls[lab]["build_tag"], "err")

    def test_unknown_sim_tag_is_not_trusted(self):
        ls = {"a": S("unknown", "1111111111111111"), "b": S("s4tc-v3-b284", "1111111111111111")}
        alf.resolve_missing_build_tags(ls)
        self.assertEqual(ls["a"]["build_tag"], "s4tc-v3-b284"); self.assertTrue(ls["a"]["tag_inferred"])

    def test_cache_persists_and_sim_wins(self):
        alf.resolve_missing_build_tags({"a": S("s4tc-v3-b284", "1111111111111111")})
        ls = {"z": S("err", "1111111111111111", ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertEqual((ls["z"]["build_tag"], ls["z"]["tag_source"]), ("s4tc-v3-b284", "cache"))
        # fresh sim reading overrides a stale cached mapping
        alf.resolve_missing_build_tags({"a": S("s4tc-v3-b300", "1111111111111111")})
        self.assertEqual(alf._load_usid_tag_cache()["usids"]["1111111111111111"], ["s4tc-v3-b284", "s4tc-v3-b300"])

    def test_docs_fallback_uses_candidates_and_caches(self):
        pages = {"s4tc-v3-b283": {"aaaaaaaaaaaaaaaa"}, "s4tc-v3-b284": {"9bfcc81bed027628"}}
        def fake(tag, timeout=10.0): return pages.get(tag, set())
        with mock.patch.object(alf, "_usids_on_release_page", side_effect=fake) as m:
            ls = {"ok": S("s4tc-v3-b284", "9bfcc81bed027628"),
                  "x":  S("err", "aaaaaaaaaaaaaaaa", ok=False)}
            alf.resolve_missing_build_tags(ls, docs_window=2)
            self.assertEqual((ls["x"]["build_tag"], ls["x"]["tag_source"]), ("s4tc-v3-b283", "docs"))
            m.reset_mock()
            ls2 = {"x": S("err", "aaaaaaaaaaaaaaaa", ok=False)}
            alf.resolve_missing_build_tags(ls2)
            self.assertEqual(ls2["x"]["tag_source"], "cache"); m.assert_not_called()

    def test_docs_nothing_found_stays_failed(self):
        ls = {"x": S("boom", "aaaaaaaaaaaaaaaa", ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertFalse(ls["x"].get("tag_inferred")); self.assertEqual(ls["x"]["build_tag"], "boom")

    def test_candidate_tags(self):
        c = alf._candidate_tags(["s4tc-v3-b284"], 2)
        self.assertEqual(c[0], "s4tc-v3-b284")
        self.assertEqual(set(c), {f"s4tc-v3-b{n}" for n in range(282, 287)})
        self.assertEqual(alf._candidate_tags(["weird"], 5), ["weird"])

    def test_labs_disagree_on_tag_for_same_usid_is_ambiguous(self):
        U = "9bfcc81bed027628"
        ls = {"a": S("s4tc-v3-b284", U), "b": S("s4tc-v3-b286", U),
              "c": S("err", U, ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertFalse(ls["c"].get("tag_inferred"))
        self.assertEqual(ls["c"]["build_tag"], "err")
        self.assertEqual(sorted(ls["c"]["tag_candidates"]), ["s4tc-v3-b284", "s4tc-v3-b286"])
        self.assertEqual(ls["a"]["build_tag"], "s4tc-v3-b284")  # untouched

    def test_cache_with_two_historic_tags_is_ambiguous(self):
        U = "9bfcc81bed027628"
        alf.resolve_missing_build_tags({"a": S("s4tc-v3-b284", U)})
        alf.resolve_missing_build_tags({"a": S("s4tc-v3-b286", U)})
        ls = {"z": S("err", U, ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertFalse(ls["z"].get("tag_inferred"))
        self.assertEqual(ls["z"]["tag_candidates"], ["s4tc-v3-b284", "s4tc-v3-b286"])

    def test_docs_multiple_pages_match_is_ambiguous_not_guessed(self):
        U = "9bfcc81bed027628"   # mirrors reality: b284/b285/b286 share one USID
        pages = {t: {U} for t in ("s4tc-v3-b284", "s4tc-v3-b285", "s4tc-v3-b286")}
        with mock.patch.object(alf, "_usids_on_release_page",
                               side_effect=lambda t, timeout=10.0: pages.get(t, set())):
            ls = {"seed": S("s4tc-v4-b177", "b3f4db06baeae748"), "x": S("err", U, ok=False)}
            # seed a nearby known tag via env so docs path has candidates
            with mock.patch.dict(os.environ, {"DOCS_CANDIDATE_TAGS": "s4tc-v3-b284,s4tc-v3-b285,s4tc-v3-b286"}):
                alf.resolve_missing_build_tags(ls, docs_window=0)
        self.assertFalse(ls["x"].get("tag_inferred"))
        self.assertEqual(ls["x"]["tag_candidates"], ["s4tc-v3-b284", "s4tc-v3-b285", "s4tc-v3-b286"])

    def test_print_shows_ambiguity(self):
        import io, contextlib
        ls = {"x": {"build_tag": "python3: not found", "usid": "9bfcc81bed027628", "sim_ok": False,
                    "maint_ok": True, "ip": "1.1.1.1", "tag_candidates": ["t1", "t2"]}}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): alf.print_lab_status(ls)
        self.assertIn("can't pick one: t1, t2", buf.getvalue())

    def test_two_failed_labs_one_healthy_sibling_uses_cache_history(self):
        # Buffon's repro: real values. USID 9bfcc... has been read as b284,
        # b285 AND v3.12 on earlier runs; now scitl2+critl fail and only
        # itl1 (b284) is healthy. The lone sibling must NOT win.
        U = "9bfcc81bed027628"
        for tag in ("s4tc-v3-b284", "s4tc-v3-b285", "s4tc-v3.12"):
            alf.resolve_missing_build_tags({"x": S(tag, U)})
        ls = {"itl1": S("s4tc-v3-b284", U),
              "scitl2": S("python3: No such file", U, ok=False),
              "critl": S("python3: No such file", U, ok=False)}
        alf.resolve_missing_build_tags(ls)
        for lab in ("scitl2", "critl"):
            self.assertFalse(ls[lab].get("tag_inferred"), lab)
            self.assertEqual(ls[lab]["build_tag"], "python3: No such file")
            self.assertEqual(sorted(ls[lab]["tag_candidates"]),
                             ["s4tc-v3-b284", "s4tc-v3-b285", "s4tc-v3.12"])
        self.assertEqual(ls["itl1"]["build_tag"], "s4tc-v3-b284")

    def test_sibling_and_cache_agree_still_infers(self):
        U = "9bfcc81bed027628"
        alf.resolve_missing_build_tags({"x": S("s4tc-v3-b284", U)})
        ls = {"itl1": S("s4tc-v3-b284", U), "critl": S("err", U, ok=False)}
        alf.resolve_missing_build_tags(ls)
        self.assertEqual((ls["critl"]["build_tag"], ls["critl"]["tag_source"]),
                         ("s4tc-v3-b284", "usid:itl1"))

    def test_two_failed_labs_ambiguous_print_lists_cached_tags(self):
        import io, contextlib
        U = "9bfcc81bed027628"
        for tag in ("s4tc-v3-b284", "s4tc-v3-b285"):
            alf.resolve_missing_build_tags({"x": S(tag, U)})
        ls = {"itl1": S("s4tc-v3-b284", U), "critl": S("err", U, ok=False)}
        for v in ls.values(): v["ip"] = "1.1.1.1"
        alf.resolve_missing_build_tags(ls)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): alf.print_lab_status(ls)
        crit = buf.getvalue().split("Lab: critl")[1]
        self.assertIn("[FAIL]", crit)
        self.assertIn("s4tc-v3-b284, s4tc-v3-b285", crit)

    def test_print_shows_provenance(self):
        import io, contextlib
        ls = {"itl1": S("s4tc-v3-b284", "9bfcc81bed027628"),
              "critl": S("python3: not found", "9bfcc81bed027628", ok=False)}
        for v in ls.values(): v["ip"] = "1.1.1.1"
        alf.resolve_missing_build_tags(ls)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): alf.print_lab_status(ls)
        out = buf.getvalue()
        self.assertIn("[OK]   s4tc-v3-b284  (inferred from USID: same USID as itl1)", out)
        self.assertNotIn("[FAIL]", out.split("Lab: critl")[1].split("USID")[0])

if __name__ == "__main__":
    unittest.main(verbosity=2)
