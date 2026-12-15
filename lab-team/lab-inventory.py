#!/usr/bin/env python3
"""Collect a LIVE deployment inventory of the lab fleet -> webroot/inventory.json

Anti-sprawl registry. Answers "what is actually deployed/scheduled where, and does
any of it deviate from convention?" - the gap left by the existing feeds:
  - git-fleet-live.py  -> per-host repo branch/commit/dirty   (NOT what's scheduled)
  - env-consistency    -> .env key consistency                (NOT crons/units/tools)
  - psu-*watch         -> PSU health

READ-ONLY by construction (crontab -l / systemctl list / docker images / git show /
file reads). Writes NOTHING to any lab, like git-fleet-live.py. Secret-safe: records
command *shapes*, redacts anything matching PASS/TOKEN/SECRET/KEY/AUTH=.

Flags (v2):
  system-python  - a lab-automation cron runs under /usr/bin/python3, not the venv
  systemd-legacy - a lab-owned systemd unit where cron+flock+--once is the standard
                   (the approved lab-control-watch continuous /proc watcher is EXEMPT)
  image-missing  - a host's checked-out glibc_container.IMAGE tag is NOT in its
                   docker images (the glibc esc-glibc-fix->joby-glibc-shim class)
  conductor-error- a lab-team conductor is in error (e.g. shared-login expiry)
  stale-feed     - a LIVE blackboard feed is older than its freshness budget
"""
import json, subprocess, datetime, os, sys, re

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "repos", "git.na.joby.aero", "lab-automation")
HOSTS_JSON = os.path.join(REPO, "hosts.json")
OUT = os.path.join(HOME, "lab-team", "webroot", "inventory.json")
EXPECTED = os.path.join(HOME, "lab-team", "inventory_expected.json")  # approved baseline (--seed writes it)
KEY = os.path.join(HOME, ".ssh", "id_ed25519")
STATE_DIR = os.path.join(HOME, "lab-team", "state")
SSH_TIMEOUT = 20
DRY = "--dry-run" in sys.argv
SEED = "--seed" in sys.argv       # snapshot current state as the approved expected manifest

VENV = "/home/joby/venvs/itl_venv"
# tools whose cron MUST run on the venv (flag system-python if they don't)
LAB_TOOL_HINT = re.compile(r"(lab-automation|lab-team|psu_watchdog|run_itl|software_update|"
                           r"psu-|sim_update|ams-update|flight_config|poe_control)")
# lab-owned systemd units we care about (candidates for the systemd-legacy flag)
LAB_UNIT_RE = re.compile(r"(lab[-_]control|psu|fix-power|run[-_]itl|flight|sim-daemon|"
                         r"software[-_]update|conductor|lab-automation)", re.I)
# baseline of KNOWN-GOOD systemd units - established infra that legitimately IS a
# daemon (not a cron candidate). This is the start of the "expected manifest": only
# a lab-owned systemd unit NOT in this set is flagged systemd-legacy. Includes the
# Rashad-approved lab-control-watch continuous /proc watcher (2026-11-27).
SYSTEMD_KNOWN = re.compile(r"(sim-daemon|flight-config|lab-software-update|"
                           r"lab-control-watch|git-fleet|conductor|agentdeck)", re.I)
# docker images worth recording (keeps output small; covers the decode/glibc class)
DOCKER_RE = re.compile(r"(glibc|shim|cmessage|decode|bms|esc|vft)", re.I)
SYSPY = re.compile(r"/usr/bin/python3?\b")
# blackboard feeds that are meant to stay fresh (others are parked/historical - don't flag)
LIVE_FEEDS = {"git-fleet.md": 26, "teamcity.md": 26, "lab-activity.md": 26, "vft_sync.md": 6}

