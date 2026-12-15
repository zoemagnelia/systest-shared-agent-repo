#!/usr/bin/env python3
"""
config-snapshot-pull.py — driver invoked by config-snapshot-pull.sh.

Reuses the READ-ONLY pull logic already in all_labs_functions.py (run_on_host,
pull_netplan_host, pull_aruba_config) from the main lab-automation clone at
~/repos/git.na.joby.aero/lab-automation, but redirects their writes into the
config-snapshots git WORKTREE passed as argv[1] instead of that main clone (which stays
on `main`, completely untouched — we only ever import its code, never run its CLI/`main()`,
and reassign one module-level path constant before calling its pull functions).

Switch credentials: pull_aruba_config() reads SWITCH_PASS / SWITCH_PASS_<LABEL> from THIS
process's os.environ. The box itself has no local .env with those values, so for each lab we
first read (read-only, over SSH, via the same run_on_host() the module already uses) that
lab's own ~/Documents/lab-automation/.env on one of its hosts -- the exact file the fleet
.env-consistency-checker also reads -- and export only the SWITCH_PASS* keys we find into
os.environ immediately before pulling that lab's switch(es). The value is used at once for
that switch's own REST login and is never written to disk or printed by this script.

Secret redaction: every pulled switch config + netplan file is passed through
redact_switch_config_text()/redact_netplan_text() below BEFORE this script returns -- see
those functions for what gets redacted and why. config-snapshot-pull.sh's own secret-check
step (after this driver runs) is a fail-safe verifier only; it does not redact anything
itself, it just aborts the commit if it ever finds a value this driver should have redacted
but didn't.
"""
import asyncio
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ALF_REPO = Path.home() / "repos" / "git.na.joby.aero" / "lab-automation"
if len(sys.argv) < 2:
    print("usage: config-snapshot-pull.py <worktree-path>", file=sys.stderr)
    sys.exit(2)
WORKTREE = Path(sys.argv[1])

sys.path.insert(0, str(ALF_REPO))
import all_labs_functions as alf  # noqa: E402  (import after sys.path setup, by design)

# The one thing we override: everything pull_netplan_host/pull_aruba_config write goes here
# instead of ALF_REPO. Reassigning the module attribute (not a local copy) means the reused
# functions -- which look this name up fresh each call -- see the new path immediately.
alf.REPO_PATH_LOCAL = WORKTREE

# all_labs_functions.py's own CLI default is ~/.ssh/id_rsa, but this box only has
# ~/.ssh/id_ed25519 (confirmed: that's what plain `ssh` auto-selects here) -- asyncssh,
# unlike OpenSSH's own client, does NOT silently fall back through the standard identity
# list when client_keys=None gets no agent/default hit, so this must be explicit.
_ED25519 = Path.home() / ".ssh" / "id_ed25519"
CLIENT_KEYS = [str(_ED25519)] if _ED25519.is_file() else None

HOSTS = [h for h in alf.HOSTS if h["type"] == "host"]
SWITCHES = [h for h in alf.HOSTS if h["type"] == "switch"]


async def read_remote_env(host: dict) -> dict:
    """Read-only: `cat` a host's ~/Documents/lab-automation/.env and parse KEY=VALUE lines.
    Only ever used to source SWITCH_PASS* below -- the returned dict is never written or
    printed in full; callers must only pull out the keys they need."""
    result = await alf.run_on_host(host, CLIENT_KEYS, "cat ~/Documents/lab-automation/.env")
    kv = {}
    if not result["ok"]:
        return kv
    for line in result["stdout"].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        if k:
            kv[k] = v
    return kv


