---
name: usid-unknown-ok-for-tc-buildid
description: "REFERENCE — a tc-buildid-* loaded build legitimately has an unknown USID; it's expected, not an anomaly to flag"
metadata:
  node_type: memory
  type: reference
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-06T11:58:28.282Z
---

When a lab's **loaded SW is a raw `tc-buildid-*` tag** (a bare TeamCity build id) rather than a semantic `s4tc-*` release tag, an **`unknown` USID is EXPECTED and fine** — do NOT surface it as "worth a look," an anomaly, or a top issue.

Rashad's direct word (2026-10-06): "that type of build, tc-buildid-xxxx, it's fine if there is an unknown USID."

Mechanism (confirmed by Buffon in `6jc8`): mcl's `~/Documents/lab_config_reports/usid_log.yaml` holds only the all-zero placeholder `0000000000000000`; `_parse_usid` in `all_labs_functions.py` **skips the all-zero placeholder by design**, so `unknown` is the *correct* read of the data, not a failure. (Minor pre-existing wart: `lab_status` prints `[OK] unknown`, where OK just means the read succeeded — the wording reads as if something's wrong. Cosmetic, not a bug.)

This bit the dashboard once: mcl's Top Issue carried "USID reads unknown/all-zero — worth a look," which is noise. See [[reports-dont-carry-resolved-items]].

**Also normal for mcl: being OFF / unreachable / none-running.** mcl (10.14.45.13) is a single no-redundancy PC that **sometimes powers off completely** (Rashad, 2026-10-06), so an unreachable/OFF state is expected, not an incident. On that basis `pc4w` (the 2026-10-02 "mcl unreachable 3.5h+" post-mortem) was **closed** — the "unreachable" was just the PC powered off; it since recovered. Do NOT flag mcl OFF/unreachable (or its unknown USID) as an issue — mcl's clean Top Issue is `-`. Related: [[kata-issue-tracker]], [[lab-automation-fleet]].
