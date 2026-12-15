#!/usr/bin/env python3
"""
Post the "last night — S4SYSV breakdown" as a Slack DM, every morning.

Reads the pipeline's s4sysv-rollup.json `last_night` object (same data the
dashboard's Daily Runs tab shows) and DMs a concise summary + the full
subsystem x lab table to one user.

Destination (from env): set SLACK_CHANNEL_ID to post to a channel (the bot must
be a member); leave it unset to DM a user. So: test via DM now, flip to a channel
later by setting one env var -- same script, same message.

Config (from env; the cron sources ~/lab-team/secrets/extra-secrets.env):
    SLACK_BOT_TOKEN     Bot User OAuth token (xoxb-...). REQUIRED to send.
    SLACK_CHANNEL_ID    Channel id (C.../G...) to post into. Highest priority.
    SLACK_DM_USER_IDS   Comma-separated Slack user ids for a GROUP DM (mpim).
                        2+ ids -> opens a group DM among those people + the bot
                        (needs the mpim:write scope). Overrides the single DM.
    SLACK_DM_EMAIL      Email to DM (default: rashad.ajward@joby.aero); resolved
                        to a user id via users.lookupByEmail. Lowest priority.
    SLACK_DM_USER_ID    Optional: a single Slack user id (U...) to DM directly.

Usage:
    s4sysv-morning-dm.py            # resolve target + send the DM
    s4sysv-morning-dm.py --dry-run  # print the exact message + target, send nothing
"""
import json, os, sys, argparse, re
import requests

ROLLUP = os.environ.get("S4SYSV_ROLLUP") or os.path.expanduser("~/lab-team/webroot/s4sysv-rollup.json")
TESTS = os.path.expanduser("~/lab-team/webroot/s4sysv-tests.json")
DASH = "http://10.1.141.147:2900/?only=nightly/yesterdays_runs"
SLACK = "https://slack.com/api"


def pct(x):
    return "%d%%" % round(x or 0)


def build_message():
    LN = json.load(open(ROLLUP)).get("last_night") or {}
    T = LN.get("totals") or {}
    if not T:
        return None
    w = LN.get("window") or {}
    start = (w.get("start") or "")[:10]
    end = (w.get("end") or "")[:10]
    cr = T.get("critical_runs") or 0
    ccr = T.get("critical_clean_runs") or 0
    tcr = T.get("test_clean_runs") or 0
    crp = round(100 * ccr / cr) if cr else 0
    tcp = round(100 * tcr / cr) if cr else 0
    builds = T.get("builds") or 0

    lines = []
    lines.append(":crescent_moon: *S4SYSV Automation — last night*  (%s → %s, 8am→8am)" % (start, end))
    lines.append("*%d* verification runs · *%d* critical-scenarios-clean (*%d%%*) · %d TeamCity builds"
                 % (cr, ccr, crp, builds))

    # first-ever clean callout (variant + lab grain)
    ncv = LN.get("newly_clean_variants") or {}
    ents = {}
    for e in (ncv.get("raw") or []):
        ents[(str(e.get("id")), e.get("variant"), e.get("lab"))] = e
    for e in (ncv.get("feature") or []):
        ents[(str(e.get("id")), e.get("variant"), e.get("lab"))] = e
    vlist = sorted(ents.values(), key=lambda e: (int(e["id"]) if str(e.get("id")).isdigit() else 0, e.get("variant") or ""))
    if vlist:
        def _vlabel(e):
            sp = ("%g kt" % e["speed"]) if e.get("speed") is not None else ""
            v = e.get("variant") or ""
            m = re.search(r"v[ns]c_?\d", v, re.I)
            tag = m.group(0).replace("_", "") if m else ""
            if not tag:
                mi = re.search(r"iteration_?(\d)", v, re.I)
                tag = ("iter " + mi.group(1)) if mi else ""
            return "%s (%s)" % (sp, tag) if (sp and tag) else (sp or tag or "?")
        def _joinvars(labels):
            its = [l[5:] for l in labels if l.startswith("iter ")]
            return ("iter " + ", ".join(its)) if (its and len(its) == len(labels)) else ", ".join(labels)
        groups = {}  # (id, lab) -> [(speed, label)]
        for e in vlist:
            groups.setdefault((str(e.get("id")), e.get("lab") or ""), []).append((e.get("speed"), _vlabel(e)))
        ntests = len({k[0] for k in groups})
        rows = [("Test", "Iterations", "Lab", "Variants")]
        for key in sorted(groups, key=lambda k: (int(k[0]) if k[0].isdigit() else 0, k[1])):
            labels = [l for _, l in sorted(groups[key], key=lambda x: (x[0] is None, x[0] or 0))]
            rows.append(("S4SYSV-" + key[0], str(len(labels)), key[1], _joinvars(labels)))
        w0 = max(len(r[0]) for r in rows); w1 = max(len(r[1]) for r in rows); w2 = max(len(r[2]) for r in rows)
        lines.append(":tada: *First-ever clean* — %d variants / %d tests:" % (len(vlist), ntests))
        tbl = ["%-*s  %*s  %-*s  %s" % (w0, r[0], w1, r[1], w2, r[2], r[3]) for r in rows]
        lines.append("```\n" + "\n".join(tbl) + "\n```")
    else:
        nc = LN.get("newly_clean") or {}
        ids = sorted(set((nc.get("feature") or []) + (nc.get("raw") or [])), key=lambda s: int(s) if str(s).isdigit() else 0)
        if ids:
            lines.append(":tada: *First-ever clean:*")
            for i in ids:
                lines.append("   • S4SYSV-%s" % i)

    # subsystem x lab table: critical-scenarios-clean (clean/total + rate), aligned columns
    body = []  # (name, "clean/runs", "rate%")
    for s in (LN.get("by_subsystem") or []):
        sub = s.get("subsystem") or "?"
        if sub == "Claw":
            sub = "CLAW"
        d = s.get("critical_runs") or 0
        ccr = s.get("critical_clean_runs") or 0
        body.append((sub, "%d/%d" % (ccr, d), "%d%%" % (round(100 * ccr / d) if d else 0)))
        by_lab = s.get("by_lab") or {}
        for lab in ("CRITL", "SCITL2", "SCITL1"):
            lb = by_lab.get(lab)
            if not lb or not lb.get("critical_runs"):
                continue
            ld = lb.get("critical_runs") or 0
            lccr = lb.get("critical_clean_runs") or 0
            body.append(("  " + lab, "%d/%d" % (lccr, ld), "%d%%" % (round(100 * lccr / ld) if ld else 0)))
    hdr = ("Subsystem / Lab", "Clean", "Rate")
    wn = max([len(hdr[0])] + [len(b[0]) for b in body])
    wf = max([len(hdr[1])] + [len(b[1]) for b in body])
    wr = max([len(hdr[2])] + [len(b[2]) for b in body])
    tbl = ["%-*s    %*s   %*s" % (wn, r[0], wf, r[1], wr, r[2]) for r in ([hdr] + body)]
    lines.append("*Critical scenarios clean — by subsystem & lab*")
    lines.append("```\n" + "\n".join(tbl) + "\n```")
    lines.append("Full breakdown → " + DASH)
    return "\n".join(lines)


