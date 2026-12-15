#!/usr/bin/env python3
"""Per-lab VFT bridge tag, auto-derived from each lab's VFT server Admin API —
same source as software_update.py resolve_vft_tag() / get_vft_server_version(),
but dependency-free (stdlib urllib + hosts.json) so the lab-pm gather can call it.
Output: one 'lab: vft-X.X' line per lab (or an error note). mcl usually has none."""
import json, re, sys, urllib.request
HOSTS = "/home/rashad.ajward/repos/git.na.joby.aero/lab-automation/hosts.json"
try:
    hosts = json.load(open(HOSTS))
except Exception as e:
    print(f"(hosts.json unreadable: {e})"); sys.exit(0)
servers = [h for h in hosts if isinstance(h, dict) and h.get("type") == "vft_server"]
for s in sorted(servers, key=lambda h: h.get("lab", "")):
    lab = s.get("lab", "?"); ip = s.get("ip"); port = s.get("api_port", 80)
    url = f"http://{ip}:{port}/api/Admin/application/version"
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            raw = r.read().decode("utf-8", "replace").strip()
    except Exception as e:
        print(f"{lab}: unreachable ({str(e)[:50]})"); continue
    ver = raw.strip().strip('"')
    try:
        ver = str(json.loads(raw)).strip('"')  # some return a JSON-quoted string
    except Exception:
        pass
    tag = "vft-" + ver
    print(f"{lab}: {tag}" if re.fullmatch(r"vft-\d+\.\d+(\.\d+)?", tag) else f"{lab}: {ver[:30]} (unparsed)")
