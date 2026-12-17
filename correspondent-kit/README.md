# Correspondent Kit

The canonical, **versioned** implementation of cross-team consulting for the agent federation.
Every team installs *this* kit — same mechanism, same rules, verified identically — so one team's
weaker implementation can't break the trust model. Teams **install and pin** it; they do **not**
fork-and-edit. (Design: `correspondent-agent-design-sketch.md`, §5/§8/§12/§14-5.)

Current version: see [`VERSION`](./VERSION). Rules & conformance criteria: [`RULES.md`](./RULES.md).

## Contents
| File | What it is |
|------|------------|
| `understudy.py` | Ephemeral, read-only impersonation of one foreign agent from a pinned hub bundle (no live tools, write/memory denied, disposable, torn down). "Ron Carter." |
| `correspondent.py` | The local role: route via the map + learned notes → pull → spawn/reuse an Understudy → labeled answer → thin audit line. "Dave Brubeck." |
| `sanitizer.py` | The one outbound scrubber (token-shaped secrets; extra patterns from an out-of-repo file). |
| `kitconfig.py` | Per-team config loader (the only thing that differs per install). |
| `conformance.py` | The conformance suite — run at onboarding and in hub CI. |
| `RULES.md` | The canonical rules (the spec) + conformance criteria. |
| `team-config.example.toml` | Copy to `~/.config/correspondent/team.toml` and edit. |
| `VERSION` | Kit version (semver). |

## Install (per team)
1. **Vendor + pin** this `correspondent-kit/` into your fleet (git submodule, or copy with the
   source commit recorded). Do not edit the kit files; customize only your config.
2. **Configure:** `cp team-config.example.toml ~/.config/correspondent/team.toml` and set your
   `[team] name` and `hub_url`. (Optional: `~/.config/correspondent/scrub.txt` for extra scrub
   patterns.)
3. **Publish your bundles** to the hub nightly (your fleet's folder, `roles/` + `cases/`,
   secret-scrubbed) — see the reference mirror `nightly_hub_mirror.sh`. Federation rule: push nightly.
4. **Verify:** `python3 conformance.py` → must print `ALL CHECKS PASSED` on a supported version.
   Deep check at onboarding: `python3 conformance.py --live <team> <agent> <bundle>`.
5. **Run it** as a standing agent (recommended): one agent-deck session per fleet that wraps
   `correspondent.py` (see jazz_band's `roles/correspondent/`), so people just talk to it.

## Use
```bash
correspondent.py route "<question>" [--to-team T]          # where it would route (free)
correspondent.py ask   "<question>" [--to-team T] [--agent A] --session S
correspondent.py end-session --session S
correspondent.py log
```

## Upgrading
Bump the pinned version to adopt a new kit; `conformance.py`'s `MIN_SUPPORTED` defines the floor a
team must be on to stay in good standing. One source of truth, not N diverging copies.

## Deferred (not in the kit yet)
Inbound auth/authz gate · bundle signing + key registry · live-relay (`_mail/`) fallback.
