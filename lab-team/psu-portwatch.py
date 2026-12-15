#!/usr/bin/env python3
"""PSU port watch - read-only link-state monitor for the lab power-supply switch ports.

Covers scitl1 / scitl2 / critl. For each lab it logs into the Aruba switch (read-only),
discovers which ACCESS ports carry a power-supply NIC (MAC OUI 8c:1f:64, skipping trunk
ports that carry many MACs), and records link up/down + speed changes. Exact flap times
come from the switch event log; current state comes from 'show interfaces brief'; PSU IPs
are resolved best-effort from the jump host's ARP cache.

CHANGE-ONLY: a flap/link event is appended only when it actually happens (plus one daily
heartbeat). Output: monthly NDJSON + a live status snapshot under ~/lab-team/state/.

No secrets touched: the switch password is sourced from each lab's .env on the jump host,
inside the remote shell, and never printed or stored here.
"""
import json, os, re, subprocess, datetime

STATE_DIR = os.path.expanduser("~/lab-team/state")
STATUS    = os.path.join(STATE_DIR, "psu-portwatch-status.json")
STATE     = os.path.join(STATE_DIR, "psu-portwatch-state.json")

LABS = {
    "scitl1": {"switch": "10.1.186.2", "jump": "joby@10.1.186.64"},
    "scitl2": {"switch": "10.1.187.2", "jump": "joby@10.1.187.64"},
    "critl":  {"switch": "10.29.96.3", "jump": "joby@10.29.96.64"},
}
PSU_OUI = "8c1f64"                 # power-supply NIC OUI (switch table form, no separators)
OUI_COLON = "8c:1f:64"            # ARP-cache form
ACCESS_MAX_MACS = 4               # a PSU access port has few MACs; trunks have many -> skip
SSH_KEX = ("-o KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1 "
           "-o HostKeyAlgorithms=+ssh-rsa,ssh-dss -o PubkeyAcceptedAlgorithms=+ssh-rsa "
           "-o Ciphers=+aes128-cbc,3des-cbc -o MACs=+hmac-sha1")

SNIPPET = r'''set +e
echo "### NEIGH"
ip neigh show 2>/dev/null | grep -i "__OUI__"
echo "### SWITCH"
set -a; source ~/Documents/lab-automation/.env 2>/dev/null; set +a
export SSHPASS="${SWITCH_PASS_SWNET01:-$SWITCH_PASS}"
SSHOPTS="-tt -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 __KEX__"
{
  sleep 3; printf '\r'
  sleep 2; printf 'no page\r'
  sleep 2; printf 'show interfaces brief\r'
  sleep 5; printf 'show arp\r'
  sleep 5; printf 'show mac-address\r'
  sleep 12; printf 'show logging -r\r'
  sleep 18; printf 'exit\r'
  sleep 2
} | sshpass -e ssh $SSHOPTS manager@__SWITCH__ 2>&1 | sed -r "s/\x1B\[[0-9;?]*[a-zA-Z]//g; s/\x1B[=>()][A-Za-z0-9]?//g" | tr -d '\r'
'''

MAC_RE   = re.compile(r"([0-9a-fA-F]{6})-([0-9a-fA-F]{6})\s+(\d+/\d+)\s+(\d+)")
BRIEF_RE = re.compile(r"^\s*(\d+/\d+)\s+\S+\s+\|\s+\S+\s+(\S+)\s+(\S+)\s+(\S+)", re.MULTILINE)
LOG_RE   = re.compile(r"^[IWD]\s+(\d+)/(\d+)/(\d+)\s+(\d+):(\d+):(\d+)\s+\d+\s+ports:.*\bport (\d+/\d+) is now (on-line|off-line)")
NEIGH_RE = re.compile(r"(\d+\.\d+\.\d+\.\d+)\s+dev\s+\S+\s+lladdr\s+(([0-9a-f]{2}:){5}[0-9a-f]{2})", re.I)
ARP_RE   = re.compile(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{6})-([0-9a-fA-F]{6})\s+\w+\s+(\d+/\d+)")


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def run_lab(lab, cfg):
    """SSH box->jump->switch (read-only). Returns (neigh_text, switch_text) or (None, errmsg)."""
    snip = (SNIPPET.replace("__OUI__", OUI_COLON)
                   .replace("__KEX__", SSH_KEX)
                   .replace("__SWITCH__", cfg["switch"]))
    try:
        p = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=12", "-o", "BatchMode=yes", cfg["jump"], "bash", "-s"],
            input=snip, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None, "jump/switch timeout"
    out = p.stdout
    if "### SWITCH" not in out:
        return None, "jump unreachable or no switch section"
    neigh, sw = out.split("### SWITCH", 1)
    return neigh, sw