REMOTE_SH = r'''
redact() { sed -E 's/(PASS|PASSWORD|TOKEN|SECRET|KEY|VAULT|CRED|AUTH)=[^ ]*/\1=<redacted>/Ig'; }
echo "@@CRON@@"
crontab -l 2>/dev/null | grep -vE '^\s*#' | grep -vE '^\s*$' | redact
echo "@@SYSTEMD@@"
{ systemctl --user list-unit-files --type=service --no-legend --no-pager 2>/dev/null | awk '{print "user "$1}';
  systemctl list-unit-files --type=service --no-legend --no-pager 2>/dev/null | awk '{print "sys "$1}'; } \
  | grep -iE 'lab|psu|fix-power|run.?itl|flight|sim-daemon|software.?update|conductor'
echo "@@DOCKER@@"
docker images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep -iE 'glibc|shim|cmessage|decode|bms|esc|vft' || true
echo "@@GLIBC_WANT@@"
( cd ~/Documents/lab-automation 2>/dev/null && git show HEAD:glibc_container.py 2>/dev/null \
  | grep -oE 'IMAGE[[:space:]]*=[[:space:]]*"[^"]+"' | grep -oE '"[^"]+"' | tr -d '"' ) || true
echo "@@VENV@@"
[ -x '''+VENV+r'''/bin/python3 ] && echo present || echo absent
echo "@@END@@"
'''


def run(cmd, timeout):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as e:
        return f"__ERR__ {e}"


def ssh(user, ip, script, timeout):
    return run(["ssh", "-i", KEY, "-o", "BatchMode=yes",
                "-o", f"ConnectTimeout={timeout}", "-o", "StrictHostKeyChecking=no",
                f"{user}@{ip}", script], timeout + 5)


def classify_cron(line):
    parts = line.split()
    cmd = " ".join(parts[5:]) if len(parts) > 5 else line
    interp = "venv" if VENV in cmd else ("system-python" if SYSPY.search(cmd) else "other")
    flag = (interp == "system-python" and bool(LAB_TOOL_HINT.search(cmd)))
    # short label: the script basename if we can find one
    m = re.search(r"([\w./-]+\.py)", cmd)
    return {"script": (m.group(1).split("/")[-1] if m else cmd[:40]),
            "interp": interp, "syspy_flag": flag}


def parse_remote(raw):
    out = {"cron": [], "systemd": [], "docker": [], "glibc_want": "",
           "venv": "unknown", "reachable": True, "flags": []}
    if raw.startswith("__ERR__") or "@@END@@" not in raw:
        out["reachable"] = False
        return out
    sec = None
    for ln in raw.splitlines():
        s = ln.strip()
        if s.startswith("@@") and s.endswith("@@"):
            sec = s.strip("@").lower(); continue
        if not s:
            continue
        if sec == "cron":
            c = classify_cron(s)
            out["cron"].append(c)
            if c["syspy_flag"]:
                out["flags"].append("system-python:" + c["script"])
        elif sec == "systemd":
            out["systemd"].append(s)
            unit = s.split()[-1] if s.split() else s
            if LAB_UNIT_RE.search(unit) and not SYSTEMD_KNOWN.search(unit):
                out["flags"].append("systemd-legacy:" + unit)
        elif sec == "docker":
            out["docker"].append(s)
        elif sec == "glibc_want":
            out["glibc_want"] = s
        elif sec == "venv":
            out["venv"] = s
    # image-missing: the tag this host's code wants must be present in its images
    if out["glibc_want"]:
        if out["glibc_want"] not in out["docker"]:
            out["flags"].append("image-missing:" + out["glibc_want"])
    return out


def conductor_health():
    env = dict(os.environ, PATH=f"{HOME}/.local/bin:" + os.environ.get("PATH", ""))
    rows, flags = [], []
    try:
        r = subprocess.run(["agent-deck", "list"], capture_output=True, text=True, timeout=25, env=env)
        for ln in r.stdout.splitlines():
            m = re.match(r"\s*(\S.*?)\s{2,}(running|waiting|error|stopped|idle)\b", ln)
            if m:
                rows.append({"agent": m.group(1).strip(), "status": m.group(2)})
                if m.group(2) == "error":
                    flags.append("conductor-error:" + m.group(1).strip())
    except Exception as e:
        flags.append(f"conductor-check-failed:{e}")
    return rows, flags


