#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy SME dispatch — relay packet, agent-deck send/collect, tasks DAG.

A case carries a `tasks[]` dependency DAG. A task is dispatchable once every
finding in its `depends_on` exists AND is CONFIRMED (the build-on-confirmed-only
decision). Dispatch composes a RELAY PACKET from the case (the ask, the shared
data windows with their clock, the upstream confirmed findings to build on, and
the standing rules), sends it to the SME via agent-deck, and records the reply as
a finding with `builds_on` provenance.

SMEs are asked to end their reply with a fenced ```json finding block so the
reply parses deterministically; if it's missing, the raw reply is kept on the
task for Quincy to structure.

Default is DRY-RUN: compose the packet + show the exact agent-deck command, send
nothing. Live send is gated behind dry_run=False.

Stdlib only.
"""
import re, subprocess

import config as C
import casestore as cs

STANDING_RULES = (
    "Standing rules (apply before concluding):\n"
    "  1. Re-validate channel/field identity AND units before you conclude "
    "(the QI-vs-VP, Iq-vs-peak-phase lesson). Say exactly which channel/field you used.\n"
    "  2. State the data window and the source you used.\n"
    "  3. Keep one clock/time-base; use the offset given in the data window.\n"
    "  4. Do not force a conclusion the data cannot support; mark uncertainty."
)

OUTPUT_CONTRACT = (
    "End your reply with a fenced json block, exactly:\n"
    "```json\n"
    "{\"summary\": \"<one-line finding>\", \"evidence_refs\": [\"<table/channel/query>\"], "
    "\"validated\": {\"ok\": true, \"how\": \"<the identity/units/sanity checks you ran>\"}, "
    "\"status\": \"draft\"}\n"
    "```\n"
    "Use \"status\":\"confirmed\" only if validated.ok is true and you are sure; otherwise \"draft\"."
)


# ---------- id helpers ----------

def _next_id(items, prefix):
    n = 0
    for it in items:
        m = re.match(r"^%s(\d+)$" % prefix, it.get("id", ""))
        if m:
            n = max(n, int(m.group(1)))
    return "%s%d" % (prefix, n + 1)


def next_task_id(case):
    return _next_id(case.get("tasks", []), "T")


def next_finding_id(case):
    return _next_id(case.get("findings", []), "F")


def finding_by_id(case, fid):
    for f in case.get("findings", []):
        if f.get("id") == fid:
            return f
    return None


def task_by_id(case, tid):
    for t in case.get("tasks", []):
        if t.get("id") == tid:
            return t
    return None


# ---------- building the DAG ----------

def add_task(case, sme, ask, depends_on=None):
    tid = next_task_id(case)
    task = {
        "id": tid, "sme": sme, "ask": ask,
        "depends_on": depends_on or [],
        "status": "queued",
        "relay_packet_ref": None,
        "result_finding": None,
    }
    case.setdefault("tasks", []).append(task)
    cs.add_history(case, "Quincy", "queued %s -> %s" % (tid, sme))
    return task


def deps_satisfied(case, task):
    """True iff every depends_on finding exists and is confirmed."""
    for fid in task.get("depends_on", []):
        f = finding_by_id(case, fid)
        if not f or f.get("status") != "confirmed":
            return False
    return True


def blocked_reason(case, task):
    missing = []
    for fid in task.get("depends_on", []):
        f = finding_by_id(case, fid)
        if not f:
            missing.append("%s (absent)" % fid)
        elif f.get("status") != "confirmed":
            missing.append("%s (%s)" % (fid, f.get("status")))
    return ", ".join(missing)


# ---------- the relay packet ----------

def _clock_from_iso(ts):
    """Pull the UTC offset (e.g. -08:00) from an ISO timestamp; fall back to config TZ."""
    m = re.search(r"([+-]\\d{2}:\\d{2})$", ts or "")
    if m:
        return m.group(1)
    if (ts or "").endswith("Z"):
        return "+00:00"
    return C.TZ


def build_packet(case, task):
    L = []
    L.append("Case %s — %s" % (case["id"], case.get("title", "")))
    L.append("")
    L.append("Your task (%s): %s" % (task["id"], task["ask"]))
    if case.get("question"):
        L.append("")
        L.append("Investigation question: %s" % case["question"])

    dws = case.get("data_windows", []) or []
    if not dws:
        occ = case.get("occurred") or {}
        if occ.get("start"):
            dws = [{
                "label": "case occurred window (fallback - no explicit data_window set)",
                "start": occ.get("start", ""),
                "end": occ.get("end", ""),
                "sources": [],
                "dataset_ids": [],
                "clock": _clock_from_iso(occ.get("start", "")),
            }]
    if dws:
        L.append("")
        L.append("Shared data window(s) — use these exactly:")
        for w in dws:
            L.append("  - %s: %s → %s | sources: %s | dataset_ids: %s | clock: %s" % (
                w.get("label", ""), w.get("start", ""), w.get("end", ""),
                ", ".join(w.get("sources", []) or []),
                ", ".join(w.get("dataset_ids", []) or []),
                w.get("clock", "")))

    ups = [finding_by_id(case, fid) for fid in task.get("depends_on", [])]
    ups = [f for f in ups if f]
    if ups:
        L.append("")
        L.append("Build on these CONFIRMED upstream findings (treat as validated input):")
        for f in ups:
            v = f.get("validated", {}) or {}
            L.append("  - [%s by %s] %s" % (f.get("id"), f.get("sme"), f.get("summary", "")))
            if f.get("evidence_refs"):
                L.append("      evidence: %s" % ", ".join(f["evidence_refs"]))
            if v.get("how"):
                L.append("      validated: %s" % v["how"])

    L.append("")
    L.append(STANDING_RULES)
    L.append("")
    L.append(OUTPUT_CONTRACT)
    return "\n".join(L)


