# Automation Analysis Pipeline — how a lab test becomes an honest dashboard number

**One line:** the whole path, in plain words, from a test running in a lab overnight to a number you can trust on a dashboard. Six steps, and one shared "gradebook" table (`s4sysv_build_verdicts`) that every surface reads — so no two views can disagree.

## The six steps

1. **The labs run the tests, overnight and all day.** Automated suites run on the test labs (CRITL, SCITL1, SCITL2). Each run takes the aircraft software, **injects a fault** — loss of GPS, a bad sensor, a power cut — and checks the software notices and handles it. One run of one test on one lab is a **build**. *(Plainly: a robot runs the safety tests every night so people don't have to.)*

2. **The box collects every result.** A service on the lab-team box pulls every run's pass/fail detail out of TeamCity into a local database — which tests ran, on which lab, with which software version, and what passed or failed. *(Plainly: scattered results get gathered into one place.)*

3. **Every check gets sorted into what it really is.** A test has many small checks inside it. Each is labeled: the **real safety check** (what the test exists to verify), a **setup step** (ready the sim, take off), the **fault-injection step**, something **not yet sorted**, or a **known-broken harness check**. This is the step that separates "the feature broke" from "the lab wasn't set up right." *(Why it matters: a failed setup step is a lab problem, not a software problem. Sorting the checks is what lets us ignore the noise.)*

4. **Each run gets a verdict.** Using those labels, every run is judged: did the **real safety check actually run**, and did it **pass cleanly**? If the run died during setup before reaching the safety check, it's set aside as "couldn't tell" — not counted as a pass or a fail. Per feature we also track: has it **ever** passed cleanly — Ready, Failing, or Never ran? *(Stored as one row per run in the `s4sysv_build_verdicts` table — the "gradebook." Every surface below reads the same gradebook, so the numbers always agree.)*

5. **The verdicts roll up into headline numbers.** The per-run verdicts are totaled: how many clean last night, the rate per lab, the trend over time, which features are ready, and how much of the test catalogue even ran (coverage). *(Plainly: thousands of individual results become a handful of numbers a person can read.)*

6. **You see it everywhere — the same numbers.** Those numbers show up on the internal dashboard, a morning Slack note, the nightly report, an explorable database, the Databricks tables, and (soon) the team-facing HUM dashboard. Because they all read the one gradebook, no two of them can disagree. *(Plainly: one source of truth, shown in whatever place suits the reader.)*

## The one idea worth holding onto

A test run has lots of little checks, and most of them are just **setup**. If you count every check equally, almost everything "passes" — a reassuring number that hides real breakage. So we **don't** headline the raw pass rate. We headline only whether the **actual safety checks** ran and passed.

| Counting every check (misleading) | Only the safety checks (honest) |
|---|---|
| **96%** — inflated by setup steps passing | **68%** — `critical-scenarios-clean`, the real number |

Same data, same night. The whole pipeline exists to show the honest number instead of the flattering one.

## The words, briefly

| Term | Meaning |
|---|---|
| **Test** | One scenario file — one feature under test, e.g. "loss of GPS." |
| **Build** | One run of that test on one lab on one night. Fails if any check inside fails. |
| **Scenario** | One check inside a test. (TeamCity calls these "tests"; we call them scenarios.) |
| **Scenario-run** | One check running once. A raw count of attempts — a volume number. |
| **Critical-scenarios-clean** | The real safety checks ran and passed. The honest headline. |
| **Ready / Failing / Never ran** | Per feature: has it ever passed / runs but never passes / never got far enough to tell. |

## Where you can see it

| Surface | What it is | For |
|---|---|---|
| **Internal dashboard** `:2900` → S4SYSV tab | Full engineering view: funnel, per-lab, readiness, coverage, failure modes. | engineers |
| **Morning Slack note** | Short daily summary of last night, posted automatically. | everyone |
| **Nightly report** | Written narrative of the night — what broke, what's noise, what to look at. | engineers |
| **Explorable database** `:2901` Datasette | Slice every run by software version, lab, subsystem, speed, or write your own query. | engineers |
| **Databricks** `main.system_test` | Raw tables plus `s4sysv_build_verdicts`, the shared gradebook. Listed on the dashboard's Databricks tab. | engineers |
| **HUM dashboard** | Team-facing "Automation" page (in progress) — the polished view, reading the same Databricks gradebook. | everyone |

## Where it lives

- **Producer:** `s4sysv-metrics.py` ingests TeamCity → the local store and emits `s4sysv-rollup.json` (the rolled-up headline numbers).
- **Gradebook writer:** `s4sysv_build_verdicts.py` publishes one row per build to `main.system_test.s4sysv_build_verdicts` (full reload of the store window each run).
- **Single codepath:** both the rollup and the gradebook call the same `run_verdicts()` helper in `s4sysv-metrics.py`, so "per-build verdict → rolled-up number" is literally one implementation — they cannot drift.
- **Schedule:** `s4sysv-pipeline.sh` runs on the box ~3×/day (and after each SaaS batch): metrics → classify → coverage → releases → Databricks sync → verdicts writer → Datasette restart.
- **Classification model:** scenario classes (critical / scaffolding / trigger / review / excluded) and the Ready/Failing/Never-ran readiness tiers live in `s4sysv-metrics.py` + the class config.

Kata: `jqs1` (holistic S4SYSV status), `c8js` / `s4sysv_build_verdicts` (the gradebook + HUM Automation page).
