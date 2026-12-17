#!/usr/bin/env python3
"""
Hub validation — the structural half of the federation join gate.

conformance.py proves the KIT CODE is safe (read-only, ephemeral, scrubbed,
supported version). hub_validate.py proves the HUB STATE is consistent:
registry.json and routing-map.json parse, agree with each other, declare only
supported kit versions, and point at bundles that actually exist.

Run from the hub repo root:  python correspondent-kit/hub_validate.py
Exits non-zero on any problem, so CI can gate a join PR on it.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.dirname(HERE)  # repo root (correspondent-kit/ lives at the root)

PROBLEMS = []
OKS = []


def fail(msg):
    PROBLEMS.append(msg)


def ok(msg):
    OKS.append(msg)


def _ver(s):
    try:
        return tuple(int(p) for p in str(s).split("."))
    except Exception:
        return None


def _load(name):
    path = os.path.join(HUB, name)
    if not os.path.exists(path):
        fail(f"{name}: missing at hub root")
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        fail(f"{name}: not valid JSON ({e})")
        return None


def main():
    reg = _load("registry.json")
    rmap = _load("routing-map.json")

    # kit VERSION file beside this script is the source of truth
    kit_version = None
    vpath = os.path.join(HERE, "VERSION")
    if os.path.exists(vpath):
        kit_version = open(vpath, encoding="utf-8").read().strip()
        ok(f"kit VERSION = {kit_version}")
    else:
        fail("correspondent-kit/VERSION: missing")

    # ---- registry.json ----
    min_supported = None
    reg_teams = {}
    if reg is not None:
        if reg.get("schema") != "correspondent-registry/v1":
            fail("registry.json: unexpected schema (want correspondent-registry/v1)")
        kit = reg.get("kit") or {}
        min_supported = _ver(kit.get("min_supported"))
        cur = kit.get("current_version")
        if min_supported is None:
            fail("registry.json: kit.min_supported missing or unparseable")
        if kit_version and cur != kit_version:
            fail(f"registry.json: kit.current_version ({cur}) != correspondent-kit/VERSION ({kit_version})")
        else:
            ok(f"registry kit.current_version matches VERSION ({cur})")

        reg_teams = reg.get("teams") or {}
        if not reg_teams:
            fail("registry.json: no teams listed")
        required = ("owner", "kit_version", "status", "bundle_root")
        for team, ent in reg_teams.items():
            for field in required:
                if field not in ent:
                    fail(f"registry team '{team}': missing field '{field}'")
            tv = _ver(ent.get("kit_version"))
            if tv is None:
                fail(f"registry team '{team}': kit_version unparseable")
            elif min_supported and tv < min_supported:
                fail(f"registry team '{team}': kit_version {ent.get('kit_version')} "
                     f"< min_supported {kit.get('min_supported')} (unsupported)")
            else:
                ok(f"registry team '{team}': kit_version {ent.get('kit_version')} supported")
            br = ent.get("bundle_root")
            if br and not os.path.isdir(os.path.join(HUB, br)):
                fail(f"registry team '{team}': bundle_root '{br}' does not exist")

    # ---- routing-map.json ----
    if rmap is not None:
        if rmap.get("schema") != "correspondent-routing-map/v1":
            fail("routing-map.json: unexpected schema (want correspondent-routing-map/v1)")
        rteams = rmap.get("teams") or {}
        if not rteams:
            fail("routing-map.json: no teams")
        for team, sec in rteams.items():
            agents = sec.get("agents") or {}
            if not agents:
                fail(f"routing-map team '{team}': no agents")
            for aname, a in agents.items():
                bundle = a.get("bundle")
                if not bundle:
                    fail(f"routing-map {team}/{aname}: no bundle path")
                elif not os.path.isdir(os.path.join(HUB, bundle)):
                    fail(f"routing-map {team}/{aname}: bundle '{bundle}' does not exist")
            # a team that is routable must be registered in good standing
            if sec.get("status") == "authoritative" and team not in reg_teams:
                fail(f"routing-map team '{team}' is authoritative but not in registry.json")
            elif team in reg_teams and reg_teams[team].get("status") != "in_good_standing":
                fail(f"team '{team}' is routable but registry status is "
                     f"'{reg_teams[team].get('status')}' (not in_good_standing)")

    # ---- report ----
    print("Hub validation — registry.json + routing-map.json\n")
    for m in OKS:
        print(f"  [ok]   {m}")
    for m in PROBLEMS:
        print(f"  [FAIL] {m}")
    print()
    if PROBLEMS:
        print(f"HUB VALIDATION FAILED ({len(PROBLEMS)} problem(s))")
        return 1
    print("HUB VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
