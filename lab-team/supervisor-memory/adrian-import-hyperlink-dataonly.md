---
name: adrian-import-hyperlink-dataonly
description: "adrian_import.py must load Adrián's xlsx with data_only=True — his newer build tabs wrap result cells in =HYPERLINK() formulas, which parse as failures otherwise"
metadata:
  node_type: memory
  type: reference
  originSessionId: 0fb767e4-d5e8-423b-9495-cf33ddbb7c20
  modified: 2026-10-28T18:13:21.946Z
---

**Gotcha (2026-10-28):** Adrián's Feature-File-Testing sheets now put result cells as **Excel `=HYPERLINK("…teamcity build…","Passes")` formulas** on his newer build tabs (first seen SCITL2 tab `s4tc-v3-b297`). `adrian_import.py`'s `read_sheet()` reads the FIRST tab (latest build); openpyxl `read_only=True` returns the **raw formula string**, so `categorize()` (anything not "Passes"/"handling limit" → `real_fail`) counted every hyperlinked "Passes" as a failure → SCITL2 showed **34% instead of the real ~97%** (129 fake real_fail, 0 handling).

**Fix:** load with `data_only=True` as well — `openpyxl.load_workbook(path, read_only=True, data_only=True)` (adrian_import.py:68). That returns the cached DISPLAYED value ("Passes"), which Excel/SharePoint always caches, so it's safe. Verified: SCITL2 → 190 pass / 97%, CRITL b289 unchanged at 94% (its cells are plain text, data_only is a no-op there). Patched the LIVE box copy; **Ronaldinho owns the s4sysv pipeline** ([[s4sysv-classification-readiness]]) so his worktree/repo copy of adrian_import.py needs the same one-liner or a regen from his branch reintroduces the bug.

Also note: the importer tracks the **first tab = latest build**, so when Adrián adds a new build tab the dashboard's SCITL2 number jumps to that fresh build (expected). This surfaced via the 11:06 Chrome auto-pull ([[s4sysv-dashboard-dm-shipped]]) — the daily pull working is what exposed the new-tab parse break.
