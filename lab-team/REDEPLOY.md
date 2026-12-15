# lab-team — redeploy runbook

How to rebuild the **lab-team** agent-orchestration stack on new hardware if the dev box is moved or
reimaged. The box today is hostname `systest-dev01`, user `rashad.ajward`, current address
**`10.1.141.147`** (enp4s0f1). Destination address **TBD** — update the `systest-dev01` ssh alias
on the client side once known.

Repo: **https://github.com/rashad-joby/lab-team** (private). A nightly cron (`backup-to-github.sh`,
05:00) keeps it current; run it once more right before an actual move to capture the latest state.

> **Secrets are NOT in this repo as plaintext (by design).** Most are in an **age-encrypted bundle**
> (`secrets/secrets.tar.age`) that *is* in the repo; a few are regenerated. See step 3.

## 🔑 The one thing you must have: the age private key
Everything else restores from this repo. The repo's secrets are encrypted with
[age](https://age-encryption.org) — a keypair where the **public** key (in `secrets/.age-recipients`,
`age1mcc9l7x…`) only *encrypts*, and the **private** key *decrypts*. That private key is **not in the
repo and not on the box** — it lives in **Rashad's Joby Vault / password manager** as `agekey.txt`
(a file starting `AGE-SECRET-KEY-1…`).

- **Without it**, the encrypted secrets bundle is unrecoverable — you'd have to re-mint every token
  and re-key the fleet. It is the master key; guard it accordingly.
- **To use it on redeploy**: retrieve `agekey.txt` from Vault/password manager, decrypt the bundle
  (step 3), then `shred -u` it so it doesn't linger on the new box.
- **To rotate it**: on a trusted machine `age-keygen -o agekey.txt`, put the new public key in
  `secrets/.age-recipients`, re-run `secrets/backup-secrets.sh`, store the new private key, and
  retire the old one. (age is a single binary — `winget install FiloSottile.age` on Windows.)

---

## What's in the repo
| Path | What it is |
|---|---|
| `*.py`, `*.sh` | Orchestration scripts (kata-to-board, git-fleet-live, lab-power, teamcity-queue, ticket-metrics, config-snapshot-pull, sync-conductor-to-repo, weekend_automation, backup-to-github…) |
| `webroot/index.html` | The dashboard (served on :2900). `webroot/*.json`/`*.md` are gitignored live data — pollers regenerate them. |
| `conductor/`, `memory/` | Agent state: per-conductor scripts/CLAUDE/POLICY, and every agent's MEMORY. |
| `supervisor-memory/` | Snapshot of the Supervisor (Xavi) memory, which lives on the Windows client (see Notes). |
| `skills/pdif-repo-management/` | The custom PDIF Claude Code skill (not org-synced). |
| `crontab.current` | The box's 15 cron jobs. |
| `kata-export.jsonl` | Full Kata issue DB export. |
| `agent-deck-config.toml` | agent-deck config. |
| `claude-settings.json` | Box-level `~/.claude/settings.json` — autoMode guardrail/allow rules + hooks. |
| `systemd/*.service` | Custom systemd user units (agent-deck notifier + autoupdate). |
| `secrets/secrets.tar.age` | age-**encrypted** bundle of the box's secrets (id_ed25519, teamcity.env, pdif_tokens.env, gh/hosts.yml). Decrypt with the age private key. |
| `secrets/.age-recipients` | The age **public** key the bundle is encrypted to (safe to commit). |
| `repos-manifest.txt` | Runnable `git clone` commands for the 6 repos the box keeps under `~/repos`. |
| `docs/`, `failure-playbook.md`, `TEAM.md`, `roles/` | Reference + team docs. |
| `REDEPLOY.md` | This file. |

---

## 1. Prerequisites on the new box
- Ubuntu, user `rashad.ajward`, same `$HOME` layout. (Box is Ubuntu 24.04, Python 3.12.)
- Install: `agent-deck` (to `~/.local/bin`), `kata` (`~/.local/bin/kata`, was v0.18.0), `git`, `gh`,
  `flock`, `rsync`, `python3` + `requests` + `pyyaml`.
- **The age private key** (`agekey.txt`) from Vault/password manager — the one secret you fetch up front
  (see the 🔑 box above); it decrypts everything else in step 3.
- **`gh auth login`** (interactive) to bootstrap GitHub access for the clone — the `id_ed25519` ssh key
  itself comes *out of the encrypted bundle* in step 3, not from a separate backup. After step 3 the box
  reaches the labs/switches by **raw IP** (`itl.service@<ip>`, `joby@<ip>`, `joby.testgeneral@10.14.45.13`)
  and pushes to GitHub over ssh with that restored key.

