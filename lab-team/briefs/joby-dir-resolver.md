# Brief: one canonical Joby-monorepo path resolver (fix itl1 act_update + DRY the scattered heuristics)

## Where to work
- Worktree (cwd): ~/lab-team/worktrees/dev-sandbox
- Branch: feature/joby-dir-resolver (ALREADY created off origin/main @ 332bb3a)
- DO NOT push. Commit in logical steps, message the tester when green, report to Supervisor. Supervisor pushes + opens the PR + does the live itl1/scitl2 verification.

## Root cause
The Joby monorepo is checked out at DIFFERENT locations across lab PCs: some at ~/Joby (single), some at ~/Joby/Joby (double). Several places resolve paths into it with an ad-hoc shell heuristic:
    JOBY_DIR=$([ -d ~/Joby/Joby ] && echo ~/Joby/Joby || echo ~/Joby) && cd $JOBY_DIR/<subpath>
It tests whether the PARENT ~/Joby/Joby merely EXISTS, not whether the target subpath is actually there. On maint-itl1 a STRAY EMPTY ~/Joby/Joby existed, so it picked it and `cd ~/Joby/Joby/Tools/act` FAILED (real monorepo is at ~/Joby). Live error: itl_software_update ACT Update step -> "cd: .../Joby/Joby/Tools/act/: No such file or directory" -> [FAIL]. (The stray dir was deleted on maint-itl1 as an immediate unblock, but the heuristic is still wrong and must be fixed durably.)
Fleet reality (verified): maint-itl1 = single (~/Joby); sim-itl1 + all scitl/critl PCs = double (~/Joby/Joby); mcl = single. itl1 is MIXED (maint single, sim double), so a per-PC, TARGET-aware resolver is required.

## Goal (Layers 2 + 3 + a doc; NOT a fleet .env migration)
ONE canonical resolver that:
1. Honors an optional JOBY_DIR env var override first (if set and it contains the target).
2. Else detects the root by testing which candidate base actually CONTAINS the requested subpath (check the TARGET, not the bare parent) -- candidates in priority order: ~/Joby/Joby then ~/Joby.
3. FAILS LOUD if none contain it: a clear message naming the subpath + bases tried + the fix ("set JOBY_DIR"), not a raw cd error.

Two surfaces, same logic:
- SHELL surface (for SSH'd / subprocess shell commands): joby_cd(subpath) emitting a snippet roughly:
    JOBY_DIR="${JOBY_DIR:-$([ -d ~/Joby/Joby/<subpath> ] && echo ~/Joby/Joby || echo ~/Joby)}"; [ -d "$JOBY_DIR/<subpath>" ] || { echo "Joby monorepo: no <subpath> under ~/Joby/Joby or ~/Joby; set JOBY_DIR" >&2; exit 1; }; cd "$JOBY_DIR/<subpath>"
  Provide joby_cd(subpath) and, if a caller needs JOBY_DIR set without a cd (the ESC fan site builds "$JOBY_DIR/<esc_subpath>" into several commands), a joby_dir_prefix(subpath) form.
- PYTHON surface (for in-process resolution): joby_path(subpath) -> absolute resolved path (honor JOBY_DIR, else first candidate base that contains it), raising a clear error if none.

## Where to put it
New small module joby_paths.py (single responsibility), STDLIB-ONLY so the GUI modules can import it without lab deps. Imported by software_update.py, all_labs_functions.py, eFuseGUI_28V.py, eFuseGUI_60V.py, launcher_qt.py.

## Replace ALL ad-hoc sites (grep-sweep to be sure)
1. software_update.py ~433 act_update -> joby_cd("Tools/act")
2. software_update.py ~1121 turn_low_esc_fans -> uses JOBY_DIR + "$JOBY_DIR/<esc_scripts_subpath>" in fan_cmds; refactor onto the shared resolver (preserve the existing fan behavior).
3. all_labs_functions.py ~161 CMD_ACT_UPGRADE -> joby_cd("Tools/act")
4. eFuseGUI_28V.py ~432-437 + eFuseGUI_60V.py ~1054-1059 candidate-path lists (sv/jnvt/scripts + the podl cmessage_asyncio_scripts utilities) -> joby_path(...). Keep any non-monorepo fallbacks they have.
5. launcher_qt.py ~256/262 hardcoded ~/Joby/Joby/InverterGUIs/ControlGUI + ParameterTool -> joby_path("InverterGUIs/ControlGUI") etc. (this hardcode breaks on single-layout PCs too -- now fixed).
6. glibc_container.py ~60 references $JOBY_DIR in a docstring -> update the doc to reference the resolver; change code only if it actually resolves the path.
7. git grep -nE "Joby/Joby|JOBY_DIR|Tools/act" and fold in anything else that resolves the monorepo (ignore unrelated matches).

## Tests (Layer 3) -- NO lab, temp-dir fixtures -- unit_tests/test_joby_paths.py
- joby_path: single layout; double layout; STRAY EMPTY ~/Joby/Joby present but target only under ~/Joby (the itl1 case); JOBY_DIR override wins; nothing-found -> raises helpful error. Use a temp HOME (monkeypatch expanduser / $HOME) + mkdir fixtures.
- joby_cd: generate the snippet and EXECUTE it under bash against a temp HOME with fixture dirs; assert it cds correctly for single/double/stray-empty/override and exits non-zero with the loud message when the target is absent.
- Wire into run_unit_tests.sh. Run the FULL suite; green except the known headless-tkinter test_software_load_gui_esc error.

## Preflight doctor (lightweight, Layer 3)
Add a modest self-report, e.g. joby_paths.resolve_report() (or a small CLI hook) that prints the resolved monorepo root and whether it came from JOBY_DIR or detection. Keep it small.

## Doc (Layer 4)
In joby_paths.py module docstring (and a short repo README note): the two layouts, that the resolver checks the target subpath not the parent, and that JOBY_DIR is the override contract. Finding WHAT created the stray empty dir is separate infra archaeology -- note it in the PR as a follow-up, do not chase it here.

## Standards (PR #31 bar)
Stdlib-only joby_paths.py; injectable/overridable where it helps tests (optional home/base-list param); fail-loud with problem AND fix; docstrings with the why. Commit in steps (1: joby_paths.py + tests; 2: swap the shell sites; 3: swap the Python/GUI sites). DO NOT push; message the tester when green; report to Supervisor with files changed, test results, anything you were unsure about, and anything you chose NOT to fold in (with why).
