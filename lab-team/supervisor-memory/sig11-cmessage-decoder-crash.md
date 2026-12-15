---
name: sig11-cmessage-decoder-crash
description: "Signal 11" = cmessage_decoder SIGSEGV on SCITL2 decoding fault-state BIT Reports; known since Aug 2026, scored as Passes not failures, our TOOL_CRASH mode tracks it
metadata:
  type: project
---

**"Signal 11" on SCITL2 automation = a SIGSEGV in `libcmessage_decoder.so.2.1.10`** (`uiSerializeBuiltInTestReportMessageToStruct`), caught by the lib's own `handleSignal` (no coredump), only in the TeamCity BUILD LOG — not in testOccurrences/junit, so our ingest + Adrián's sheet both miss it.

**Root cause / pattern (verified Nov 2026):** 100% of crashes decode a **Built-In-Test (BIT) Report** message. Not the fault type — nearly every test is FMET (fault-injection + CBIT), so FMET is NOT the discriminator. The crash fires when a scenario **latches a real fault** → an LRU emits a **fault-state BIT report** whose payload trips an over-read in the decode path. Nominal BIT reports (decoded constantly) are fine. Data-dependent, so the crashing set SHIFTS over time.

**NOT new / NOT a v3.13 regression.** Adrián's team tracked it since **Aug 2026** in a dedicated **`Signal_11` tab** inside `SCITL2 Feature File Testing.xlsx` (13 distinct critical Test_IDs, 19 occurrences, Aug 1-7; tab then frozen). The **CRITL** sheet has NO Signal_11 tab — critl doesn't exhibit it (cross-lab contrast; device inventories identical, so it's runtime data not HW/schema). Aug crash set vs my Oct scan set (16 scenarios) overlap = **only 8661** → confirms data-dependence.

**Glossary-correct framing (count CRITICAL scenarios, per [[hum-automation-page]] glossary):** every crasher is `Type=Safety Test Case` = **critical** class. A sig11 crash interrupts the safety check → should be **inconclusive ("couldn't tell")**, but the sheet scores the crash-hit critical scenarios mostly **"Passes"** (a few "Infra Failure"). So sig11 **INFLATES critical-scenarios-clean** and hides in Infra-Failure — it is NEVER a "test failure", which is why it's absent from Melissa's test-failure tallies. ~28 distinct critical safety scenarios hit at least once (Aug ∪ Oct, both partial samples).

**Adrián's sheet** = `~/lab-team/adrian-sheets/{SCITL2,CRITL} Feature File Testing.xlsx`, pulled daily 11am (Chrome scheduled task; rclone blocked, Kata hkay). Load with `data_only=True` ([[adrian-import-hyperlink-dataonly]]). Per-feature cols: Low/Mid/High_speed = Passes/Infra Failure/blank.

**Our fix:** `TOOL_CRASH` failure mode (Ronaldinho, PR #6 on rashad-joby/lab-team, merged + deployed live to ~/lab-team 2026-11-10) — ingest.py downloads logs for failed scitl2 builds, detects "Caught signal 11" + the decoder frame, attributes per `[run_NNN - s4sysv_XXXX]`, stamps a distinct TOOL_CRASH signature → dashboard failure-modes tab. Resumes the continuous tracking the sheet's Signal_11 tab dropped in August. Can tighten the detector to key specifically on `uiSerializeBuiltInTestReportMessageToStruct`. See [[s4sysv-holistic-status]], [[s4sysv-classification-readiness]].
