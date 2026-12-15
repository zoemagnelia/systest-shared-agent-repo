#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy Board view — render the case registry into a read-only status view.

The Investigation Board is a generated VIEW over the case store (the store stays
the source of truth). This emits one record per case for the cloud-artifact sync,
alongside the existing TODO board (board_sync/parse_todos.py).

Run as a script to print JSON to stdout. Stdlib only.
"""
import json

import config as C
import casestore as cs


def _case_record(case):
    gov = case.get("governance", {}) or {}
    pending = [p for p in gov.get("pending", []) if not p.get("resolved")]
    return {
        "id": case["id"],
        "title": case.get("title", ""),
        "status": case.get("status", ""),
        "owner": case.get("owner", ""),
        "priority": case.get("priority", ""),
        "subsystems": case.get("subsystems", []),
        "occurred": case.get("occurred", {}),
        "assigned": [s.get("alias") or s.get("sme") for s in case.get("assigned_smes", [])],
        "findings": len(case.get("findings", [])),
        "confirmed_findings": sum(1 for f in case.get("findings", []) if f.get("status") == "confirmed"),
        "open_tasks": sum(1 for t in case.get("tasks", []) if t.get("status") in ("queued", "dispatched")),
        "awaiting_approval": [p.get("summary") for p in pending],
        "flags": case.get("flags", []),
        "root_cause": (case.get("root_cause", {}) or {}).get("status", ""),
        "updated": next((r.get("updated") for r in cs.load_index().get("cases", [])
                         if r.get("id") == case["id"]), ""),
    }


def build_board():
    idx = cs.load_index()
    cases = []
    for row in idx.get("cases", []):
        try:
            cases.append(_case_record(cs.load_case(row["id"])))
        except FileNotFoundError:
            continue
    order = {"awaiting_approval": 0, "blocked": 1, "investigating": 2, "reopened": 3,
             "open": 4, "deferred": 5, "closed": 6}
    cases.sort(key=lambda c: (order.get(c["status"], 9), c["id"]))
    return {"generatedAt": cs.now_iso(), "generatedBy": "Quincy (orchestrator)",
            "cases": cases, "count": len(cases)}


if __name__ == "__main__":
    print(json.dumps(build_board(), ensure_ascii=False, indent=2))
