#!/usr/bin/env python3
"""Shared lab attribution (stdlib only) — the TeamCity buildTypeId token and
sim-agent maps used by both teamcity-queue.py and analytics/ingest.py.

Order matters in lab_of() and ITL1 uses a lookbehind so it does NOT match
inside SCITL1 (...S-C-ITL1...).
"""
import re

LABS = ["scitl1", "scitl2", "critl", "itl1", "mcl"]

# sim-PC agents, one per dedicated lab (itl-sim03=scitl2, itl-sim05=scitl1,
# critl-sim01=critl -- note the itl-simNN names are stale from before the
# hosts were renamed). itl1/mcl have no dedicated sim agent.
AGENT_LAB = {"itl-sim03": "scitl2", "itl-sim05": "scitl1", "critl-sim01": "critl"}


def lab_of(build_type_id):
    """Lab from the buildTypeId token."""
    s = build_type_id or ""
    if "SCITL2" in s: return "scitl2"
    if "SCITL1" in s: return "scitl1"
    if "CRITL" in s:  return "critl"
    if re.search(r"(?<![A-Za-z])MCL(?![A-Za-z])", s): return "mcl"
    if re.search(r"(?<![A-Za-z])ITL1(?![0-9])", s): return "itl1"
    return None
