# How to set up your own team of Claude agents

*A reusable blueprint, based on how the lab-team is built. You do **not** need to work in the lab — the pattern maps to any team of roles (support, data, ops, docs, release, on-call…). Swap the lab-specific pieces for your own domain.*

---

## 1. The core idea

One human talks to **one Supervisor** (Claude, in the Claude Code tab). The Supervisor doesn't do all the work itself — it **routes** work to a team of specialized agents, **gates** what they produce, and **aggregates** the results back to you.

```
                you (human)
                    │  chat
                    ▼
     ┌────────────────────────┐
     │       SUPERVISOR       │
     │  (Claude, in the Code  │
     │  tab you are in now)   │
     └────────────┬───────────┘
                  │  routes · gates · aggregates
                  │  agent-deck: spawn · message · read
                  ▼
     ┌──────────────────────────────────────────────────┐
     │  agent A    agent B    agent C    agent D    …   │
     │  (a role)   (a role)   (conductor)(conductor)    │
     └──────────────────────────────────────────────────┘
                  ▲  results flow back up; the Supervisor
                     gates them and reports to you
```

Two things make this work in practice:
1. **agent-deck** — a small orchestrator that runs each agent as its own `claude` session in a tmux pane, on a persistent box.
2. **A shared filesystem + a few conventions** — every agent has a written **role**, its own **memory** and **policy**, a shared **blackboard**, a shared **issue tracker**, and a **guardrail** layer. That's the whole trick.

---

## 2. What you need first

- **A persistent machine** ("the box") the agents live on — a dev box, a VM, anything that stays on. All agents run there; they reach whatever they operate (repos, APIs, hosts) from there.
- **Claude Code** installed on the box (`claude`).
- **agent-deck** installed on the box (a tmux TUI that manages Claude sessions). `agent-deck --version` → e.g. `v1.16.16`.
- **tmux** (agent-deck runs each agent in a tmux pane).
- A **git repo / directory** for the team's shared files (here: `~/lab-team/`).
- **Kata** (optional but recommended) — the shared issue tracker the agents read and write (see §7). `kata --version` → e.g. `v0.18.0`.

### Install commands

Run these on the box. The two core tools:

```bash
# Claude Code
curl -fsSL https://claude.ai/install.sh | bash

# agent-deck (the orchestrator)
curl -fsSL https://raw.githubusercontent.com/asheshgoplani/agent-deck/main/install.sh | bash
```

**Kata** (the tracker) is a standalone Go binary — drop it on your `PATH` (e.g. `~/.local/bin/kata`, `chmod +x`), then it self-updates with `kata update`. It's the one piece here without a public one-line installer; get the binary from wherever your team distributes it. You can skip Kata and use plain files for the tracker — it just makes the ledger nicer and gives agents an MCP interface to it (see §7).

> **A note on `curl … | bash`:** these pipe a remote script straight into your shell — convenient, but you're trusting the source at run time. The two above are the tools' own official installers; if you'd rather inspect first, download the script, read it, then run it. `tmux` should come from your OS package manager (`apt install tmux`, etc.), not a piped script.

