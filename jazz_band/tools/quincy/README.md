# Quincy — orchestrator (v1)

Deterministic engine for the jazz_band orchestrator. The Quincy *agent* (Opus)
does the judgment (triage classification, root-cause synthesis); these tools are
the mechanical spine it drives, and the cron tick runs the plumbing.

Store (source of truth): `../../cases/` — one `CASE-YYYYMMDD-<SLUG>.json` per case,
`index.json` (registry + `source_index`), `_sources.json` (watermarks), `board.json`
(generated view).

## Modules
- `config.py`    paths, roster, lifecycle constants
- `casestore.py` schema, validation, event-date IDs, atomic writes, index
- `routing.py`   subsystem/signal -> SME ownership map
- `dispatch.py`  relay packet, agent-deck send/collect, tasks DAG (build-on-confirmed-only)
- `events.py`    Polarion/Jira ingest + watermarking (cold-start-from-now, idempotent)
- `mcp_client.py` minimal MCP-over-HTTP client for the Joby gateway (token read from
  `../../roles/polarion_expert/.mcp.json` at call time — never hardcoded)
- `approval.py`  pending/approvals, anti-self-approval guard, memory promotion
- `board.py`     render the registry into a status view
- `runner.py`    one tick: ingest -> dispatch -> apply approvals -> board

## CLI (safe by default)
    python3 quincy.py init
    python3 quincy.py new --title ... [--subsystem ... --occurred-start ISO]
    python3 quincy.py route <id> [--apply]
    python3 quincy.py task-add <id> --sme <role> --ask "..." [--depends-on F1]
    python3 quincy.py dispatch <id>            # DRY-RUN; add --live to send
    python3 quincy.py events [--source polarion] # DRY-RUN; add --live to write
    python3 quincy.py request-approval <id>
    python3 quincy.py approve|reject|revise <id> [--pending P1] [--note ...]
    python3 quincy.py apply-approvals <id> [--no-memwrite]
    python3 quincy.py board
    python3 quincy.py run                        # SAFE dry tick; --live = full autonomous tick

`run` is harmless without `--live` (events + dispatch dry, no memory writes).

## Approving (the signal)
Zoe signs off either on the host:
    python3 quincy.py approve <case-id> --note "..."
or by telling Claude in chat, which runs the same command on her explicit
instruction. `apply-approvals` (and the live tick) then promotes + closes.
Guard: Quincy refuses any approval whose OS user is not `zoe.magnelia`.

## Enabling the cron (NOT done yet — only when Zoe says so)
Wrapper: `quincy_tick.sh` (runs `quincy.py run --live`). To enable, add to
`crontab -e` (every 15 min):

    */15 * * * * /home/zoe.magnelia/jazz_band/tools/quincy/quincy_tick.sh

Before enabling: fill in `ROLE_TO_DECK` for any SME you want dispatched.

## Event sources
- **Polarion — WIRED** via the MCP gateway (`mcp_client.py`). Pulls work items of
  types `POLARION_EVENT_TYPES` (config.py: testrun / defect / incidentreport,
  tunable) updated since the cursor, project `POLARION_PROJECT`. Verified read-only
  against the live gateway.
- **Jira — ON-DEMAND (on-prem PAT), not autonomous**: scoped to the 3 ITL/IFPCS
  epics via `config.JIRA_SCOPE_JQL` = `"Epic Link" in (CST-16275, CST-24224,
  IFPCS-1784)`, ALL child types. Zoe's rule: the cron NEVER auto-opens Jira cases
  (`JIRA_AUTOINGEST=False` -> run_all skips jira). Quincy acts only when asked:
  `quincy.py jira-scan [--since-days N]` lists in-scope tickets (read-only, opens
  nothing) and `quincy.py jira-open <KEY>` opens+routes a case for one named ticket
  (dispatch still needs tasks added). Auth = on-prem Jira DC via PAT (jira_client.py,
  read-only /rest/api/2/search; same method as Stan). ITL asset AIR-6678 is Insight
  inventory (Stan's domain), NOT an event source.

A first `run --live` cold-starts each source (sets the cursor to now, ingests
nothing historical); subsequent ticks ingest what changed.