# ---------- sending ----------

def _deck_argv(deck_id, text, timeout):
    return ["agent-deck", "session", "send", deck_id, text, "--wait", "--timeout", "%ds" % timeout]


def send_task(case, task, dry_run=True, timeout=300):
    """Compose + (unless dry_run) send. Returns a dict describing what happened."""
    deck_id = C.ROLE_TO_DECK.get(task["sme"])
    packet = build_packet(case, task)
    argv = _deck_argv(deck_id or "<NO-DECK-ID:%s>" % task["sme"], packet, timeout)
    info = {"task": task["id"], "sme": task["sme"], "deck_id": deck_id,
            "argv": argv, "packet": packet, "dry_run": dry_run}

    if dry_run:
        task["relay_packet_ref"] = "dry-run"
        info["sent"] = False
        return info
    if not deck_id:
        raise RuntimeError("no agent-deck id mapped for role %s" % task["sme"])

    # live: ensure the session is up, then send and capture the reply
    subprocess.run(["agent-deck", "session", "start", deck_id],
                   capture_output=True, text=True)
    proc = subprocess.run(argv, capture_output=True, text=True)
    task["status"] = "dispatched"
    task["relay_packet_ref"] = "sent"
    info["sent"] = True
    info["returncode"] = proc.returncode
    info["reply"] = proc.stdout
    info["stderr"] = proc.stderr
    return info


# ---------- collecting the reply ----------

_JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL)


def parse_finding(reply_text):
    """Extract the LAST fenced ```json finding block; None if absent/unparseable."""
    import json
    blocks = _JSON_BLOCK.findall(reply_text or "")
    if not blocks:
        return None
    try:
        return json.loads(blocks[-1])
    except (ValueError, TypeError):
        return None


def record_return(case, task, reply_text):
    """Turn an SME reply into a finding with builds_on provenance.

    Returns (finding_id|None, structured: bool). If no json block parses, the raw
    reply is stashed on the task and no finding is created (Quincy structures it).
    """
    parsed = parse_finding(reply_text)
    if parsed is None:
        task["status"] = "returned"
        task["raw_reply"] = reply_text
        cs.add_history(case, "Quincy", "%s returned unstructured reply (needs structuring)" % task["id"])
        return None, False

    fid = next_finding_id(case)
    finding = {
        "id": fid,
        "sme": task["sme"],
        "ts": cs.now_iso(),
        "summary": parsed.get("summary", ""),
        "evidence_refs": parsed.get("evidence_refs", []) or [],
        "validated": parsed.get("validated", {"ok": False, "how": ""}),
        "status": parsed.get("status", "draft"),
        "builds_on": list(task.get("depends_on", [])),
    }
    case.setdefault("findings", []).append(finding)
    task["status"] = "returned"
    task["result_finding"] = fid
    cs.add_history(case, "Quincy", "%s returned %s (%s)" % (task["id"], fid, finding["status"]))
    return fid, True


# ---------- the dispatch pass ----------

def dispatch_ready(case, dry_run=True, timeout=300):
    """Dispatch every queued task whose deps are satisfied. Independent tasks all
    go; dependent tasks wait. Returns a list of per-task result dicts."""
    out = []
    any_sent = False
    for task in case.get("tasks", []):
        if task.get("status") != "queued":
            continue
        if not deps_satisfied(case, task):
            out.append({"task": task["id"], "skipped": "blocked on %s" % blocked_reason(case, task)})
            continue
        info = send_task(case, task, dry_run=dry_run, timeout=timeout)
        # on a live send that returned a reply, record the finding immediately
        if not dry_run and info.get("sent") and info.get("reply"):
            fid, structured = record_return(case, task, info["reply"])
            info["recorded_finding"] = fid
            info["structured"] = structured
        out.append(info)
        any_sent = True
    if any_sent and not dry_run and case.get("status") in ("open", "reopened"):
        case["status"] = "investigating"
        cs.add_history(case, "Quincy", "-> investigating (tasks dispatched)")
    return out
