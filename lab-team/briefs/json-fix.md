# Follow-up (same branch feature/usid-map-hrr-enrichment): fix actDiscover --json

## The bug (pre-existing, on main)
actDiscover.py rebinds the module-global `print` to a no-op when `--json` is passed:
    SUPPRESS_OUTPUT = '--json' in sys.argv
    if SUPPRESS_OUTPUT:
        def silent_print(*a, **k): pass
        print = silent_print
Then at the end `emit_json_and_exit()` calls `print(json.dumps(...))` -- which is now the no-op.
Result: `actDiscover --json` emits NOTHING. Any consumer (dashboard, automation) gets empty output.

## Fix
- Make `--json` actually emit the JSON on stdout, while STILL suppressing the normal human-readable table/progress output under `--json`.
- Suggested approach: have `emit_json_and_exit()` write the JSON via `sys.stdout.write(...)` (or keep a saved reference to the real builtin print before the rebind) so the suppression of the table does not also swallow the JSON. Pick whichever is cleanest; keep the human table suppressed for --json.

## Tests
- Add a unit test asserting `actDiscover --json` emits non-empty, valid JSON (parse it) and that it still does NOT print the human table under --json.
- Re-run the full unit suite; everything green except the known tkinter env error (test_software_load_gui_esc) which also fails on main.

## When done
- Commit as its own step on this branch. Message the tester to re-verify. DO NOT push. Report back to Supervisor.