def _strip_trailing_nul(path: Path) -> None:
    """Aruba's `show running-config` REST response consistently comes back with one
    trailing NUL byte (an artifact of the switch's own output buffer surviving the
    base64 round-trip in the reused pull_aruba_config()) -- harmless, not part of the
    actual config, but it makes git treat the whole file as binary (loses readable
    line-by-line diffs). Strip it after writing so snapshots stay text and diffable;
    content otherwise untouched."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return
    stripped = data.rstrip(b"\x00")
    if stripped != data:
        path.write_bytes(stripped)


# ── Secret redaction ─────────────────────────────────────────────────────────────────────
# Aruba `show running-config` is NOT secret-safe: it always shows the SNMP community and any
# key-chain key-string in cleartext (there is no "masked" form for these two -- unlike local
# mgmt passwords, which Aruba itself already stores/shows as `password <role>` with no value,
# or `password ciphertext <blob>`/`password encrypted <blob>`). So "abort if a secret is
# found" is the wrong model here -- every switch config trips it, forever. Instead: redact
# the VALUE to a stable hash placeholder before it ever gets staged/committed. Hashing (not a
# fixed string) means a secret rotation still shows as a changed line in the diff -- the
# thing config-snapshots exists to track -- without ever storing the real value anywhere,
# including in git history.
_REDACTED_RE = re.compile(r"^REDACTED:[0-9a-f]{8}$", re.IGNORECASE)


def _redact_value(value: str) -> str:
    value = value.strip()
    if _REDACTED_RE.match(value):
        return value  # already redacted -- defensive no-op, shouldn't occur on a fresh pull
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
    return f"REDACTED:{digest}"


_SNMP_COMMUNITY_RE = re.compile(r'(snmp-server community\s+)"([^"]*)"', re.IGNORECASE)
_KEY_STRING_RE = re.compile(r'(key-string\s+)"([^"]*)"', re.IGNORECASE)
_PASSWORD_LINE_RE = re.compile(r'^(\s*password\s+)(\S+)(.*)$', re.IGNORECASE)
# First token after `password` that means "no real secret value is present on this line" --
# Aruba shows a configured-but-elsewhere-stored local-user password this way. Anything else
# (e.g. an actual cleartext password some other vendor/config style might emit) gets redacted.
_MASKED_PASSWORD_TOKENS = {"manager", "operator", "ciphertext", "encrypted"}


def redact_switch_config_text(text: str) -> tuple[str, int]:
    """Replace snmp-server community + key-chain key-string VALUES with REDACTED:<hash>.
    Returns (possibly-modified text, number of values redacted). Never logs/returns the
    real values themselves."""
    count = 0

    def _sub_quoted(m: re.Match) -> str:
        nonlocal count
        if not _REDACTED_RE.match(m.group(2).strip()):
            count += 1
        return f'{m.group(1)}"{_redact_value(m.group(2))}"'

    text = _SNMP_COMMUNITY_RE.sub(_sub_quoted, text)
    text = _KEY_STRING_RE.sub(_sub_quoted, text)

    def _sub_password_line(m: re.Match) -> str:
        nonlocal count
        prefix, first_tok, rest = m.group(1), m.group(2), m.group(3)
        if first_tok.lower() in _MASKED_PASSWORD_TOKENS:
            return m.group(0)  # already masked/ciphertext -- no raw value here, leave as-is
        if not _REDACTED_RE.match(first_tok.strip()):
            count += 1
        return f"{prefix}{_redact_value(first_tok + rest)}"

    text = "\n".join(_PASSWORD_LINE_RE.sub(_sub_password_line, line) for line in text.split("\n"))
    return text, count


# netplan (wired links) normally has no password/key/psk/token fields at all -- this exists
# purely as a fail-safe in case one ever shows up. Matches a YAML `<name>: <value>` line
# whose key (last '-'/'_'-separated segment, case-insensitive) is one of these four words.
_NETPLAN_KEY_RE = re.compile(r'^(\s*)([\w.-]+)\s*:\s*(.*)$')
_NETPLAN_SECRET_KEYWORDS = {"password", "psk", "token", "key"}


def redact_netplan_text(text: str) -> tuple[str, int]:
    count = 0
    out_lines = []
    for line in text.split("\n"):
        if line.lstrip().startswith("#"):
            out_lines.append(line)
            continue
        m = _NETPLAN_KEY_RE.match(line)
        if m:
            indent, key, value = m.group(1), m.group(2), m.group(3)
            key_word = re.split(r"[-_]", key.lower())[-1]
            value_no_comment = value.split("#", 1)[0].strip()
            if key_word in _NETPLAN_SECRET_KEYWORDS and value_no_comment and value_no_comment.lower() not in (
                "null", "~", "none",
            ):
                if not _REDACTED_RE.match(value_no_comment):
                    count += 1
                line = f"{indent}{key}: {_redact_value(value_no_comment)}"
        out_lines.append(line)
    return "\n".join(out_lines), count


def _redact_file(path: Path, kind: str) -> int:
    """Redact in place. `kind` is 'switch' or 'netplan'. Returns the number of values
    redacted (0 if the file didn't need it) -- caller logs the count, never the values."""
    try:
        text = path.read_text()
    except FileNotFoundError:
        return 0
    if kind == "switch":
        new_text, n = redact_switch_config_text(text)
    else:
        new_text, n = redact_netplan_text(text)
    if new_text != text:
        path.write_text(new_text)
    return n


# ── Retain last-known-good on a failed/empty pull (lab-team#3c3g) ────────────────────────
# Invariant: a snapshot file is only ever changed by a SUCCESSFUL, non-empty pull. A switch
# or host that was unreachable / failed login / returned nothing this run keeps its previous
# committed snapshot byte-for-byte, so a transient outage can never show up as a deletion,
# an emptied file, or a half-written one in the config-snapshots history. (The pull functions
# in all_labs_functions.py already only write on success; this makes the invariant explicit
# and also covers a reachable device that answers 200 with an empty body, which they would
# otherwise happily write as a zero-byte file.)
def _rel(path: Path) -> str:
    return str(path.relative_to(WORKTREE))


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(WORKTREE), *args], capture_output=True, text=True)