def parse_mac_table(text):
    """port -> set(macs_nosep); plus mac_nosep -> port for PSU macs."""
    port_macs, mac_port = {}, {}
    for m in MAC_RE.finditer(text):
        mac = (m.group(1) + m.group(2)).lower()
        port = m.group(3)
        port_macs.setdefault(port, set()).add(mac)
        mac_port[mac] = port
    return port_macs, mac_port


def discover_psu_ports(port_macs):
    """Access ports (<= ACCESS_MAX_MACS macs) that carry a PSU-OUI mac."""
    psu = {}   # port -> psu mac
    for port, macs in port_macs.items():
        if len(macs) > ACCESS_MAX_MACS:
            continue
        for mac in macs:
            if mac.startswith(PSU_OUI):
                psu[port] = mac
                break
    return psu


def parse_brief(text, ports):
    st = {}
    for m in BRIEF_RE.finditer(text):
        port = m.group(1)
        if port in ports:
            st[port] = {"enabled": m.group(2), "status": m.group(3), "mode": m.group(4)}
    return st


def parse_log_events(text, ports):
    evs = []
    for ln in text.splitlines():
        m = LOG_RE.match(ln.strip())
        if not m:
            continue
        port = m.group(7)
        if port not in ports:
            continue
        mm, dd, yy, H, M, S = (int(m.group(i)) for i in range(1, 7))
        dt = datetime.datetime(2000 + yy, mm, dd, H, M, S)
        evs.append((dt, port, m.group(8)))
    return evs


def parse_neigh(text):
    out = {}
    for m in NEIGH_RE.finditer(text):
        out[m.group(2).replace(":", "").lower()] = m.group(1)
    return out


def parse_arp(text):
    """Switch 'show arp' -> {mac_nosep: ip}. Reliable even when the jump's cache is empty."""
    out = {}
    for m in ARP_RE.finditer(text):
        out[(m.group(2) + m.group(3)).lower()] = m.group(1)
    return out


def fmt_mac(nosep):
    return ":".join(nosep[i:i+2] for i in range(0, 12, 2))


def _to_utc(ts):
    d = datetime.datetime.fromisoformat(ts)
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(datetime.timezone.utc)


def _disp_time(ts):
    """Switch-log times are UTC-naive; show them in local time."""
    try:
        return _to_utc(ts).astimezone().strftime("%H:%M:%S")
    except Exception:
        return ts


def cmd_pending(window_hours=6):
    """Print a one-line push-ready summary of flap events not yet notified; mark them notified.
    Prints nothing (empty) when there is nothing new. Used by the app's scheduled notifier task."""
    state = load_json(STATE, {})
    status = load_json(STATUS, {})
    now = datetime.datetime.now(datetime.timezone.utc)
    floor = now - datetime.timedelta(hours=window_hours)
    thr = state.get("notified_through")
    if thr:
        try:
            floor = max(floor, _to_utc(thr))
        except Exception:
            pass
    months = sorted({now.strftime("%Y-%m"), (now - datetime.timedelta(days=2)).strftime("%Y-%m")})
    evs = []
    for mo in months:
        p = os.path.join(STATE_DIR, f"psu-portwatch-{mo}.ndjson")
        if not os.path.exists(p):
            continue
        for ln in open(p):
            try:
                e = json.loads(ln)
                if e.get("event") not in ("link-down", "link-up", "snapshot-change"):
                    continue
                d = _to_utc(e["ts"])
            except Exception:
                continue
            if d > floor:
                evs.append((d, e))
    if not evs:
        return
    newest = max(d for d, _ in evs)
    by = {}
    for d, e in evs:
        by.setdefault(e["lab"], []).append((d, e))
    parts = []
    for lab in sorted(by):
        items = by[lab]
        ports = sorted({e["port"] for _, e in items})
        tmin = _disp_time(min(d for d, _ in items).isoformat())
        curdown = sorted(p for p, s in status.get("labs", {}).get(lab, {}).get("ports", {}).items()
                         if s.get("status") == "Down")
        if curdown:
            parts.append(f"{lab} {','.join(curdown)} DOWN now (since ~{tmin})")
        else:
            parts.append(f"{lab} {','.join(ports)} flapped ~{tmin} (recovered)")
    state["notified_through"] = newest.isoformat()
    with open(STATE, "w") as f:
        json.dump(state, f, indent=2)
    print(("PSU port event: " + " | ".join(parts))[:290])


