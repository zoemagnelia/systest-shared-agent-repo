---
name: s4sysv-block-v5
description: "FEEDBACK/PREFERENCE: block out v5 software (s4tc-v5-*) builds from the S4SYSV analytics dataset — not ready to fold v5 in yet; keep the dataset to v3+v4"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-10-21T04:53:09.121Z
---

**Rashad, 2026-10-20:** block out the **v5** software data from the S4SYSV analytics (dashboard + pipeline) **for now** — he's not ready to fold v5 in yet. The dataset should cover **v3 + v4 only**.

**Why:** v5 (s4tc-v5-b020…b027, ~72 builds in the 30-day store) is new/in-flight; including it skews the coverage/readiness/pass-rate numbers before it's ready to be reported on.

**How to apply:** exclude builds whose `build_tag LIKE 's4tc-v5%'` from ALL s4sysv pipeline computations (`s4sysv-metrics.py` health/readiness, `s4sysv-coverage.py`, `s4sysv-releases.py`, FM export) + regenerate the JSON. Keep it toggleable ("for now"). Dashboard labels must then read **"v3 and v4"**, not v3/v4/v5. The store ([[s4sysv-holistic-status]]) keeps all builds; the exclusion is a filter at metric-compute time. Build-version distribution when set: v3≈2068 / v4≈296 / v5≈72 builds; non-versioned `tc-buildid-*` ≈85. Pipeline owned by [[lab-team-conductors]] Ronaldinho.