def feed_health():
    rows, flags = [], []
    now = datetime.datetime.now().timestamp()
    for f, budget in LIVE_FEEDS.items():
        p = os.path.join(STATE_DIR, f)
        if not os.path.exists(p):
            flags.append(f"stale-feed:{f}(missing)"); rows.append({"feed": f, "age_h": None}); continue
        age = round((now - os.path.getmtime(p)) / 3600, 1)
        rows.append({"feed": f, "age_h": age, "budget_h": budget})
        if age > budget:
            flags.append(f"stale-feed:{f}({int(age)}h>{budget}h)")
    return rows, flags


def _host_sig(d):
    """The drift-relevant signature of a host: its cron scripts + lab-owned systemd units."""
    return {"cron": sorted({c["script"] for c in d.get("cron", [])}),
            "systemd": sorted(set(d.get("systemd", [])))}


def load_expected():
    try:
        return json.load(open(EXPECTED))
    except Exception:
        return {}


def drift_flags(hosts):
    """New/orphaned crons + units vs the approved baseline (inventory_expected.json).
    No baseline yet -> nothing to compare (run once with --seed to approve current state)."""
    exp = load_expected()
    if not exp:
        return []
    out = []
    for lbl, d in hosts.items():
        if not d.get("reachable"):
            continue
        e = exp.get(lbl)
        if e is None:
            out.append("%s:new-host" % lbl); continue
        cur = _host_sig(d)
        for s in sorted(set(cur["cron"]) - set(e.get("cron", []))):
            out.append("%s:new-cron:%s" % (lbl, s))
        for s in sorted(set(e.get("cron", [])) - set(cur["cron"])):
            out.append("%s:missing-cron:%s" % (lbl, s))
        for u in sorted(set(cur["systemd"]) - set(e.get("systemd", []))):
            out.append("%s:new-unit:%s" % (lbl, u))
        for u in sorted(set(e.get("systemd", [])) - set(cur["systemd"])):
            out.append("%s:missing-unit:%s" % (lbl, u))
    for lbl in sorted(set(exp) - set(hosts)):
        out.append("%s:expected-host-missing" % lbl)
    return out


def main():
    hosts = json.load(open(HOSTS_JSON))
    deploy = [h for h in hosts if h.get("type") == "host"
              and h.get("user") in ("joby", "itl.service", "joby.testgeneral")
              and not h.get("label", "").startswith("mdc")]
    inv = {"generated": datetime.datetime.now().isoformat(timespec="seconds"),
           "hosts": {}, "box": {}, "flags": []}
    for h in deploy:
        d = parse_remote(ssh(h["user"], h["ip"], REMOTE_SH, SSH_TIMEOUT))
        d["lab"] = h["lab"]
        d["flags"] = sorted(set(d["flags"]))
        inv["hosts"][h["label"]] = d
        inv["flags"] += [f"{h['label']}:{fl}" for fl in d["flags"]]
        if not d["reachable"]:
            inv["flags"].append(f"{h['label']}:unreachable")
    if SEED:
        manifest = {lbl: _host_sig(d) for lbl, d in inv["hosts"].items() if d.get("reachable")}
        open(EXPECTED, "w").write(json.dumps(manifest, indent=2, sort_keys=True))
        print("seeded %s: %d hosts" % (EXPECTED, len(manifest)))
        return
    inv["flags"] += drift_flags(inv["hosts"])
    cond_rows, cond_flags = conductor_health()
    feed_rows, feed_flags = feed_health()
    inv["box"] = {"conductors": cond_rows, "feeds": feed_rows}
    inv["flags"] += cond_flags + feed_flags
    inv["flags"] = sorted(set(inv["flags"]))
    js = json.dumps(inv, indent=2)
    if DRY:
        print(js)
    else:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        tmp = OUT + ".tmp"; open(tmp, "w").write(js); os.replace(tmp, OUT)
        print(f"wrote {OUT}: {len(inv['hosts'])} hosts, {len(inv['flags'])} flags")


if __name__ == "__main__":
    main()
