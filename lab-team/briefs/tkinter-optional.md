# Follow-up on branch feature/joby-dir-resolver: make software_load_gui import without tkinter (FOLD INTO PR #33)

## Where
- Worktree: ~/lab-team/worktrees/dev-sandbox, ALREADY on branch feature/joby-dir-resolver (the PR #33 branch). Commit ON TOP of it. Do NOT make a new branch or PR -- this folds into #33. DO NOT push; message the tester when green; report to Supervisor.

## Problem
`import software_load_gui` fails on any machine without tkinter (the headless box / itl_venv), so unit_tests/test_software_load_gui_esc.py ERRORS at import -- the perpetual "known tkinter error" (1 error in every suite run). That test only exercises LOGIC (gui.esc_command_environment, a plain module function ~line 813); it must not need a GUI.

## Fix -- mirror the act_sdk degradation already in this file (~lines 72-74)
In software_load_gui.py:
1. Guard the top-level tkinter imports (~lines 59-60):
       try:
           import tkinter as tk
           from tkinter import ttk, messagebox
           _HAVE_TK = True
       except ImportError:
           tk = ttk = messagebox = None
           _HAVE_TK = False
2. The two module-level GUI classes subclass tk: class Notice(tk.Label) (~1096) and class EngLoadApp(tk.Tk) (~1127). They reference tk at definition time, so guard them (and anything else that touches tk/ttk/messagebox at MODULE or CLASS-DEFINITION time) under `if _HAVE_TK:`.
3. GREP the whole file for module-level (col-0 / class-body) tk/ttk/messagebox usage and ensure NOTHING runs them at import when _HAVE_TK is False. Functions/methods that use them are fine (they only run when the GUI launches, which _bootstrap() already guards). Make sure the __main__ / launch path degrades cleanly (no NameError) when tkinter is absent -- _bootstrap() should exit first with its helpful message.
4. Do NOT change ANY GUI behavior when tkinter IS present -- it must still launch and work exactly as now.

## Make the test RUN (not skip)
- test_software_load_gui_esc.py should now import the module fine without tkinter and its 6 logic tests should RUN and PASS on the box. Goal: suite goes from "138 run, 1 error" to all green with those 6 ESC tests actually executing (they use SimpleNamespace stand-ins, no real Tk object, so they should pass).

## Verify
- ./run_unit_tests.sh: the test_software_load_gui_esc error GONE, its tests passing, whole suite green. Report before/after counts.
- Commit on feature/joby-dir-resolver. Message the tester to confirm the 6 tests now RUN. DO NOT push; report to Supervisor.
