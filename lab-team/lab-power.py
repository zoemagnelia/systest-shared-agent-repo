#!/usr/bin/env python3
"""lab-power.py — cheap, READ-ONLY per-lab HV power poll for the dashboard.

For each lab with a VeriStand, ssh to its maint PC and GET /webservice/data
(the same read-only endpoint lab_is_powered() uses), classify ON/OFF, and write
webroot/lab-power.json. The box cannot reach VeriStand IPs directly, so the GET
runs on the maint PC, which reads its own VERISTAND_IP from .env.

SAFETY: this is strictly read-only. It issues a GET and nothing else — no POST,
no power command, ever. It must never be able to change a lab's state.
mcl has no VeriStand and is reported n/a.
"""
import json, subprocess, os, datetime, sys, concurrent.futures

HOME = os.path.expanduser("~")
OUT = os.path.join(HOME, "lab-team", "webroot", "lab-power.json")
KEY = os.path.join(HOME, ".ssh", "id_ed25519")

# lab -> maint PC (user@ip). VERISTAND_IP is read from each host's own .env at
# poll time, so IP changes need no edit here. mcl omitted: no VeriStand.
MAINT = {
    "scitl1": "itl.service@10.1.186.202",
    "scitl2": "itl.service@10.1.187.202",
    "critl":  "itl.service@10.29.96.202",
    "itl1":   "itl.service@10.21.132.202",
}
HOT_ABOVE_V = 25.0          # any pack above this => power ON (matches podl echo)
DRY = "--dry-run" in sys.argv

# Remote: read VERISTAND_IP from .env, GET /webservice/data, print the raw JSON.
# `curl` only — GET, 8s cap, no retries that could look like activity. If the
# var is missing or curl fails, print an empty line so the parser marks unknown.
REMOTE = (
    'vip=$(grep -m1 "^VERISTAND_IP=" $HOME/Documents/lab-automation/.env '
    '| cut -d= -f2- | tr -d "\\"\\r ");'
    '[ -z "$vip" ] && { echo "NOIP"; exit 0; };'
    'curl -s -m 8 "http://$vip/webservice/data" || echo "CURLFAIL"'
)


def poll(lab, hostspec):
    row = {"lab": lab, "powered": None, "max_v": None,
           "v1": None, "v2": None, "v3": None, "v4": None, "switch": None,
           "state": "unknown", "error": None, "deployed": None, "vs_ts": None,
           "ts": datetime.datetime.now().strftime("%H:%M:%S")}
    try:
        r = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
             "-i", KEY, hostspec, REMOTE],
            capture_output=True, text=True, timeout=25)
    except subprocess.TimeoutExpired:
        row["error"] = "ssh timeout"; row["state"] = "unreachable"; return row
    out = (r.stdout or "").strip()
    if out in ("", "NOIP"):
        row["error"] = "no VERISTAND_IP"; row["state"] = "no-veristand"; return row
    if out == "CURLFAIL" or not out.startswith("{"):
        row["error"] = "veristand read failed"; row["state"] = "unreachable"; return row
    try:
        d = json.loads(out)
        volts = [float(d.get(f"Voltage{i}", 0) or 0) for i in range(1, 5)]
        switch = str(d.get("batterySwitch_state", "")).strip().lower() == "true"
        deployed = str(d.get("Deployed", "")).strip().lower() == "true"
        vs_ts = d.get("Time Stamp") or d.get("TimeStamp")
    except Exception as e:                       # noqa: BLE001
        row["error"] = f"parse: {e}"; row["state"] = "unreachable"; return row
    mx = max(volts)
    row["max_v"] = round(mx, 1)
    row["v1"], row["v2"], row["v3"], row["v4"] = (round(v, 1) for v in volts)
    row["switch"] = switch
    row["deployed"] = deployed
    row["vs_ts"] = vs_ts
    row["powered"] = mx > HOT_ABOVE_V
    row["state"] = "on" if row["powered"] else "off"
    return row


def main():
    rows = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(poll, lab, hs): lab for lab, hs in MAINT.items()}
        for f in concurrent.futures.as_completed(futs):
            r = f.result(); rows[r["lab"]] = r
    rows["mcl"] = {"lab": "mcl", "state": "no-veristand",
                   "error": "mcl has no VeriStand", "ts": rows.get("scitl1", {}).get("ts")}

    doc = {"updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "labs": {k: rows[k] for k in ("scitl1", "scitl2", "critl", "itl1", "mcl") if k in rows}}
    for lab, r in doc["labs"].items():
        v = f"{r.get('max_v')}V" if r.get("max_v") is not None else ""
        print(f"  {lab:<7} {r['state']:<12} {v}")
    if DRY:
        print("\n[dry-run] lab-power.json NOT written"); return
    tmp = OUT + ".tmp"
    json.dump(doc, open(tmp, "w"), indent=2)
    os.replace(tmp, OUT)
    print(f"\nwrote {OUT}")


main()
