#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy routing / ownership map — subsystem & signal -> SME.

This is how the orchestrator decides who gets a case, and the deliberate place
boundary ambiguity is resolved (e.g. VP actuator current = Cory, VP string pot =
Dizzy; a bare "VP" is ambiguous so both are assigned). Keyword match is
case-insensitive substring over the case's subsystems, tags, question and data
window sources. A case can route to several SMEs; subsystems that match no owner
land in `unassigned` with a suggested owner (the known coverage gaps).

Stdlib only.
"""
import config as C

# role -> (match keywords, default "for" label)
OWNERSHIP = [
    ("motor_expert", [
        "motor", "actuator", "epu", "torque", "homing", "rvit",
        "iq", "peak phase", "phase current", "inverter current", "drive current",
        "esc", "gdu", "gsb", "propulsion",
    ], "motors / actuators / EPU; VP actuator drive & phase current (HRR)"),
    ("lab_equipment_expert", [
        "string pot", "tdms", "daq", "veristand", "dyno", "cabinet", "cooling",
        "lab power", "emulator", "als", "load", "stand", "bench", "fixture",
    ], "lab rig / DAQ / TDMS; VP string pot & ALS load (stand)"),
    ("power_network_expert", [
        "power network", "powered data network", "hv", "high voltage", "high-voltage",
        "bus", "qi", "efuse", "e-fuse", "distribution", "battery bus",
    ], "powered data network; HV bus / QI current context"),
    ("configuration-monitor", [
        "config", "configuration", "preset", "sim preset", "setting",
    ], "configuration monitoring"),
]

# bare "VP" / "variable pitch" is a known boundary: assign both actuator + stand owners
AMBIGUOUS = {
    ("vp", "variable pitch"): ["motor_expert", "lab_equipment_expert"],
}

# subsystems with no SME owner yet -> suggested owner text (coverage gaps)
GAPS = [
    (["esds", "battery"], "ESDS / battery SME (none mapped)"),
    (["flight sensor", "sensors"], "Flight Sensors SME (none mapped)"),
    (["claw"], "CLAW SME (none mapped)"),
    (["ifpcs", "slr"], "IFPCS / SLR SME (none mapped); Cory partial for effector data"),
    (["inceptor", "pilot inceptor"], "Pilot Inceptors SME (none mapped)"),
]


def _haystack(case):
    parts = []
    parts.append(case.get("title", "") or "")
    parts += case.get("subsystems", []) or []
    parts += case.get("tags", []) or []
    parts.append(case.get("question", "") or "")
    for w in case.get("data_windows", []) or []:
        parts += w.get("sources", []) or []
    return " \n ".join(parts).lower()


# combined vocabulary (owner keywords + ambiguous + gap keywords) for turning a
# free-text title into subsystem tags that both routing and gap-detection use.
def _vocab():
    v = set()
    for _role, kws, _label in OWNERSHIP:
        v |= set(kws)
    for keys in AMBIGUOUS:
        v |= set(keys)
    for keys, _s in GAPS:
        v |= set(keys)
    return sorted(v, key=len, reverse=True)


def classify_subsystems(text):
    """Extract known subsystem tags from free text (e.g. a Polarion title)."""
    t = (text or "").lower()
    return [kw for kw in _vocab() if kw in t]


def _roles_for(text):
    """Return {role: reason} for everything that matches `text`."""
    hits = {}
    for role, kws, label in OWNERSHIP:
        matched = [k for k in kws if k in text]
        if matched:
            hits[role] = "%s  [matched: %s]" % (label, ", ".join(matched))
    for keys, roles in AMBIGUOUS.items():
        if any(k in text for k in keys):
            for role in roles:
                hits.setdefault(role, "ambiguous VP boundary — assigned actuator + stand owners")
    return hits


def route(case):
    """Compute assignments and coverage gaps for a case.

    Returns {"assigned": [{sme, alias, for}], "unassigned": [{subsystem, suggestedOwner}]}.
    """
    text = _haystack(case)
    hits = _roles_for(text)
    assigned = [
        {"sme": role, "alias": C.ROLE_TO_ALIAS.get(role, role), "for": reason}
        for role, reason in sorted(hits.items())
    ]

    unassigned = []
    for sub in case.get("subsystems", []) or []:
        s = sub.lower()
        if _roles_for(s):
            continue  # this subsystem already has an owner
        for keys, suggestion in GAPS:
            if any(k in s for k in keys):
                unassigned.append({"subsystem": sub, "suggestedOwner": suggestion})
                break
    return {"assigned": assigned, "unassigned": unassigned}
