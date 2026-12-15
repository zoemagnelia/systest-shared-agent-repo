"""S4SYSV terminology (lab-team#3cvw): the scenario <-> test SWAP, applied where JSON is WRITTEN.

Domain truth: a .feature file (s4sysv_6451_...) is a TEST (big unit); its Gherkin Scenario: blocks are SCENARIOS
(small unit). TeamCity/pytest-bdd call the scenarios "tests", so the pipeline's INTERNAL code and the SQLite store
still use that pytest vocabulary (`scenarios` = feature files, `tests`/`test_name` = Gherkin scenarios). The published
JSON uses the org's vocabulary: `flip()` renames the keys through one explicit map at write time, so there is exactly
one place that knows both vocabularies. Internal/store rename is a separate, later step (store migration).

KEY_MAP is deliberately explicit (no token regex): some dicts are keyed by DATA (subsystem/facet names, pytest names)
and a generic `test`/`scenario` substitution would corrupt them. s4sysv_store_tests.py audits fresh output so a new
scenario/test-named key cannot slip through unmapped.
"""
import os

HOME = os.path.expanduser("~")
# All published s4sysv/failure-mode JSON goes under here. Override (S4SYSV_OUT_DIR) to stage new-key output without
# touching the live dashboard files.
OUT_DIR = os.environ.get("S4SYSV_OUT_DIR") or os.path.join(HOME, "lab-team", "webroot")


def out_path(name):
    return os.path.join(OUT_DIR, name)


_UNIT = (  # (feature-file level key, new name) pairs where the old key is the big unit; the new key is the small one
    "run_scenarios", "run_scenarios_all", "authored_scenarios", "clean_scenarios", "failed_scenarios",
    "ever_passed_scenarios", "never_passed_scenarios", "flaky_scenarios", "inconclusive_scenarios",
    "flipped_scenarios", "feature_scenarios", "ever_passed_scenarios_pct", "never_passed_scenarios_pct",
    "flaky_scenarios_pct", "scenarios_by_facet", "scenarios_by_subsystem", "scenarios_with_speed")

KEY_MAP = {
    # the swap proper
    "scenarios": "tests", "tests": "scenarios",
    "scenario_id": "test_id", "test_id": "scenario_id",
    # big unit: scenario -> test
    "scenario": "test", "scenario_health": "test_health", "scenario_level": "test_level",
    "scenario_clean": "test_clean",
    **{k: k.replace("scenarios", "tests") for k in _UNIT},
    # small unit: test -> scenario
    "builds_without_s4sysv_tests": "builds_without_s4sysv_scenarios",
}


def flip(doc, key_map=None):
    """Return a copy of `doc` with every dict KEY renamed through KEY_MAP (values/strings untouched)."""
    km = KEY_MAP if key_map is None else key_map
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            nk = km.get(k, k) if isinstance(k, str) else k
            if nk in out:
                raise ValueError("terminology flip collision on key %r" % nk)
            out[nk] = flip(v, km)
        return out
    if isinstance(doc, list):
        return [flip(v, km) for v in doc]
    return doc
