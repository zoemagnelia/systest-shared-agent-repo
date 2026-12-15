---
name: pdif-auth-setup
description: ACT_TOKEN and git-token setup for pdif_repo_client / pdif_compare / pdif_viewer.py, and the current state of credentials on this machine.
---

# Auth setup

All three tools (`pdif_repo_client`, `pdif_compare`, `pdif_viewer.py`) authenticate through
`svops_common.credential_manager.CredentialManager`
(`~/repos/git.na.joby.aero/SVOps/svops_common/svops_common/credential_manager.py`).

## What's needed

- **`ACT_TOKEN`** — sent as the `X-API-Key` header to the PDIF Repo REST API
  (`https://act-central-api.sandbox.vft-eks.az.joby.aero`).
- **A git token** (`GIT_TOKEN`) — needed for anything that reads the design PDIF from git
  (`pdif_compare`, `--merge_yaml`'s no-git-touching path doesn't need it, but `pdif_repo_client`'s
  `main()` requires `git_auth` unconditionally — see `CredentialManager(auth_type=['ACT_TOKEN',
  'git_auth'])` in `pdif_repo_client.py`).

`pdif_repo_client.main()` exits with `Must provide an ACT token!` / `Must provide a git
authentication token!` if either is missing (unless `--api_token` is passed for the ACT token).

## How `CredentialManager` resolves them

1. **Environment variables first** — `ACT_TOKEN`, `GIT_TOKEN` (also `WIKI_TOKEN`, `JIRA_TOKEN`,
   `ATLASSIAN_USERNAME` for other tools' auth types).
2. **Fallback: SCP a per-user credential file** — `/home/shared/<username>.auth.py` (or
   `/home/shared/ftae.auth.py` for the shared FTAE path), parsed as a plain `auth_dict` assignment.

`pdif_viewer.py` additionally lets you paste a token directly into the **API Token** field at
runtime (pre-filled from `$ACT_TOKEN` if set).

## Setup portal

Both `pdif_tools/README.md` and the ITL viewer README point to:
**http://svops-api.lab02.joby.aero/** — sets up both the ACT token and the git token credential
file entry.

## Status on this machine

**Not yet configured.** No `ACT_TOKEN` / `GIT_TOKEN` env vars or `/home/shared/<user>.auth.py`
credential file have been confirmed present. Before attempting a do-it-for-me run of any command
in [[pdif-tool-cheatsheet]]:

1. Check `echo $ACT_TOKEN` / `echo $GIT_TOKEN`.
2. If unset, direct the human to http://svops-api.lab02.joby.aero/ to provision both, or fall back
   to **coach-me mode** and let them run the commands themselves once configured.

Do not attempt to fetch or handle the human's token on their behalf beyond what they paste into an
env var or the GUI field themselves.

## Related

[[pdif-tool-cheatsheet]] · [[pdif-domain-model]]