## 2. Clone this repo (bootstrap GitHub access first)
The ssh key lives inside the encrypted secrets bundle (step 3), so bootstrap GitHub with `gh`:
```bash
gh auth login              # interactive — authenticates without a pre-existing ssh key
gh repo clone rashad-joby/lab-team ~/lab-team
cd ~/lab-team && chmod +x *.sh *.py secrets/*.sh
```
(The 6 `~/repos` repos in step come after the ssh key is restored, since they're on git.na.joby.aero.)

## 3. Restore the secrets (age-decrypt the bundle)
Most secrets are in `secrets/secrets.tar.age`. Fetch your **age private key** from Vault /
password manager to e.g. `~/agekey.txt`, then:
```bash
age -d -i ~/agekey.txt secrets/secrets.tar.age | tar xzf - -C /   # restores id_ed25519, teamcity.env, pdif_tokens.env, gh/hosts.yml
shred -u ~/agekey.txt                                              # don't leave the private key on the box
bash repos-manifest.txt                                           # NOW clone the 6 ~/repos repos (needs the restored ssh key)
```
Not in the bundle (restore/regenerate separately):
- **maint-PC `SLACK_PDIF_BOT_TOKEN`** (`~/Documents/lab-automation/.env`) — unless you added it to `secrets/extra-secrets.env`; push via `set_pdif_token.sh`.
- **Switch passwords** (SWITCH_PASS / SNMP) — unless added to `extra-secrets.env`.
- **AMS Jira Vault token** — `refresh-ams-tokens.sh` regenerates it (one login fans out to the 4 AMS labs).
- **SVOps/PDIF venv** — recreate `~/svops` + `pip install pdif_tools` (the PDIF CLI the skill drives).

## 4. Restore cron
```bash
crontab crontab.current        # review first
```
Then fix the `XDG_RUNTIME_DIR=/run/user/<uid>` paths in the crontab to the new user's uid (`id -u`).

## 5. Restore agent-deck + Claude config + the PDIF skill
```bash
cp agent-deck-config.toml ~/.config/agent-deck/config.toml
cp claude-settings.json   ~/.claude/settings.json          # restores the autoMode guardrails + hooks
cp -r skills/pdif-repo-management ~/.claude/skills/         # Pep's PDIF skill (not org-synced)
# conductors: recreate ~/.local/share/agent-deck/conductor/ from conductor/ (bridge.py, CLAUDE/POLICY/
#   LEARNINGS, and the git-branch-manager / lab-project-manager / teamcity-monitor subdirs + run-*.sh)
# agent MEMORY: from memory/*.md (git-branch-manager, lab-project-manager, teamcity-monitor,
#   lab-operator, pdif-coach, software-developer, tester)
cp systemd/*.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now agent-deck-transition-notifier.service agent-deck-autoupdate.service
```
(Org-synced skills under `~/.claude/skills/synced/` restore themselves on a fresh Claude Code login.)

## 6. Restore the Kata ledger
```bash
cd ~/lab-team/tracker && kata init          # bind project lab-team
kata import ~/lab-team/kata-export.jsonl
kata daemon                                  # start the daemon; verify with: kata list
```

## 7. Start the dashboard
Serve `~/lab-team/webroot/` on **:2900** (the same static server as before). The `*.json`/`*.md` data
files repopulate from the cron pollers within a few minutes.

## 8. Sanity check
- `kata list` returns the tickets.
- `curl -s localhost:2900 | head` serves the dashboard.
- `~/lab-team/*-cron.log` show the conductor crons running; `webroot/*.json` getting rewritten.
- `./backup-to-github.sh` runs clean (exit 0) and pushes.

---

## Notes
- **Supervisor memory** (`supervisor-memory/`) lives on the **Windows client**, not the box. The
  nightly cron can't reach Windows, so it only commits what's there — the Supervisor re-copies +
  pushes it on change. It's reference, not needed to *run* the team.
- **The IP change** (away from `10.1.141.147` to the new address) only affects inbound :2900 access and
  anything referencing the box by IP; outbound to labs/switches is unchanged. Update the
  `systest-dev01` ssh alias on the client to the new address.
- **Re-snapshot before a move:** the nightly job keeps the repo fresh, but run `./backup-to-github.sh`
  once right before the move to capture the latest crontab, kata DB, and agent memory.
- **What the nightly job auto-refreshes:** crontab, kata export, every conductor's `MEMORY.md`, the
  PDIF skill, the repo manifest, the systemd units, and `claude-settings.json`.
