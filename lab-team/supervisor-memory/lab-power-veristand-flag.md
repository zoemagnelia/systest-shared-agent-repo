---
name: lab-power-veristand-flag
description: REFERENCE — VeriStand undeployed = stale /webservice/data readings; dashboard lab-power now carries a deployed/undeployed flag
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-10T05:32:16.660Z
---

**VeriStand gotcha:** when a lab's VeriStand real-time model is **undeployed** (`"Deployed":"false"`), the `http://<VERISTAND_IP>/webservice/data` endpoint does NOT go dark or zero out — it keeps returning the **last channel values from when it was last deployed**, with the **`Time Stamp` frozen** at that last update. So you get plausible voltages (e.g. itl1 650.3V) that are actually a stale snapshot. The tells: `Deployed:false` + a stale `Time Stamp`. Observed 2026-10-09: itl1 powered off at 17:35 PDT but `/webservice/data` still served 650V with ts=20:00:43Z (13:00 PDT) — the dashboard had been showing it as "ON 650.3V".

**Fix shipped (2026-10-09):** `~/lab-team/lab-power.py` now captures `row["deployed"]` (bool) and `row["vs_ts"]` (the VeriStand `Time Stamp`) into `webroot/lab-power.json`. The dashboard (`index.html`) flags it in two places — the **schedule cards** (⚡ badge) and the **Lab power row**. CRITICAL (Rashad 2026-10-09): when `deployed===false` the voltage is **HIDDEN**, showing only an amber "undeployed" (`cardpwr stale` / `.pwr.stale`) with a tooltip. Do NOT show the stale last-known voltage when undeployed — a stale "650.3V" reads like live HV and causes panic. Voltage (⚡ NNNv / ON NNNv) renders only when `deployed===true`. `max_v`/`deployed` still kept in the JSON for reference. Backups: `*.bak-vsflag*`.

**Use `deployed`, not the timestamp, as the staleness signal:** timestamps are unreliable per-lab — critl reports `deployed:true` with a months-old `Time Stamp` (Aug 25), and scitl1's VeriStand JSON omits `Time Stamp` entirely (vs_ts=None). `Deployed` is the robust field. See [[dashboard-check-with-curl]], [[reports-dont-carry-resolved-items]].
