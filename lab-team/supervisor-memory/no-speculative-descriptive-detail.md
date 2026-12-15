---
name: no-speculative-descriptive-detail
description: "FEEDBACK: don't add descriptive/explanatory detail you can't verify — especially on the dashboard; state only known facts, keep it minimal; NO exaggeration or embellishment for narrative effect"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 45729aa1-6dfb-4168-baf2-73ac2022319e
  modified: 2026-09-25T08:48:52.757Z
---

When editing the lab-team dashboard (or writing anywhere for Rashad), **do not invent explanatory/descriptive detail to fill a gap**. If a fact changes and I'm unsure of the replacement, remove the claim rather than substitute a plausible-sounding one.

**Why:** Twice in one session I replaced a corrected fact with a wrong elaboration — when told itl1 is no longer generator-powered, I labeled it "the real-hardware lab (LRUs, VeriStand PC)." That's a misnomer: **all** the labs have real hardware. Rashad's actual model: itl1 has the MOST hardware; scitl1/scitl2/critl are practically identical with less; mcl is a unique single-PC case. He said I don't need to explain these nuances on the dashboard — and to "stop adding random extra info that is incorrect like that."

**Why (2), 2026-09-25 — the same instinct as EXAGGERATION.** Writing a Mission Log entry for the ITL flight-events fix, I wrote "Months later, Noah went to the ITL" when the snapshot dates plainly showed **~2 days** (parked ~09-16 → his switch change in the 09-18 04:30 snapshot). Rashad: "why do you feel the need to exaggerate like that? don't do that." I did it because "months later" made it read like a better **story** — a long-suffering case finally cracked. That's the tell: reaching for a dramatic beat over the plain fact. In a factual record it trades accuracy for drama and makes every other claim less trustworthy. **The facts carry the story on their own — don't inflate timeframes, stakes, or difficulty for narrative effect.** If I know the real number/date, state it; if I don't, omit the qualifier entirely (don't reach for "months"/"finally"/"long-suffering"/"at last").

**How to apply:** prefer the minimal accurate label (e.g. just `itl1 · sim+maint`, like its peers) over an embellished one. Only state a distinguishing detail if I've verified it AND it earns its place. When a caveat's rationale disappears (e.g. itl1's generator/off-overnight basis), delete the whole caveat, don't reword it. See [[lab-automation-fleet]] for the current fleet facts and [[dashboard-check-with-curl]]. Related standing feedback: [[use-dev-tester-for-build-work]].
