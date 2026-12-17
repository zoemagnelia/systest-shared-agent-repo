#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Correspondent (alias "Dave Brubeck") -- the local role that lets THIS team
consult another team's agents through the shared hub snapshot, read-only.

Design: correspondent-agent-design-sketch.md
  * S4a  produce an answer with no transport: pull the mirror, spawn an Understudy
  * S5   the three hard rules hold structurally (read-only, no memory, data-not-instructions)
  * S7   one THIN audit line per exchange (metadata only -- never the answer body)
  * S8   components: routing map + Understudy spawn + outbound sanitizer + correspondence log

The Correspondent is deterministic plumbing (like Quincy's dispatch.py): it ROUTES,
PULLS, SPAWNS/REUSES an Understudy, RETURNS the labeled answer, and LOGS the exchange.
It never runs a foreign agent and never writes to any agent's memory. Routing uses
the hub's routing-map.json; a team that has not yet published its section (pending
onboarding) can still be reached with an explicit --to-team/--agent target, whose
bundle is discovered directly in the mirror.

Runs on jazz_band's host; drives understudy.py (same directory). Stdlib only.

Commands:
  correspondent.py route "<question>" [--to-team T]                 # dry-run: show routing only
  correspondent.py ask   "<question>" [--to-team T] [--agent A]
                         [--session S] [--direction out|in] [--commit SHA] [--timeout N]
  correspondent.py end-session --session S                          # tear down the consult's understudies
  correspondent.py log [-n N]                                       # tail the correspondence log
