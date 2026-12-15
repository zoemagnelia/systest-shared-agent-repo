# Brief: Converge USID resolution + enrich actDiscover HRR rows with a real USID

## Where to work
- Worktree (your cwd): ~/lab-team/worktrees/dev-sandbox
- Branch: feature/usid-map-hrr-enrichment  (ALREADY created off current origin/main @ 778f1df; it includes PR #31, so esc_env_support.py / esc_load_env.py are present)
- DO NOT PUSH. Commit on this branch, message the tester when green, Supervisor pushes + opens the PR. (The old s13g worktree branch is parked/pushed; leave it.)

## Problem / goal
actDiscover.py reports HRR (High-Res Recorder, e.g. .144.160 / .145.160) rows with a placeholder USID "0000000000000000", even though the HRR discover response carries a real release tag in hrr_device_descriptor.application_version (e.g. "s4tc-v3.08"). GOAL: show the HRR's real USID by resolving that tag -> USID.

We already have TWO tag->USID resolvers, from two sources, and they AGREE (verified live on scitl2: s4tc-v3.08 -> fbb201b08740d933 from BOTH):
1. all_labs_functions.py -- scrapes docs.az.joby.aero/releases/<tag>/index.html: _usids_on_release_page, _tags_for_usid_from_docs, _candidate_tags, _tag_ok, cache _USID_TAG_CACHE/_load_usid_tag_cache/_save_usid_tag_cache, orchestrator resolve_missing_build_tags. Credential-free, best-effort, cached, ambiguity-aware. Used USID->tag (backfill a missing build tag from a ground-truth USID).
2. esc_env_support.py -- build_usid(teamcity, build_tag, build_ref) reads the AUTHORITATIVE USID from the build's TeamCity system_metadata artifact; esc_load_env.usid_from_metadata_archive is the pure parser (fails loud on conflict/missing). Needs TC_AUTH. Used in the ESC load-env pre-flight.

## Part A -- Converge onto one shared module (BEHAVIOR-PRESERVING; this is the higher-risk part)
Create usid_map.py owning the resolution primitives. MOVE, do not rewrite:
- From all_labs_functions.py: _DOCS_RELEASE_URL, _USID_RE, _TAG_RE, _tag_ok, _usids_on_release_page, _tags_for_usid_from_docs, _candidate_tags, _USID_TAG_CACHE, _load_usid_tag_cache, _save_usid_tag_cache. Expose the cross-module ones as public (drop leading underscore); update all_labs_functions.py to import them from usid_map.
- all_labs_functions.resolve_missing_build_tags and _parse_usid STAY in all_labs_functions (fleet-status orchestration) but now call the usid_map primitives. resolve_missing_build_tags / print_lab_status behavior MUST BE UNCHANGED -- keep the diff a pure relocation + import swap.
- Authoritative TeamCity path: KEEP build_usid in esc_env_support.py and usid_from_metadata_archive in esc_load_env.py (do NOT move; keeps requests/act out of the pure layer). usid_map LAZY-imports esc_env_support ONLY inside the function that needs it (breaks import cycle; esc_env_support must not import usid_map at module top).

Add ONE new high-level helper in usid_map:
    def usid_for_tag(tag, *, teamcity=None, use_docs=True, get=None) -> Optional[str]:
        """Best-effort tag -> USID. Authoritative (TeamCity) when a reader is given,
        else the docs release page. Returns None if it cannot resolve. NEVER raises."""
- If teamcity given: try esc_env_support.build_usid(teamcity, tag); on EscLoadEnvError/any exception, fall through.
- Else / after fallthrough, if use_docs: usids = usids_on_release_page(tag); return the single USID iff exactly one (empty or ambiguous -> None).
- Cache results (reuse the usid_tag_cache file; ADD a separate tag->usid section, keyed apart from the existing usid->tag maps so you do not corrupt resolve_missing_build_tags' data).
- NEVER raise -- it is display enrichment.

## Part B -- Enrich actDiscover HRR rows
actDiscover.py HRR branch sets project_name=f"HRR_{app}" and build_num=app_version, but the USID column comes from get_usid(response) -> vehicle_schema -> "0000000000000000".
Add best-effort enrichment that NEVER breaks discovery:
- ONLY for HRR responses whose application_version is an s4tc release tag (match e.g. ^s4tc-v\d). The HRR also runs a vft-bridge app with version like "vft-6.1.0" -- DIFFERENT product line, NO release page -> do NOT resolve it, leave its USID as-is.
- Resolve ONCE PER UNIQUE TAG per run (memoize in a dict; both ground HRRs are usually the same tag -> one lookup).
- Use usid_map.usid_for_tag(tag, teamcity=TeamCityApi(os.getenv("TC_AUTH")) if os.getenv("TC_AUTH") else None). On a maint PC TC_AUTH is in the sourced .env -> authoritative; else docs fallback; else leave the zeros.
- Wrap in try/except with a short network timeout; ANY failure -> keep the existing get_usid value. Discovery must never crash/stall on a USID lookup.
- Overwrite the row's usid cell only when resolution returns non-None.
- EXTRACT the per-HRR enrichment into a module-level function so it is unit-testable without running discover (actDiscover is currently a flat script).

Edge notes (comment in code + mention in your report, do not suppress): after enrichment, HRR rows vote their REAL usid into majority_usid (was 0000...). If an HRR is on a different release than the aircraft LRUs, its row will now correctly show as a USID mismatch (purple). That is intended/more informative.

## Standards (apply PR #31's bar -- you banked these)
- Keep esc_load_env.py pure (stdlib + yaml only). usid_map may use requests but keep the TeamCity import lazy.
- Injectable deps for tests (injectable HTTP get; injectable teamcity). Fail-loud only where correctness matters (authoritative path already does); the display helper returns None.
- Docstrings :param/:return/:raises; comments say WHY.
- Unit tests that run with NO lab / NO TeamCity / NO network (use unit_tests/lab_stubs.py style + mocked get):
  - usid_map: docs HTML -> parse (single / multiple / empty); cache round-trip; usid_for_tag selection (fake teamcity succeeds -> authoritative; teamcity raises -> docs fallback; no teamcity -> docs; ambiguous docs -> None).
  - actDiscover enrichment fn: s4tc tag resolves; vft tag skipped; failure keeps the zero USID; memoized once-per-tag.
  - Put tests in unit_tests/ and wire into run_unit_tests.sh. Run the FULL suite; all green.

## When done
- Commit in logical steps (1: extract usid_map; 2: rewire all_labs_functions; 3: actDiscover enrichment + tests).
- Message the tester (Buffon) to verify on-box (unit suite + a dry reasoning pass; a live scitl2 discover check is Supervisor-gated, not required from you).
- Report back to Supervisor: files changed, test results, design decisions/tradeoffs. DO NOT PUSH.
