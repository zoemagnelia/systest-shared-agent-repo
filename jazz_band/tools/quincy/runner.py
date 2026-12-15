#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy run loop — one cron-invocable tick.

A tick does the deterministic plumbing, in order:
  1. Ingest events from every source (watermarked, idempotent).
  2. For each non-closed case: dispatch ready tasks, then apply any recorded
     approvals (promote confirmed root cause + close on Zoe's sign-off).
  3. Regenerate the Board view (cases/board.json).

SAFE BY DEFAULT: unless told otherwise, events and dispatch run dry and memory is
not written, so `quincy.py run` is harmless. The cron wrapper passes the live
flags. Triage classification and root-cause SYNTHESIS are judgment the Quincy
agent (Opus) does; this loop is the mechanical spine it drives.

Stdlib only.
"""
import os

import config as C
import casestore as cs
import dispatch as dp
import approval as ap
import events as ev
import board as bd

BOARD_JSON = os.path.join(C.CASES, "board.json")


def tick(events_live=False, dispatch_live=False, memwrite=False, timeout=300):
    summary = {"ts": cs.now_iso(),
               "events_live": events_live, "dispatch_live": dispatch_live, "memwrite": memwrite,
               "events": [], "cases": [], "board_count": 0}

    # 1. ingest
    summary["events"] = ev.run_all(dry_run=not events_live)

    # 2. per-case dispatch + approvals (reload index after ingest may have added cases)
    for row in cs.load_index().get("cases", []):
        if row.get("status") == "closed":
            continue
        case = cs.load_case(row["id"])
        disp = dp.dispatch_ready(case, dry_run=not dispatch_live, timeout=timeout)
        appl = ap.apply_approvals(case, memwrite=memwrite)
        if disp or appl:
            cs.save_case(case)
        if disp or appl:
            summary["cases"].append({"id": case["id"], "status": case.get("status"),
                                     "dispatched": len(disp), "approvals": len(appl)})

    # 3. board view
    board = bd.build_board()
    cs._write_json(BOARD_JSON, board)
    summary["board_count"] = board["count"]
    return summary
