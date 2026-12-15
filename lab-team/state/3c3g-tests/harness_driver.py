"""Scratch stand-in for `python3 config-snapshot-pull.py <wt>`: loads the REAL driver
(DRIVER_UNDER_TEST) and fakes only the network. Scenario via env H_SCENARIO (json):
  {"switch:<label>"|"host:<label>": "fail"|"empty"|"change"|"ok"|"fail_and_rm", ...}
Default per target: write the HEAD copy back unchanged if tracked (== 'unchanged config'),
else fail (like the real mdc/mcl hosts that never produced a snapshot)."""
import asyncio, importlib.util, json, os, subprocess, sys
from pathlib import Path

wt = sys.argv[1]
from importlib.machinery import SourceFileLoader
spec = importlib.util.spec_from_file_location(
    "drv", os.environ["DRIVER_UNDER_TEST"],
    loader=SourceFileLoader("drv", os.environ["DRIVER_UNDER_TEST"]))   # .bak files don't end in .py
drv = importlib.util.module_from_spec(spec)
sys.argv = [os.environ["DRIVER_UNDER_TEST"], wt]
spec.loader.exec_module(drv)
W = Path(wt)
scn = json.loads(os.environ.get("H_SCENARIO", "{}"))

def head_text(rel):
    r = subprocess.run(["git", "-C", wt, "show", f"HEAD:{rel}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None

def fake(kind, d, rel):
    mode = scn.get(f"{kind}:{d['label']}")
    dest = W / rel
    base = head_text(rel)
    res = lambda ok, err="": {"label": d["label"], "ip": d["ip"], "ok": ok,
                              "stdout": f"Saved to {rel}" if ok else "", "stderr": err, "rc": 0 if ok else -1}
    if mode in ("fail", "fail_and_rm") or (mode is None and base is None):
        if mode == "fail_and_rm" and dest.exists():
            dest.unlink()                      # emulate the ticket's hypothesised mechanism
        return res(False, "simulated unreachable")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if mode == "empty":
        dest.write_text("")                    # reachable, answered 200, empty body
    elif mode == "change":
        dest.write_text((base or "") + "\n! simulated real change\n")
    else:
        dest.write_text(base or "")
    return res(True)

drv.alf.pull_aruba_config = lambda sw: fake("switch", sw, f"lab_configs/{sw['lab']}/switch_running_config/{sw['label']}.cfg")
async def _np(h, keys): return fake("host", h, f"lab_configs/{h['lab']}/netplan/{h['label']}.yaml")
drv.alf.pull_netplan_host = _np
async def _env(host): return {}
drv.read_remote_env = _env

asyncio.run(drv.main())
rm = os.environ.get("H_POSTRUN_RM")
if rm and (W / rm).exists():
    (W / rm).unlink()                          # stray deletion AFTER the driver, before the add
