#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy approval + memory-promotion gate.

Cron-driven Quincy can't block for Zoe, so her sign-off is a RECORDED SIGNAL:

  governance.pending[]   - what Quincy is waiting on {id, gate, summary, target, requested_ts}
  governance.approvals[] - Zoe's decisions {pending_id, decision, by, by_uid, via, note, ts}
  governance.memory_commits[] - what Quincy actually wrote, after the fact

Two sides, kept strictly apart:
  * record_approval()  - the `quincy approve/reject/revise` CLI only. Stamps the
    real OS user. Quincy's run loop NEVER calls this.
  * apply_approvals()  - the Quincy-side consumer. Only READS approvals; refuses
    any whose by_uid != OWNER; a single `approve` promotes the confirmed root
    cause to SME memory AND closes the case. Idempotent (each approval applied once).

Stdlib only.
"""
import getpass

import config as C
import casestore as cs


# ---------- Quincy side: ask for sign-off ----------

def _next_pending_id(case):
    import re
    n = 0
    for p in case.get("governance", {}).get("pending", []):
        m = re.match(r"^P(\d+)$", p.get("id", ""))
        if m:
            n = max(n, int(m.group(1)))
    return "P%d" % (n + 1)


def request_gate(case, gate, summary, target=None):
    if gate not in C.GATES:
        raise ValueError("unknown gate: %s" % gate)
    gov = case.setdefault("governance", {})
    pid = _next_pending_id(case)
    gov.setdefault("pending", []).append({
        "id": pid, "gate": gate, "summary": summary,
        "target": target or {}, "requested_ts": cs.now_iso(), "resolved": None,
    })
    if gate in ("close", "memory_promotion", "dismiss") and case.get("status") not in ("closed",):
        case["status"] = "awaiting_approval"
    cs.add_history(case, "Quincy", "requested approval [%s] %s: %s" % (pid, gate, summary))
    return pid


def request_close(case):
    """Convenience: the bundled 'approve = promote + close' gate."""
    rc = case.get("root_cause", {}) or {}
    summ = "promote confirmed root cause to SME memory + close: %s" % (rc.get("statement", "")[:160])
    return request_gate(case, "close", summ)


# ---------- Zoe side: record a decision (CLI only) ----------

def record_approval(case, pending_id, decision, note="", via="host-cli", by_uid=None):
    if decision not in C.APPROVAL_DECISIONS:
        raise ValueError("decision must be approve|reject|revise")
    by_uid = by_uid or getpass.getuser()
    gov = case.setdefault("governance", {})
    gov.setdefault("approvals", []).append({
        "pending_id": pending_id, "decision": decision,
        "by": C.OWNER, "by_uid": by_uid, "via": via,
        "note": note, "ts": cs.now_iso(), "applied": False,
    })
    cs.add_history(case, "zoe.magnelia (%s)" % via, "%s %s%s" % (
        decision, pending_id, (" — " + note) if note else ""))
    return by_uid


# ---------- memory promotion ----------

def _confirmed_root_cause_smes(case):
    """SMEs whose CONFIRMED findings back the root cause (fallback: assigned)."""
    smes = []
    for f in case.get("findings", []):
        if f.get("status") == "confirmed" and f.get("sme") and f["sme"] not in smes:
            smes.append(f["sme"])
    if not smes:
        smes = [s["sme"] for s in case.get("assigned_smes", []) if s.get("sme")]
    return smes


def promote(case, memwrite=True):
    """Promote the confirmed root cause into the owning SME(s)' MEMORY.md.
    Returns a list of commit records. Guarded: root_cause must be confirmed."""
    import os
    rc = case.get("root_cause", {}) or {}
    if rc.get("status") != "confirmed":
        raise RuntimeError("refusing to promote: root_cause.status is %r (need 'confirmed')" % rc.get("status"))

    commits = []
    line = "- [case %s] (%s) %s" % (case["id"], cs.now_iso()[:10], rc.get("statement", "").strip())
    header = "## Confirmed root causes (promoted by Quincy)"
    for role in _confirmed_root_cause_smes(case):
        mem_path = os.path.join(C.ROLES, role, "MEMORY.md")
        memory_ref = os.path.relpath(mem_path, C.JAZZ)
        if memwrite:
            existing = ""
            if os.path.exists(mem_path):
                with open(mem_path, "r", encoding="utf-8") as fh:
                    existing = fh.read()
            block = ("" if header in existing else "\n" + header + "\n") + line + "\n"
            with open(mem_path, "a", encoding="utf-8") as fh:
                fh.write(block)
        commits.append({"sme": role, "memory_ref": memory_ref,
                        "approved_by": C.OWNER, "ts": cs.now_iso(),
                        "written": bool(memwrite)})
    case.setdefault("governance", {}).setdefault("memory_commits", []).extend(commits)
    return commits


# ---------- Quincy side: consume decisions ----------

def _pending_by_id(case, pid):
    for p in case.get("governance", {}).get("pending", []):
        if p.get("id") == pid:
            return p
    return None


def apply_approvals(case, memwrite=True):
    """Act on recorded approvals. READ-ONLY on approvals (never writes them).
    Refuses any approval whose by_uid != OWNER. Idempotent."""
    gov = case.setdefault("governance", {})
    actions = []
    for appr in gov.get("approvals", []):
        if appr.get("applied"):
            continue
        if appr.get("by_uid") != C.OWNER:
            actions.append({"pending": appr.get("pending_id"),
                            "refused": "by_uid %r != OWNER %r" % (appr.get("by_uid"), C.OWNER)})
            continue  # do NOT mark applied; it was never a valid Zoe sign-off
        pid = appr.get("pending_id")
        pending = _pending_by_id(case, pid)
        decision = appr.get("decision")

        if decision == "approve":
            gate = (pending or {}).get("gate", "close")
            if gate in ("close", "memory_promotion"):
                try:
                    commits = promote(case, memwrite=memwrite)
                except RuntimeError as e:
                    actions.append({"pending": pid, "held": str(e)})
                    continue  # leave unapplied until root cause is confirmed
                case["status"] = "closed"
                cs.add_history(case, "Quincy", "approved %s -> promoted (%d) + closed" % (pid, len(commits)))
                actions.append({"pending": pid, "did": "promote+close", "commits": commits})
            elif gate == "dismiss":
                # Close WITHOUT promoting anything: a known issue Zoe does not want investigated.
                summ = (pending or {}).get("summary", "")
                case["status"] = "closed"
                case["resolution"] = {"disposition": "dismissed", "note": summ,
                                      "by": C.OWNER, "ts": cs.now_iso()}
                cs.add_history(case, "Quincy", "approved %s -> dismissed + closed (no investigation)" % pid)
                actions.append({"pending": pid, "did": "dismiss+close"})
            else:
                cs.add_history(case, "Quincy", "approved %s [%s] executed" % (pid, gate))
                actions.append({"pending": pid, "did": "gate:%s" % gate})
        elif decision in ("reject", "revise"):
            case["status"] = "investigating"
            cs.add_history(case, "Quincy", "%s %s -> back to investigating" % (decision, pid))
            actions.append({"pending": pid, "did": decision})

        appr["applied"] = True
        if pending is not None:
            pending["resolved"] = decision
    return actions