**Not needed for this architecture** (they may appear in a setup walkthrough but aren't part of the pattern): `oh-my-posh` (`omp.sh` — a shell-prompt theme, cosmetic) and `pi.dev`. One worth knowing about is **opencode** (`opencode.ai`) — an *alternative* agent runtime; agent-deck isn't Claude-only and can drive other CLIs, so if a teammate should run a different model/tool, that's the hook. For a Claude-only team you don't need it.

---

## 3. The account & token model — **this is the important part**

**Every agent uses *your own* Claude allowance and nothing else.** There are no separate accounts, no API keys, no external billing surprises. Here's exactly why:

- You log into Claude Code **once**, as yourself, on the box. That stores an **OAuth credential for your Claude subscription** at `~/.claude/.credentials.json` (the auth type is `claudeAiOauth` — your claude.ai subscription, *not* an Anthropic API key).
- agent-deck launches every agent as a plain `claude` process that **shares that same `~/.claude` config directory**. Concretely, each session is started like:
  ```
  claude --resume <session-id> --permission-mode auto \
         --name <role-name> --append-system-prompt-file <identity.md>
  ```
  and agent-deck points every session at the same resolved config dir (`AGENTDECK_RESOLVED_CONFIG_DIR=~/.claude`).
- Because they all read the same `~/.claude`, **they all authenticate as you** and draw on **your subscription's usage allowance**. No per-agent login, no API key env var, no service account.

**What this means for you:**
- ✅ One subscription covers the whole team; usage is *your* usage.
- ✅ Nothing is billed to an API account you didn't set up.
- ⚠️ The flip side: a busy team spends *your* allowance faster — conductors on a schedule and a chatty Supervisor add up. Keep the roster lean, run conductors on sensible cadences, and don't leave pollers running you don't need. (agent-deck keeps `cost-events`/usage locally so you can see where it goes.)

> If you ever *did* want an agent on a different account/allowance, you'd give it its own config dir with its own login — but the default, and the thing that keeps this simple and predictable, is **one shared `~/.claude` = one allowance = yours.**

---

## 4. Two kinds of agents

| | **On-demand session** | **Conductor** |
|---|---|---|
| When it runs | You (the Supervisor) spawn/message it when there's work | On a **schedule** (cron), plus you can message it any time |
| Good for | building, testing, one-off ops, coaching | recurring monitoring, reports, situational awareness |
| Example roles | developer, tester, operator, coach | project-manager, git-auditor, CI-monitor |
| Lives in | an agent-deck session | `~/.local/share/agent-deck/conductor/<name>/` + cron |

You'll usually have a few of each. Start with **one Supervisor + one or two on-demand agents**, then add conductors once you know what you want watched continuously.

**Naming:** give agents human names so you can talk about them naturally ("ask the tester to verify"). The lab-team uses footballer names (Xavi = supervisor, Buffon = tester, …) — pick any consistent scheme; the *role* is what matters, the name is just a handle.

---

## 5. Spawn an agent

```bash
# an on-demand session running claude, in a team group
agent-deck add -c claude -g <team-name>
# then name it / assign its role via its identity + role file (below)
```

Key `agent-deck` commands you'll use constantly (from the Supervisor):
- `agent-deck list` — see every session, its status (◐ waiting = idle after a run).
- `agent-deck session send <id> --message-file <f>` — hand an agent a task (use a file for anything multi-line; avoids shell-quoting pain).
- `agent-deck session output <id> -q` / `tmux capture-pane -t <tmux> -p` — read what an agent did.
- `agent-deck session set <id> auto-mode true` — let an agent act without a human clicking "approve" on every step (see guardrails — auto-mode is safe *because* of the write-gate).
- `agent-deck session restart --force <id>` — restart a stuck session.

> Gotcha worth knowing: a **fresh** Claude session may prompt "New MCP server found" on first boot and sit waiting — approve it once ("use this and all future") so the agent can proceed unattended.

---

## 6. Give each agent an identity (4 files)

An agent is just Claude + a written identity. Four pieces, per agent:

1. **Role** (`~/<team>/roles/<role>.md`) — one page: what this agent owns, its scope, how it reports. This is the job description.
2. **CLAUDE.md** (in the agent's working dir) — project/working context it reads every task (where things live, conventions, how to run tools).
3. **MEMORY** (`memory/<role>.md`, or the agent's own `MEMORY.md`) — durable facts it accumulates. The agent **appends its own learnings**; *you don't hand-edit an agent's memory* — message it to self-record instead (agents flag out-of-band edits as tampering).
4. **POLICY.md** (for conductors especially) — hard guardrails: what it may and may not do, even if asked. Example rule from the CI-monitor's POLICY:
   > *"READ-ONLY on the CI REST API. Only HTTP GET. Never trigger, cancel, or delete a build… If asked to change state, STOP and escalate."*
   Policies can also carry **scoped execution grants** — e.g. "you MAY start/stop the build agent, but ONLY via this exact one-shot command shape, nothing else."

Keep these short and blunt. They're the agent's spine.

---

## 7. How the agents coordinate (3 layers)

1. **Blackboard (primary, async):** a shared `state/` directory of markdown files, one per agent, each writes its current status every run and reads peers' files before acting. This is how the team stays coherent without everyone talking at once. Example:
   | File | Owner | Contents |
   |---|---|---|
   | `git-fleet.md` | git-auditor | branch/dirty state + cleanup recs |
   | `lab-activity.md` | project-manager | live activity, busy/idle per resource |

   The **cross-domain guard** is the whole point: before the git-auditor touches a resource, it checks the project-manager's `lab-activity.md` and won't touch anything marked **busy**. That one rule prevents agents stepping on each other.

2. **Direct message (urgent):** `agent-deck session send <name> "..."` — agents can message each other (and you message them). Used when something can't wait for the next blackboard cycle.

3. **Shared issue tracker (durable):** a local-first issue ledger (the lab-team uses **Kata**) that **both humans and agents** write to. Wire it to each agent via MCP so the agent files/reads tickets *as itself*:
   ```json
   { "mcpServers": { "kata-<agent>": {
       "type": "stdio",
       "command": "~/.local/bin/kata",
       "args": ["mcp","serve","--projects","<team>","--as","<AgentName>"] } } }
   ```
   Now an agent can `kata create/comment/close` and its actions are attributed to it. This is the team's long-term memory of *work*, separate from each agent's private memory.

---

## 8. Guardrails — why you can let agents run on auto

Letting agents act unattended is only safe with a guardrail layer. Three layers, stacked:

1. **The write-gate (global).** Auto-mode has a **soft-deny on state-changing actions** ("Remote Shell Writes", "Sensitive Remote Exec", etc.). By default an agent in auto-mode can read freely but is **blocked from mutating** anything outside its sandbox.
2. **Scoped allow rules (global, opt-in).** In `~/.claude/settings.json → autoMode.allow`, you add **tightly-worded, natural-language rules** that carve out *exactly* the state-changing commands the team is permitted, and nothing more. Each rule names the precise command shape and explicitly lists what it does **not** permit. Example shape: *"a one-shot ssh to <host> whose payload is exactly ONE `sudo systemctl <verb> teamcity-agent.service`, no chaining, no other unit, no other sudo."* These are box-wide.
3. **Per-agent POLICY (local).** Each agent's `POLICY.md` scopes the global allows down to *that* agent's lane. The global allow says "this command is possible for the team"; the agent's POLICY says "and *I* am the one who does it." Other agents, by their own policies, won't.

**The Supervisor is the final gate.** By default every agent is *read-and-recommend*: it proposes (a diff, a plan, a ticket), and the **Supervisor reviews and executes/commits** the mutating step — or escalates to you. Mutations that touch anything irreversible or outward-facing wait for a human yes. This is what makes a fast, autonomous team also a *safe* one.

---

## 9. Conductor anatomy (for the scheduled ones)

A conductor is an on-demand agent plus a cron loop. Its directory holds:
- `CLAUDE.md`, `POLICY.md`, `.mcp.json` — its identity + tracker wiring (as above).
- `run-*.sh` — the **dispatch** scripts cron fires; each sources creds, gathers fresh data, and hands the agent a prompt for its cycle.
- `gather-*.py/.sh` — read-only data collectors that build the inputs (JSON/markdown) the agent and any dashboard consume.
- `reports/` — dated outputs each cycle.

Cron entries use `flock` so cycles don't overlap, e.g.:
```cron
0 2,6 * * *  /usr/bin/flock -n -o /tmp/<name>.lock  <dir>/run-cycle.sh  >> <log> 2>&1
```
*(Use `flock -o` so the lock fd isn't inherited by the long-lived agent session — otherwise a restart under the lock can deadlock every later run.)*

A small hourly **auto-sync** rsyncs each conductor's scripts + reports into the team git repo and commits on change, so the whole team config is version-controlled.

---

## 10. The Supervisor's job (you, in Claude Code)

The Supervisor is the one agent you talk to directly. Its standing instructions:
- **Route** implementation to the builder, verification to the tester, git ops to the git-auditor, etc. — don't do specialist work solo.
- **Gate** — review what agents produce; commit/push on their behalf (agents are write-gated); hold irreversible/outward-facing actions for human approval.
- **Aggregate** — pull the meaningful conclusion back to the human, not the raw file dumps.
- **Own the guardrails** — add/adjust the `autoMode.allow` rules and announce guardrail changes; never hand-edit an agent's own files.

---

## 11. Make it your own (non-lab example)

The lab-team happens to manage test labs, but nothing about the pattern is lab-specific. To adapt it, just re-cast the roles. E.g. a **content/marketing ops team**:

| lab-team role | your team's equivalent |
|---|---|
| Supervisor | Supervisor (you, in Claude Code) |
| developer / tester | draft-writer / editor-reviewer |
| CI-monitor (conductor) | analytics-monitor (daily metrics report, conductor) |
| project-manager (conductor) | campaign-tracker (status blackboard, conductor) |
| git-auditor | asset/repo hygiene |

Keep the machinery identical — one shared `~/.claude` (your allowance), agent-deck sessions, `roles/` + `POLICY.md` + `state/` blackboard + Kata tracker + the write-gate — and only change *what the roles do*.

---

## 12. Minimal starting recipe

1. Stand up the box, install `claude` + `agent-deck` + `tmux`, and **log into Claude once** (this establishes the shared allowance).
2. Make a team dir: `roles/`, `state/`, `memory/`, a git repo.
3. Spawn **one on-demand agent** (`agent-deck add -c claude -g myteam`), write its `roles/<role>.md` + `POLICY.md`, approve its MCP prompt once, set auto-mode on.
4. Give it a task from the Supervisor (`session send --message-file`), let it work, **you gate the result**.
5. Add a shared tracker (Kata + MCP) so work is durable.
6. Once a job is clearly *recurring*, promote it to a **conductor** (add a `run-*.sh` + a `flock`'d cron line).
7. Add the write-gate allow rules only as you hit specific state-changing needs — narrow, explicit, one command shape at a time.

Start with two agents. Grow the roster only when a real, recurring need appears — every agent you add spends your allowance and your attention.

---

*This guide describes a working setup; adapt the specifics (paths, tracker, host access) to your own environment.*