def _ids():
    return [x for x in os.getenv("SLACK_DM_USER_IDS", "").replace(" ", "").split(",") if x]


def target_desc():
    ch = os.getenv("SLACK_CHANNEL_ID", "").strip()
    if ch:
        return "channel " + ch
    ids = _ids()
    if len(ids) >= 2:
        return "group DM (%d people: %s)" % (len(ids), ",".join(ids))
    return "DM " + (os.getenv("SLACK_DM_USER_ID", "").strip() or (ids[0] if ids else os.getenv("SLACK_DM_EMAIL", "rashad.ajward@joby.aero")))


def resolve_target(token):
    """Return (channel_id, human_desc): channel > group DM > single DM."""
    H = {"Authorization": "Bearer " + token}
    ch = os.getenv("SLACK_CHANNEL_ID", "").strip()
    if ch:
        return ch, "channel " + ch
    ids = _ids()
    if len(ids) >= 2:
        r = requests.post(SLACK + "/conversations.open", json={"users": ",".join(ids)}, headers=H, timeout=20).json()
        if not r.get("ok"):
            raise SystemExit("conversations.open (group DM) failed: %s" % r.get("error"))
        return r["channel"]["id"], "group DM (%d people)" % len(ids)
    uid = ids[0] if ids else os.getenv("SLACK_DM_USER_ID", "").strip()
    if not uid:
        email = os.getenv("SLACK_DM_EMAIL", "rashad.ajward@joby.aero").strip()
        r = requests.get(SLACK + "/users.lookupByEmail", params={"email": email}, headers=H, timeout=20).json()
        if not r.get("ok"):
            raise SystemExit("users.lookupByEmail failed: %s" % r.get("error"))
        uid = r["user"]["id"]
    r = requests.post(SLACK + "/conversations.open", json={"users": uid}, headers=H, timeout=20).json()
    if not r.get("ok"):
        raise SystemExit("conversations.open failed: %s" % r.get("error"))
    return r["channel"]["id"], "DM to " + uid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    msg = build_message()
    if not msg:
        raise SystemExit("no last_night data in rollup — nothing to send")
    if a.dry_run:
        print("=== DRY RUN (no send) ===")
        print(msg)
        print("=== target: %s ===" % target_desc())
        return
    token = os.getenv("SLACK_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("SLACK_BOT_TOKEN not set (put it in ~/lab-team/secrets/extra-secrets.env)")
    channel, desc = resolve_target(token)
    payload = {"channel": channel, "text": msg, "mrkdwn": True, "unfurl_links": False}
    sender = os.getenv("SLACK_SENDER_NAME", "").strip()
    if sender:  # overrides the bot's cached display name (needs chat:write.customize scope)
        payload["username"] = sender
    r = requests.post(SLACK + "/chat.postMessage", json=payload,
                      headers={"Authorization": "Bearer " + token}, timeout=20).json()
    if not r.get("ok"):
        raise SystemExit("chat.postMessage failed: %s" % r.get("error"))
    print("sent to %s (ts %s)" % (desc, r.get("ts")))


if __name__ == "__main__":
    main()
