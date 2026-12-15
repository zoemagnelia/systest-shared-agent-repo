#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy — orchestrator CLI.

Usage:
  quincy.py init
  quincy.py new --title T [--question Q] [--subsystem S ...]
               [--occurred-start ISO] [--occurred-end ISO] [--priority P]
  quincy.py show <case-id>
  quincy.py validate (<case-id> | --all)
  quincy.py reindex
  quincy.py list [--status S]

More subcommands (run, approve/reject/revise, dispatch, board) are added as the
remaining units land. Run from anywhere; this bootstraps its own dir onto the path.
"""
import os, sys, json, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C          # noqa: E402
import casestore as cs      # noqa: E402
import routing as rt        # noqa: E402
import dispatch as dp        # noqa: E402
import events as ev          # noqa: E402
import approval as ap        # noqa: E402
import board as bd           # noqa: E402
import runner as rn          # noqa: E402


def _p(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_init(a):
    path = cs.init_store()
    print("case store ready at %s" % path)


def cmd_new(a):
    occurred = {}
    if a.occurred_start:
        occurred["start"] = a.occurred_start
    if a.occurred_end:
        occurred["end"] = a.occurred_end
    case = cs.new_case(
        title=a.title, question=a.question or "",
        subsystems=a.subsystem or [], occurred=occurred,
        priority=a.priority or "normal",
    )
    cs.save_case(case)
    print(case["id"])


def cmd_show(a):
    _p(cs.load_case(a.case_id))


def cmd_validate(a):
    if a.all:
        bad = 0
        for fn in sorted(os.listdir(C.CASES)):
            if fn.startswith("CASE-") and fn.endswith(".json"):
                cid = fn[:-5]
                errs = cs.validate(cs.load_case(cid))
                if errs:
                    bad += 1
                    print("FAIL %s" % cid)
                    for e in errs:
                        print("   - %s" % e)
                else:
                    print("ok   %s" % cid)
        sys.exit(1 if bad else 0)
    errs = cs.validate(cs.load_case(a.case_id))
    if errs:
        print("INVALID %s:" % a.case_id)
        for e in errs:
            print("  - %s" % e)
        sys.exit(1)
    print("valid: %s" % a.case_id)


def cmd_reindex(a):
    n = cs.reindex()
    print("reindexed %d case(s)" % n)


def cmd_route(a):
    case = cs.load_case(a.case_id)
    result = rt.route(case)
    if a.apply:
        case["assigned_smes"] = result["assigned"]
        cs.add_history(case, "Quincy", "routed to %s" % (
            ", ".join(s["sme"] for s in result["assigned"]) or "(no owner)"))
        cs.save_case(case)
        print("applied %d assignment(s) to %s" % (len(result["assigned"]), a.case_id))
    _p(result)


def cmd_task_add(a):
    case = cs.load_case(a.case_id)
    task = dp.add_task(case, sme=a.sme, ask=a.ask, depends_on=a.depends_on or [])
    cs.save_case(case)
    print("%s queued for %s" % (task["id"], a.sme))


def cmd_packet(a):
    case = cs.load_case(a.case_id)
    task = dp.task_by_id(case, a.task)
    if not task:
        sys.exit("no such task: %s" % a.task)
    print(dp.build_packet(case, task))


def cmd_dispatch(a):
    case = cs.load_case(a.case_id)
    results = dp.dispatch_ready(case, dry_run=not a.live, timeout=a.timeout)
    cs.save_case(case)
    for r in results:
        if r.get("skipped"):
            print("SKIP %s: %s" % (r["task"], r["skipped"]))
        elif r.get("dry_run"):
            print("\n===== DRY-RUN %s -> %s (deck: %s) =====" % (r["task"], r["sme"], r["deck_id"]))
            print("$ " + " ".join(("'%s'" % x if " " in x or "\n" in x else x) for x in r["argv"][:4]) + " ... (packet below)")
            print("----- relay packet -----")
            print(r["packet"])
        else:
            print("SENT %s -> %s rc=%s" % (r["task"], r["sme"], r.get("returncode")))


def cmd_return(a):
    case = cs.load_case(a.case_id)
    task = dp.task_by_id(case, a.task)
    if not task:
        sys.exit("no such task: %s" % a.task)
    reply = open(a.reply_file, encoding="utf-8").read() if a.reply_file else (a.reply or "")
    fid, structured = dp.record_return(case, task, reply)
    cs.save_case(case)
    print("recorded %s (structured=%s)" % (fid or "(none)", structured))


def cmd_events(a):
    if a.fixture:
        if not a.source:
            sys.exit("--fixture requires --source")
        fixture = json.load(open(a.fixture, encoding="utf-8"))
        fetcher = lambda since: [e for e in fixture if e.get("updated", "") >= since]  # noqa: E731
        _p(ev.process_source(a.source, fetcher, dry_run=not a.live))
    else:
        _p(ev.run_all(dry_run=not a.live, only=a.source))


def cmd_jira_scan(a):
    _p(ev.scan_jira(since_days=a.since_days, limit=a.limit))


def cmd_jira_open(a):
    _p(ev.open_jira_issue(a.key, dry_run=not a.live))


def _latest_pending(case):
    pend = [p for p in case.get("governance", {}).get("pending", []) if not p.get("resolved")]
    return pend[-1]["id"] if pend else None


def _decide(a, decision):
    case = cs.load_case(a.case_id)
    pid = a.pending or _latest_pending(case)
    if not pid:
        sys.exit("no unresolved pending approval on %s" % a.case_id)
    uid = ap.record_approval(case, pid, decision, note=a.note or "", via=a.via or "host-cli",
                             by_uid=a.by_uid)
    cs.save_case(case)
    print("recorded %s on %s %s (by_uid=%s)" % (decision, a.case_id, pid, uid))


def cmd_approve(a):  _decide(a, "approve")
def cmd_reject(a):   _decide(a, "reject")
def cmd_revise(a):   _decide(a, "revise")


def cmd_request_approval(a):
    case = cs.load_case(a.case_id)
    if a.summary:
        pid = ap.request_gate(case, a.gate, a.summary)
    else:
        pid = ap.request_close(case)
    cs.save_case(case)
    print("requested approval %s [%s] on %s" % (pid, a.gate, a.case_id))


def cmd_apply_approvals(a):
    case = cs.load_case(a.case_id)
    actions = ap.apply_approvals(case, memwrite=not a.no_memwrite)
    cs.save_case(case)
    _p({"case": a.case_id, "status": case.get("status"), "actions": actions})


def cmd_board(a):
    _p(bd.build_board())


def cmd_run(a):
    # safe by default; --live turns on both event writes and dispatch + memory writes
    events_live = a.live or a.events_live
    dispatch_live = a.live or a.dispatch_live
    memwrite = (a.live or a.memwrite) and not a.no_memwrite
    _p(rn.tick(events_live=events_live, dispatch_live=dispatch_live,
               memwrite=memwrite, timeout=a.timeout))


def cmd_list(a):
    idx = cs.load_index()
    for r in idx.get("cases", []):
        if a.status and r.get("status") != a.status:
            continue
        print("%-34s  %-16s  %s" % (r.get("id"), r.get("status"), r.get("title")))


def build_parser():
    ap = argparse.ArgumentParser(prog="quincy", description="Quincy orchestrator CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(fn=cmd_init)

    p = sub.add_parser("new"); p.set_defaults(fn=cmd_new)
    p.add_argument("--title", required=True)
    p.add_argument("--question", default="")
    p.add_argument("--subsystem", action="append")
    p.add_argument("--occurred-start", dest="occurred_start")
    p.add_argument("--occurred-end", dest="occurred_end")
    p.add_argument("--priority")

    p = sub.add_parser("show"); p.set_defaults(fn=cmd_show)
    p.add_argument("case_id")

    p = sub.add_parser("validate"); p.set_defaults(fn=cmd_validate)
    p.add_argument("case_id", nargs="?")
    p.add_argument("--all", action="store_true")

    p = sub.add_parser("route"); p.set_defaults(fn=cmd_route)
    p.add_argument("case_id")
    p.add_argument("--apply", action="store_true", help="write assigned_smes to the case")

    p = sub.add_parser("task-add"); p.set_defaults(fn=cmd_task_add)
    p.add_argument("case_id")
    p.add_argument("--sme", required=True)
    p.add_argument("--ask", required=True)
    p.add_argument("--depends-on", dest="depends_on", action="append")

    p = sub.add_parser("packet"); p.set_defaults(fn=cmd_packet)
    p.add_argument("case_id")
    p.add_argument("--task", required=True)

    p = sub.add_parser("dispatch"); p.set_defaults(fn=cmd_dispatch)
    p.add_argument("case_id")
    p.add_argument("--live", action="store_true", help="actually send via agent-deck (default: dry-run)")
    p.add_argument("--timeout", type=int, default=300)

    p = sub.add_parser("return"); p.set_defaults(fn=cmd_return)
    p.add_argument("case_id")
    p.add_argument("--task", required=True)
    p.add_argument("--reply")
    p.add_argument("--reply-file", dest="reply_file")

    p = sub.add_parser("events"); p.set_defaults(fn=cmd_events)
    p.add_argument("--source")
    p.add_argument("--live", action="store_true", help="write cases (default: dry-run)")
    p.add_argument("--fixture", help="JSON file of events (testing); requires --source")

    p = sub.add_parser("jira-scan"); p.set_defaults(fn=cmd_jira_scan)
    p.add_argument("--since-days", dest="since_days", type=int, default=30)
    p.add_argument("--limit", type=int, default=50)

    p = sub.add_parser("jira-open"); p.set_defaults(fn=cmd_jira_open)
    p.add_argument("key")
    p.add_argument("--live", action="store_true", help="actually open the case (default: dry-run)")

    p = sub.add_parser("request-approval"); p.set_defaults(fn=cmd_request_approval)
    p.add_argument("case_id")
    p.add_argument("--gate", default="close")
    p.add_argument("--summary")

    for name, fn in (("approve", cmd_approve), ("reject", cmd_reject), ("revise", cmd_revise)):
        p = sub.add_parser(name); p.set_defaults(fn=fn)
        p.add_argument("case_id")
        p.add_argument("--pending")
        p.add_argument("--note")
        p.add_argument("--via")
        p.add_argument("--by-uid", dest="by_uid", help="override OS user (testing/relay)")

    p = sub.add_parser("apply-approvals"); p.set_defaults(fn=cmd_apply_approvals)
    p.add_argument("case_id")
    p.add_argument("--no-memwrite", action="store_true", help="don't write SME MEMORY.md (plan only)")

    sub.add_parser("board").set_defaults(fn=cmd_board)

    p = sub.add_parser("run"); p.set_defaults(fn=cmd_run)
    p.add_argument("--live", action="store_true", help="full autonomous tick: live events + dispatch + memory writes")
    p.add_argument("--events-live", dest="events_live", action="store_true")
    p.add_argument("--dispatch-live", dest="dispatch_live", action="store_true")
    p.add_argument("--memwrite", action="store_true")
    p.add_argument("--no-memwrite", dest="no_memwrite", action="store_true")
    p.add_argument("--timeout", type=int, default=300)

    sub.add_parser("reindex").set_defaults(fn=cmd_reindex)

    p = sub.add_parser("list"); p.set_defaults(fn=cmd_list)
    p.add_argument("--status")
    return ap


def main():
    ap = build_parser()
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
