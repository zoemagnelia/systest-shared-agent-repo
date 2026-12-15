---
name: ea-psu-floating-low-is-benign
description: "EA PSU floating low no-load voltage is a fine/recovered state, not a fault — don't use alarming language about it"
metadata:
  node_type: memory
  type: feedback
  originSessionId: b39b65d1-ee33-4a68-af7a-65e7cb171eff
  modified: 2026-11-25T02:19:31.728Z
---

When an EA power supply is off a stuck/held value and floating a low voltage at no-load — green output-enable LED on, webservice reads an erratic ~1–12 V — that is a NORMAL, healthy state, and "recovered is good enough." It is NOT a fault.

Rashad (2026-11-24, b7yd PS4 incident): once PS4 was un-stuck off its held 25 V and floating low, it was fine. Flipping the output-enable off via the GUI Enable Reset / Clear Errors (green→red, →0.000 V) is OPTIONAL cosmetic normalization to match the idle siblings — not a required recovery step.

**Why:** my incident writeup framed the floating-low state as "won't settle / not recovering / needs the reset," which was falsely alarming — Rashad had already told me recovered is good enough. The supply following a re-commanded setpoint and floating low = recovered.

**How to apply:** treat "off the stuck value + floating low at no-load" as recovered; don't call it stuck/dead/unresolved or use dramatic language (keep incident language factual — see [[no-speculative-descriptive-detail]]). The recovery that matters is re-establishing comms (bounce) + re-sending a setpoint *change* so the supply takes the command. To PROVE health on the next occurrence, command the supply while it's floating low and show it follows — don't assume it's broken. See [[psu-portwatch-mapping]].