def main():
    os.makedirs(STATE_DIR, exist_ok=True)
    state = load_json(STATE, {})
    status = {"generated": now_iso(), "labs": {}}
    events = []
    today = datetime.date.today().isoformat()
    month = datetime.date.today().strftime("%Y-%m")
    events_path = os.path.join(STATE_DIR, f"psu-portwatch-{month}.ndjson")

    for lab, cfg in LABS.items():
        lst = state.setdefault(lab, {"last_log": None, "ports": {}, "heartbeat": None})
        neigh_t, sw_t = run_lab(lab, cfg)
        if neigh_t is None:
            status["labs"][lab] = {"ok": False, "error": sw_t}
            events.append({"ts": now_iso(), "lab": lab, "event": "poll-failed", "detail": sw_t})
            continue

        port_macs, _ = parse_mac_table(sw_t)
        psu = discover_psu_ports(port_macs)        # port -> psu mac
        ip_by_mac = parse_arp(sw_t)                # switch ARP (reliable)
        for k, v in parse_neigh(neigh_t).items():  # jump ARP cache as fallback
            ip_by_mac.setdefault(k, v)
        brief = parse_brief(sw_t, set(psu))

        # exact flap events from the switch log, newer than what we've already recorded
        last_log = lst.get("last_log")
        last_dt = datetime.datetime.fromisoformat(last_log) if last_log else None
        log_evs = parse_log_events(sw_t, set(psu))
        newest = last_dt
        for dt, port, state_s in sorted(log_evs):
            if last_dt is not None and dt <= last_dt:
                continue
            mac = psu.get(port, "")
            events.append({
                "ts": dt.isoformat(), "lab": lab, "port": port,
                "mac": fmt_mac(mac) if mac else None,
                "ip": ip_by_mac.get(mac),
                "event": "link-down" if state_s == "off-line" else "link-up",
            })
            if newest is None or dt > newest:
                newest = dt
        if newest is not None:
            lst["last_log"] = newest.isoformat()

        # current snapshot + snapshot-level change capture (covers non-logged transitions)
        lab_ports = {}
        for port in sorted(psu):
            mac = psu[port]
            cur = brief.get(port, {})
            snap = {"mac": fmt_mac(mac), "ip": ip_by_mac.get(mac),
                    "status": cur.get("status", "?"), "mode": cur.get("mode", "?"),
                    "enabled": cur.get("enabled", "?")}
            prev = lst["ports"].get(port, {})
            if prev and prev.get("status") not in (None, "?") and snap["status"] not in (None, "?") \
               and prev.get("status") != snap["status"] and not log_evs:
                events.append({"ts": now_iso(), "lab": lab, "port": port,
                               "mac": snap["mac"], "ip": snap["ip"],
                               "event": "snapshot-change",
                               "from": prev.get("status"), "to": snap["status"]})
            lst["ports"][port] = snap
            lab_ports[port] = snap
        status["labs"][lab] = {"ok": True, "switch": cfg["switch"], "ports": lab_ports}

    # one heartbeat per lab per day
    for lab, cfg in LABS.items():
        lst = state.get(lab, {})
        if status["labs"].get(lab, {}).get("ok") and lst.get("heartbeat") != today:
            events.append({"ts": now_iso(), "lab": lab, "event": "heartbeat",
                           "ports": {p: s["status"] for p, s in status["labs"][lab]["ports"].items()}})
            lst["heartbeat"] = today

    if events:
        with open(events_path, "a") as f:
            for e in events:
                f.write(json.dumps(e) + "\n")
    with open(STATUS, "w") as f:
        json.dump(status, f, indent=2)
    with open(STATE, "w") as f:
        json.dump(state, f, indent=2)

    print(f"[{now_iso()}] polled {len(LABS)} labs; "
          f"{sum(1 for l in status['labs'].values() if l.get('ok'))} ok; "
          f"{len(events)} event(s) written to {events_path if events else '(none)'}")
    for lab in LABS:
        li = status["labs"].get(lab, {})
        if li.get("ok"):
            ps = li["ports"]
            summ = ", ".join(f"{p}:{s['status']}" for p, s in sorted(ps.items()))
            print(f"  {lab:7} ({len(ps)} PSU ports) {summ}")
        else:
            print(f"  {lab:7} ERROR: {li.get('error')}")


if __name__ == "__main__":
    import sys
    if "--pending" in sys.argv:
        cmd_pending()
    else:
        main()