def _tracked_in_head(rel: str) -> bool:
    return _git("cat-file", "-e", f"HEAD:{rel}").returncode == 0


def _retain_last_good(path: Path, label: str, why: str) -> None:
    """Put `path` back to exactly what HEAD has (restoring it if absent, reverting it if
    modified/emptied). If it was never committed there is no last-good to keep, so just make
    sure no empty/partial stub is left behind to be committed."""
    rel = _rel(path)
    if _tracked_in_head(rel):
        r = _git("checkout", "HEAD", "--", rel)
        state = "kept last snapshot" if r.returncode == 0 else f"RESTORE FAILED: {r.stderr.strip()}"
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        state = "no prior snapshot to keep"
    print(f"  [retain] {label}: {why} -> {state}", file=sys.stderr)


def _is_empty(path: Path) -> bool:
    try:
        return not path.read_bytes().replace(b"\x00", b"").strip()
    except FileNotFoundError:
        return True


def _sim_host_for_lab(lab: str) -> dict:
    """Pick one host to borrow this lab's .env from -- prefer the one labelled sim-*."""
    candidates = [h for h in HOSTS if h.get("lab") == lab]
    for h in candidates:
        if h["label"].startswith("sim"):
            return h
    return candidates[0] if candidates else None


async def main():
    netplan_results = []
    print("== netplan pull ==", file=sys.stderr)
    for h in HOSTS:
        r = await alf.pull_netplan_host(h, CLIENT_KEYS)
        np_path = WORKTREE / "lab_configs" / h["lab"] / "netplan" / f"{h['label']}.yaml"
        if r["ok"] and _is_empty(np_path):
            r = {**r, "ok": False, "stderr": "empty netplan returned"}
        if r["ok"]:
            n = _redact_file(np_path, "netplan")
            if n:
                print(f"  [redact] {n} secret value(s) redacted in {h['label']}.yaml", file=sys.stderr)
        else:
            _retain_last_good(np_path, h["label"], r["stderr"] or "pull failed")
        netplan_results.append(r)
        tag = "OK  " if r["ok"] else "FAIL"
        print(f"  [{tag}] {h['label']:16s} {h['ip']:16s} {r['stdout'] or r['stderr']}", file=sys.stderr)

    aruba_results = []
    print("== Aruba switch running-config pull ==", file=sys.stderr)
    env_cache = {}
    for sw in SWITCHES:
        lab = sw.get("lab")
        if lab not in env_cache:
            sim_host = _sim_host_for_lab(lab)
            env_cache[lab] = await read_remote_env(sim_host) if sim_host else {}
        # Clear any previous lab's SWITCH_PASS* before setting this lab's, so a lab that
        # doesn't define a given key can never silently fall back to a stale value borrowed
        # from a different lab's switch password.
        for k in [k for k in os.environ if k.startswith("SWITCH_PASS")]:
            del os.environ[k]
        for k, v in env_cache[lab].items():
            if k.startswith("SWITCH_PASS"):
                os.environ[k] = v
        r = alf.pull_aruba_config(sw)
        cfg_path = (WORKTREE / "lab_configs" / sw["lab"] / "switch_running_config"
                    / f"{sw['label']}.cfg")
        if r["ok"]:
            _strip_trailing_nul(cfg_path)
            if _is_empty(cfg_path):
                # Reachable + logged in, but `show running-config` came back empty. Never a
                # real config; treat it exactly like an unreachable switch.
                r = {**r, "ok": False, "stderr": "empty running-config returned"}
        if r["ok"]:
            n = _redact_file(cfg_path, "switch")
            if n:
                print(f"  [redact] {n} secret value(s) redacted in {sw['label']}.cfg", file=sys.stderr)
        else:
            _retain_last_good(cfg_path, sw["label"], r["stderr"] or "pull failed")
        aruba_results.append(r)
        tag = "OK  " if r["ok"] else "FAIL"
        print(f"  [{tag}] {sw['label']:16s} {sw['ip']:16s} {r['stdout'] or r['stderr']}", file=sys.stderr)

    all_results = netplan_results + aruba_results
    ok = sum(1 for r in all_results if r["ok"])
    fail = sum(1 for r in all_results if not r["ok"])
    print(f"Pulled: {ok} ok, {fail} failed/unreachable "
          f"(netplan targets: {len(HOSTS)}, switches: {len(SWITCHES)})", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