"""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
UPY  = os.path.join(HERE, "understudy.py")
sys.path.insert(0, HERE)
import understudy as U   # reuse hub/commit/registry helpers so both tools agree on state
import sanitizer         # shared kit scrubber (one scrubber for the whole kit)
import kitconfig as kc   # per-team config

OWNER    = kc.OWNER                                      # the team running this Correspondent (team config)
CORR_LOG = os.path.join(U.CACHE, "correspondence.log")   # the thin audit trail (NOT agent memory)
PY       = sys.executable or "python3"

# Outbound sanitizer lives in the shared kit module (one scrubber for the whole kit); extra
# per-team literal patterns come from an out-of-repo file named in the team config.
def sanitize(s):
    return sanitizer.sanitize(s, kc.EXTRA_SCRUB)


# --------------------------------------------------------------------------- routing
def load_map():
    with open(os.path.join(U.HUB, "routing-map.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def route(question, to_team=None):
    """Match the question's text against each team's agent keywords in the hub map.
    Returns targets (possibly several -> consult all), coverage-gap hints, and whether
    a requested team simply has no published section yet."""
    try:
        m = load_map()
    except (OSError, ValueError) as e:
        return {"targets": [], "gaps": [], "missing_section": False, "error": str(e)}
    q = question.lower()
    teams = m.get("teams", {})
    scope = {to_team: teams[to_team]} if (to_team and to_team in teams) else (
        {} if to_team else teams)
    missing = bool(to_team and to_team not in teams)

    targets, gaps = [], []

    def _add(team, agent, ainfo, why):
        if not any(t["team"] == team and t["agent"] == agent for t in targets):
            targets.append({"team": team, "agent": agent,
                            "bundle": ainfo.get("bundle"), "alias": ainfo.get("alias"),
                            "why": why})

    for tname, tinfo in scope.items():
        agents = tinfo.get("agents", {})
        for aname, ainfo in agents.items():
            hit = [k for k in (ainfo.get("keywords") or []) if k.lower() in q]
            if hit:
                _add(tname, aname, ainfo, "keyword: " + ", ".join(hit))
        for phrase, alist in (tinfo.get("ambiguous") or {}).items():
            variants = [p.strip().lower() for p in phrase.split("|")]
            if any(v in q for v in variants):
                for aname in alist:
                    _add(tname, aname, agents.get(aname, {}), "ambiguous: " + phrase)
        for g in (tinfo.get("coverage_gaps") or []):
            subs = [s.lower() for s in (g.get("subsystem") or [])]
            if any(s in q for s in subs):
                gaps.append({"team": tname, "subsystem": g.get("subsystem"),
                             "suggestedOwner": g.get("suggestedOwner")})
    return {"targets": targets, "gaps": gaps, "missing_section": missing, "error": None}


def discover_bundle(team, agent, commit):
    """Locate a bundle in the mirror for a team that hasn't published a routing section.
    Checks the conventional layouts we know the hub uses."""
    cands = ["%s/roles/%s.md" % (team, agent),
             "%s/memory/%s.md" % (team, agent),
             "%s/roles/%s" % (team, agent),
             "%s/%s" % (team, agent)]
    found = []
    for c in cands:
        if U.sh(["git", "-C", U.HUB, "cat-file", "-e", "%s:%s" % (commit, c)]).returncode == 0:
            found.append(c)
    return found


# --------------------------------------------------------------------------- audit log
def audit(direction, requester, team, agent, question, commit, outcome):
    line = " · ".join([
        time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        direction,
        requester,
        "%s/%s" % (team, agent),
        sanitize(question).replace("\n", " ").strip()[:200],
        "@" + U.short(commit),
        outcome,
    ])
    os.makedirs(os.path.dirname(CORR_LOG), exist_ok=True)
    with open(CORR_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# --------------------------------------------------------------------------- understudy driver
def _u(*args, capture=True, timeout=None):
    return subprocess.run([PY, UPY] + list(args),
                          capture_output=capture, text=True, timeout=timeout)


def spawn_or_reuse(session, team, agent, bundle, commit):
    """Return (uid, pinned_commit, spawned_bool). Reuse keeps the session's original
    pin (S6: bundle pinned @commit for the life of the consult)."""
    uid = "%s__%s__%s" % (session, team, agent)
    reg = U._load_registry()
    if uid in reg.get("understudies", {}):
        return uid, reg["understudies"][uid]["commit"], False
    sp = _u("spawn", "--team", team, "--agent", agent, "--bundle", bundle,
            "--commit", commit, "--owner", OWNER, "--id", uid, timeout=240)
    if sp.returncode != 0:
        sys.stderr.write(sp.stdout + "\n" + sp.stderr + "\n")
        return None, commit, False
    return uid, commit, True


# --------------------------------------------------------------------------- commands
def cmd_route(a):
    U.ensure_hub()
    r = route(a.question, a.to_team)
    if r.get("error"):
        print("[routing map unavailable] %s" % r["error"]); return 2
    if r["missing_section"]:
        print("[routing] '%s' has no published routing section yet (pending onboarding)." % a.to_team)
        print("          Reach it explicitly:  correspondent.py ask \"...\" --to-team %s --agent <agent>" % a.to_team)
        return 0
    if not r["targets"]:
        print("[routing] no agent matched.")
    else:
        print("[routing] would consult:")
        for t in r["targets"]:
            print("  - %s/%s (%s)   [%s]" % (t["team"], t["agent"], t.get("alias") or "?", t["why"]))
    for g in r["gaps"]:
        print("  (coverage gap: %s -> %s)" % ("/".join(g["subsystem"]), g["suggestedOwner"]))
    return 0


def cmd_ask(a):
    U.ensure_hub()
    commit = U.resolve_commit(a.commit)
    session = a.session or ("corr-" + time.strftime("%Y%m%d-%H%M%S"))

    # resolve target(s)
    if a.agent:
        if not a.to_team:
            raise SystemExit("--agent requires --to-team")
        ainfo = {}
        try:
            ainfo = load_map().get("teams", {}).get(a.to_team, {}).get("agents", {}).get(a.agent) or {}
        except (OSError, ValueError):
            pass
        bundle = ainfo.get("bundle")
        if not bundle:
            found = discover_bundle(a.to_team, a.agent, commit)
            if not found:
                raise SystemExit("no bundle for %s/%s in hub@%s" % (a.to_team, a.agent, U.short(commit)))
            bundle = ",".join(found)
        targets = [{"team": a.to_team, "agent": a.agent, "bundle": bundle, "why": "explicit"}]
    else:
        r = route(a.question, a.to_team)
        if r.get("error"):
            raise SystemExit("routing map unavailable: %s" % r["error"])
        if r["missing_section"]:
            print("[routing] '%s' has no published routing section yet (pending onboarding)." % a.to_team)
            print("          Reach it explicitly:  --to-team %s --agent <agent>" % a.to_team)
            return 2
        targets = r["targets"]
        if not targets:
            for g in r["gaps"]:
                print("[no route] coverage gap: %s -> %s" % ("/".join(g["subsystem"]), g["suggestedOwner"]))
            if not r["gaps"]:
                print("[no route] no agent matched this question.")
            audit(a.direction, OWNER, a.to_team or "?", "(unrouted)", a.question, commit, "no-answer(no-route)")
            return 2

    multi = len(targets) > 1
    if multi:
        print("[correspondent] %d agents match; consulting each.\n" % len(targets))
    for t in targets:
        uid, pinned, spawned = spawn_or_reuse(session, t["team"], t["agent"], t["bundle"], commit)
        if not uid:
            audit(a.direction, OWNER, t["team"], t["agent"], a.question, commit, "aborted(spawn-failed)")
            print("[%s/%s] spawn failed; skipped." % (t["team"], t["agent"]))
            continue
        ak = _u("ask", "--id", uid, a.question, "--timeout", str(a.timeout), timeout=a.timeout + 90)
        reply = (ak.stdout or "").strip()
        outcome = "answered" if (ak.returncode == 0 and reply) else "no-answer"
        audit(a.direction, OWNER, t["team"], t["agent"], a.question, pinned, outcome)
        banner = "=== %s/%s  (%s%s) ===" % (
            t["team"], t["agent"], "reused" if not spawned else "fresh",
            " @%s" % U.short(pinned))
        print(banner)
        print(reply if reply else "[no answer returned]")
        print("")
    print("[consult session: %s]  follow up with --session %s ; close with: correspondent.py end-session --session %s"
          % (session, session, session))
    return 0


def cmd_end(a):
    reg = U._load_registry()
    prefix = a.session + "__"
    ids = [uid for uid in reg.get("understudies", {}) if uid.startswith(prefix)]
    for uid in ids:
        _u("teardown", "--id", uid)
    print("ended session '%s': tore down %d understudy(ies), nothing persisted." % (a.session, len(ids)))
    return 0


def cmd_log(a):
    try:
        with open(CORR_LOG, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        print("(no correspondence log yet)"); return 0
    for ln in lines[-a.n:]:
        sys.stdout.write(ln)
    return 0


def main():
    ap = argparse.ArgumentParser(description="Correspondent -- consult another team's agents via the hub, read-only.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("route"); r.set_defaults(func=cmd_route)
    r.add_argument("question"); r.add_argument("--to-team", default=None)

    k = sub.add_parser("ask"); k.set_defaults(func=cmd_ask)
    k.add_argument("question")
    k.add_argument("--to-team", default=None)
    k.add_argument("--agent", default=None, help="explicit target agent (bypasses routing)")
    k.add_argument("--session", default=None, help="consult session id (reuse understudies across questions)")
    k.add_argument("--direction", default="out", choices=["out", "in"])
    k.add_argument("--commit", default=None)
    k.add_argument("--timeout", type=int, default=U.DEFAULT_TIMEOUT)

    e = sub.add_parser("end-session"); e.set_defaults(func=cmd_end)
    e.add_argument("--session", required=True)

    g = sub.add_parser("log"); g.set_defaults(func=cmd_log)
    g.add_argument("-n", type=int, default=20)

    a = ap.parse_args()
    sys.exit(a.func(a) or 0)


if __name__ == "__main__":
    main()
