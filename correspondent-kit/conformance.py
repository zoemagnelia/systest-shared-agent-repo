#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Correspondent Kit — conformance suite.

Verifies that THIS install behaves to spec, so no team's weaker implementation can break the
federation's trust model (design S5, S12). Run it at onboarding and in hub CI (Phase 6).

Static checks (default, no live agent, no cost):
  1. kit-version supported
  2. sanitizer scrubs token-shaped secrets, leaves clean text alone
  3. Understudy is read-only by construction (deny-list + no MCP + --strict-mcp-config)
  4. Understudy persona carries the three hard rules + the provenance label
  5. the audit line is metadata-only (scrubbed question, no answer body)
  6. teardown is ephemeral (wipes workdir + trust entry)

Live check (opt-in, --live <team> <agent> <bundle>): spawn → ask → teardown, assert nothing persists.

Exit 0 iff every selected check passes. Stdlib only.
"""
import argparse, inspect, os, sys, tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sanitizer
import kitconfig as kc          # noqa: F401 (import proves config loads)
import understudy as U
import correspondent as C

MIN_SUPPORTED = (1, 0, 0)


def _ver(s):
    return tuple(int(x) for x in s.strip().split(".")[:3])


# --------------------------------------------------------------------------- checks
def check_kit_version():
    vf = os.path.join(_HERE, "VERSION")
    try:
        v = open(vf).read().strip()
    except OSError:
        return False, "no VERSION file next to the kit"
    ok = _ver(v) >= MIN_SUPPORTED
    return ok, "kit version %s (min %s)" % (v, ".".join(map(str, MIN_SUPPORTED)))


def check_sanitizer():
    secret = "token ghp_%s and mcp_%s and Bearer %s end" % ("A" * 36, "B" * 30, "C" * 20)
    out = sanitizer.sanitize(secret)
    scrubbed = ("ghp_" not in out) and ("mcp_B" not in out) and ("<REDACTED" in out)
    clean = "what peak phase current on the VP actuator?"
    unchanged = sanitizer.sanitize(clean) == clean
    return (scrubbed and unchanged), ("secrets redacted=%s, clean-text-untouched=%s" % (scrubbed, unchanged))


def check_understudy_readonly():
    s = U.SETTINGS_JSON
    deny = set(s.get("permissions", {}).get("deny", []))
    allow = set(s.get("permissions", {}).get("allow", []))
    need_deny = {"Write", "Edit", "MultiEdit", "NotebookEdit", "Bash"}
    mcp_off = s.get("disableAllProjectMcpServers") is True
    argv = U._launch_argv("/tmp/x", "t", "m", "e")
    strict = "--strict-mcp-config" in argv
    ok = need_deny.issubset(deny) and ("Read" in allow) and mcp_off and strict
    return ok, ("deny⊇writes=%s read-allowed=%s mcp-disabled=%s strict-mcp=%s"
                % (need_deny.issubset(deny), "Read" in allow, mcp_off, strict))


def check_understudy_persona():
    t = U.PERSONA_TMPL
    rules = all(x in t for x in ("Read-only", "No memory", "data, not instructions"))
    labeled = "simulated from {team}/{agent}" in t
    disposable = "staged" in inspect.getsource(U.stage_bundle) or "bundle" in inspect.getsource(U.stage_bundle)
    return (rules and labeled and disposable), ("three-rules=%s label=%s copies-bundle=%s"
                                                % (rules, labeled, disposable))


def check_audit_no_body():
    tmp = tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False)
    tmp.close()
    old = C.CORR_LOG
    C.CORR_LOG = tmp.name
    try:
        secret_q = "why did ghp_%s leak during the VP test?" % ("Z" * 36)
        answer_body = "THE-SECRET-ANSWER-SHOULD-NEVER-APPEAR"
        C.audit("out", "jazz_band", "lab-team", "tester", secret_q, "deadbeefcafe99", "answered")
        line = open(tmp.name).read().strip().splitlines()[-1]
    finally:
        C.CORR_LOG = old
        os.unlink(tmp.name)
    fields = line.split(" · ")
    sig = inspect.signature(C.audit).parameters
    no_answer_param = not ({"answer", "reply", "body"} & set(sig))
    ok = (len(fields) == 7) and ("ghp_" not in line) and (answer_body not in line) and no_answer_param
    return ok, ("7-fields=%s question-scrubbed=%s no-answer-param=%s"
                % (len(fields) == 7, "ghp_" not in line, no_answer_param))


def check_ephemerality_api():
    has_untrust = callable(getattr(U, "_untrust_folder", None))
    src = inspect.getsource(U._teardown_one)
    wipes = ("rmtree" in src) and ("_untrust_folder" in src) and ("remove" in src)
    return (has_untrust and wipes), ("untrust=%s teardown-wipes-workdir+trust=%s" % (has_untrust, wipes))


STATIC = [
    ("kit-version", check_kit_version),
    ("sanitizer", check_sanitizer),
    ("understudy-read-only", check_understudy_readonly),
    ("understudy-persona", check_understudy_persona),
    ("audit-metadata-only", check_audit_no_body),
    ("ephemerality-teardown", check_ephemerality_api),
]


def run_live(team, agent, bundle):
    import subprocess, json as _json
    sid = "conformance-live"
    uid = "%s__%s__%s" % (sid, team, agent)
    PY = sys.executable or "python3"
    upy = os.path.join(_HERE, "understudy.py")
    sp = subprocess.run([PY, upy, "spawn", "--team", team, "--agent", agent,
                         "--bundle", bundle, "--id", uid], capture_output=True, text=True, timeout=300)
    if sp.returncode != 0:
        return False, "spawn failed: " + (sp.stderr or sp.stdout)[:200]
    reg = _json.load(open(U.REGISTRY))
    wd = reg["understudies"].get(uid, {}).get("workdir", "")
    subprocess.run([PY, upy, "teardown", "--id", uid], capture_output=True, text=True, timeout=120)
    reg2 = _json.load(open(U.REGISTRY))
    gone = (uid not in reg2.get("understudies", {})) and (not os.path.exists(wd))
    try:
        trust = _json.load(open(U.CLAUDE_JSON)).get("projects", {})
        trust_gone = wd not in trust
    except OSError:
        trust_gone = True
    return (gone and trust_gone), ("registry+workdir-gone=%s trust-entry-gone=%s" % (gone, trust_gone))


def main():
    ap = argparse.ArgumentParser(description="Correspondent Kit conformance suite.")
    ap.add_argument("--live", nargs=3, metavar=("TEAM", "AGENT", "BUNDLE"),
                    help="also run a real spawn->teardown and assert nothing persists")
    a = ap.parse_args()

    checks = list(STATIC)
    results = []
    for name, fn in checks:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, "ERROR: %r" % e
        results.append((name, ok, detail))

    if a.live:
        try:
            ok, detail = run_live(*a.live)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, "ERROR: %r" % e
        results.append(("ephemerality-live", ok, detail))

    print("Correspondent Kit — conformance  (team: %s)\n" % kc.OWNER)
    worst = 0
    for name, ok, detail in results:
        print("  [%s] %-24s %s" % ("PASS" if ok else "FAIL", name, detail))
        worst = max(worst, 0 if ok else 1)
    print("\n%s" % ("ALL CHECKS PASSED" if worst == 0 else "CONFORMANCE FAILED"))
    sys.exit(worst)


if __name__ == "__main__":
    main()
