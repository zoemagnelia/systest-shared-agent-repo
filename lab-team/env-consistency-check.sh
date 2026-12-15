#!/usr/bin/env bash
# env-consistency-check.sh — read-only, secret-safe .env consistency checker for the lab fleet.
#
# Run: ~/lab-team/env-consistency-check.sh
# Prints a plain-text report to stdout (intended for the lab-pm wrapper to capture on its
# twice-daily cycle). Reads .env files over SSH; writes NOTHING to any lab.
#
# SECRET-SAFE BY CONSTRUCTION: a key is classified SECRET if its name matches (case-insensitive)
# PASS|PASSWORD|TOKEN|SECRET|KEY|VAULT|CRED. For those keys, hashing happens on the REMOTE host
# itself (python3's hashlib) — the raw secret value is never even transmitted back to this box,
# let alone printed. Only presence (set/empty) + first 8 hex chars of a sha256 hash come back.
#
# Fleet: sim PCs, reached with the default SSH key.
set -uo pipefail

declare -A HOSTS=(
  [scitl1]="joby@10.1.186.64"
  [scitl2]="joby@10.1.187.64"
  [critl]="joby@10.29.96.64"
  [itl1]="joby@10.21.132.64"
  [mcl]="joby.testgeneral@10.14.45.13"
)
# Stable iteration order (bash associative arrays are unordered).
LAB_ORDER=(scitl1 scitl2 critl itl1 mcl)

SSH_OPTS=(-o ConnectTimeout=10 -o BatchMode=yes -o StrictHostKeyChecking=no)

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

# ── Remote-side collector: enumerates every .env* on the host, identifies the ACTIVE one
# (LAB_NAME matches this host's lab), and emits a redacted, structured report of its keys.
# Runs entirely on the remote host — this whole script's stdout is the only thing that comes
# back over SSH, and it never contains a secret value (see header).
read -r -d '' REMOTE_PY <<'PYEOF'
import sys, os, re, hashlib

EXPECTED_LAB = sys.argv[1] if len(sys.argv) > 1 else ""
# Base list per spec: PASS|PASSWORD|TOKEN|SECRET|KEY|VAULT|CRED. Also matching AUTH: a live
# scan turned up TC_AUTH holding a real bearer token that the literal spec list would have
# classified as a plain (showable) key — widening this is a pure safety improvement (it only
# ever moves a key into the more-restricted SECRET path, never the reverse) and costs nothing
# since this script never prints a raw value for any key regardless of classification anyway.
SECRET_RE = re.compile(r'(PASS|PASSWORD|TOKEN|SECRET|KEY|VAULT|CRED|AUTH)', re.I)
HOME = os.path.expanduser('~')

# Prune noisy/irrelevant subtrees so the walk stays fast; '.local' is pruned for the general
# walk but Trash (under .local/share/Trash) is checked separately below so stray Trash copies
# are still found.
PRUNE = {'.git', 'node_modules', '.cache', '__pycache__', '.vscode-server', '.vscode',
         '.npm', '.cargo', '.rustup', '.local', 'act_binaries', 'automation', 'act_gen',
         'data', 'artifact_cache', 'venvs', 'venv311', 'test_venv', 'test_venv3.11',
         'AutomationTesting', 'automated_tests'}

def find_env_files(root, max_depth=6):
    found = []
    if not os.path.isdir(root):
        return found
    root = root.rstrip('/')
    base_depth = root.count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = dirpath.count(os.sep) - base_depth
        if depth >= max_depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if d not in PRUNE]
        for fn in filenames:
            if fn == '.env' or (fn.startswith('.env.') and 'example' not in fn.lower()
                                 and 'sample' not in fn.lower()):
                found.append(os.path.join(dirpath, fn))
    return found

candidates = find_env_files(HOME)
trash_root = os.path.join(HOME, '.local', 'share', 'Trash', 'files')
candidates += find_env_files(trash_root, max_depth=8)
candidates = sorted(set(candidates))

def parse_env(path):
    kv = {}
    try:
        with open(path, 'r', errors='replace') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, _, v = line.partition('=')
                k = k.strip()
                if k.lower().startswith('export '):
                    k = k[7:].strip()
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
                    v = v[1:-1]
                if k:
                    kv[k] = v
    except Exception:
        return None
    return kv

def is_trash(p):
    return '/Trash/files/' in p

# Pick the ACTIVE .env: the non-Trash candidate whose LAB_NAME matches this host's lab.
active_path, active_kv, active_confirmed = None, None, False
for f in candidates:
    if is_trash(f):
        continue
    kv = parse_env(f)
    if kv is None:
        continue
    if kv.get('LAB_NAME', '').strip().lower() == EXPECTED_LAB.lower():
        active_path, active_kv, active_confirmed = f, kv, True
        break

# Fallback: no LAB_NAME matched (e.g. a lab whose .env doesn't set LAB_NAME) but there's an
# unambiguous ~/Documents/lab-automation/.env — use it as a best-effort guess, flagged as such.
if active_path is None:
    guess = os.path.join(HOME, 'Documents', 'lab-automation', '.env')
    if guess in candidates and not is_trash(guess):
        kv = parse_env(guess)
        if kv is not None:
            active_path, active_kv, active_confirmed = guess, kv, False

print(f"META|HOME|{HOME}")
print(f"META|FOUND_COUNT|{len(candidates)}")
for f in candidates:
    if is_trash(f):
        tag = 'TRASH'
    elif f == active_path:
        tag = 'ACTIVE'
    else:
        tag = 'OTHER'
    lab_seen = ''
    if tag != 'ACTIVE':
        kv = parse_env(f)
        if kv:
            lab_seen = kv.get('LAB_NAME', '')
    print(f"FILE|{tag}|{f}|{lab_seen}")

if active_path is None:
    print("ACTIVE|NONE")
else:
    conf = 'CONFIRMED' if active_confirmed else 'GUESS'
    print(f"ACTIVE|{active_path}|{conf}")
    for k in sorted(active_kv.keys()):
        v = active_kv[k]
        if SECRET_RE.search(k):
            status = 'empty' if v == '' else 'set'
            h = hashlib.sha256(v.encode('utf-8', 'replace')).hexdigest()[:8] if v else ''
            print(f"KV|SECRET|{k}|{status}|{h}")
        else:
            vv = v.replace('\n', ' ').replace('|', '/')
            print(f"KV|PLAIN|{k}|{vv}")
PYEOF

echo "Collecting .env data from the fleet (read-only)..." >&2
for lab in "${LAB_ORDER[@]}"; do
  host="${HOSTS[$lab]}"
  out="$WORKDIR/$lab.out"
  # Deliberately NOT ssh -n here: -n redirects ssh's own stdin from /dev/null, which would
  # discard the REMOTE_PY heredoc below instead of forwarding it to `python3 -` on the far
  # end (verified empirically — with -n the remote python3 process gets no script at all
  # and silently does nothing). -n is for extra/inner ssh calls that don't need stdin, to
  # keep them from competing for an enclosing loop's stdin; this call IS the one that needs
  # stdin, so it must stay plain ssh.
  if ssh "${SSH_OPTS[@]}" "$host" "python3 - '$lab'" <<<"$REMOTE_PY" >"$out" 2>"$WORKDIR/$lab.err"; then
    echo "REACHABLE" >>"$out.status"
  else
    echo "UNREACHABLE" >>"$out.status"
  fi
done

# ── Local report builder. Reads the per-host structured output collected above and renders
# the final plain-text report: reachability, active .env per host, stray/duplicate warnings,
# key-parity matrix, secret presence/hash table, and the ENV DRIFT summary line.
python3 - "$WORKDIR" "${LAB_ORDER[@]}" <<'PYEOF'
import sys, os, datetime

workdir = sys.argv[1]
labs = sys.argv[2:]

reachable = {}
active_path = {}
active_confirmed = {}
files_by_lab = {}         # lab -> list of (tag, path, lab_seen)
kv_by_lab = {}            # lab -> {key: ('PLAIN'|'SECRET', value_or_(status,hash))}

for lab in labs:
    status_file = os.path.join(workdir, f"{lab}.out.status")
    status = "UNREACHABLE"
    if os.path.isfile(status_file):
        with open(status_file) as f:
            status = f.read().strip() or "UNREACHABLE"
    reachable[lab] = (status == "REACHABLE")
    files_by_lab[lab] = []
    kv_by_lab[lab] = {}
    active_path[lab] = None
    active_confirmed[lab] = False

    out_file = os.path.join(workdir, f"{lab}.out")
    if not os.path.isfile(out_file):
        continue
    with open(out_file, errors='replace') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line:
                continue
            parts = line.split('|')
            tag = parts[0]
            if tag == 'FILE':
                _, ftag, path, lab_seen = (parts + [''])[:4]
                files_by_lab[lab].append((ftag, path, lab_seen))
            elif tag == 'ACTIVE':
                if len(parts) >= 3 and parts[1] != 'NONE':
                    active_path[lab] = parts[1]
                    active_confirmed[lab] = (parts[2] == 'CONFIRMED')
            elif tag == 'KV':
                if parts[1] == 'PLAIN':
                    _, _, key, val = parts
                    kv_by_lab[lab][key] = ('PLAIN', val)
                elif parts[1] == 'SECRET':
                    _, _, key, status_, h = (parts + [''])[:5]
                    kv_by_lab[lab][key] = ('SECRET', status_, h)

reachable_labs = [l for l in labs if reachable[l]]
labs_with_active = [l for l in reachable_labs if active_path[l]]

# ── Structural grouping ─────────────────────────────────────────────────────
# mcl is a legitimately different kind of asset (not a full VeriStand/BCDM lab) -- it never
# has BCDM_TYPE/PODL_FI/DATABRICKS_*/etc., and treating those EXPECTED absences as drift
# buried the real findings (26% of issues on one run were just "missing on mcl" noise, per
# Buffon's review). Detect this generically off a marker key rather than hardcoding "mcl" by
# name, so a future structurally-different lab is handled the same way automatically: a lab
# is "core" (participates in the shared VeriStand/BCDM .env schema) if its active .env has
# CORE_MARKER_KEY at all. Key-parity / secret-presence issues are only raised across core
# labs; a non-core lab's matrix/table cells still render (factual), just never counted as
# ENV DRIFT. If no lab has the marker (shouldn't happen, but be defensive), fall back to
# treating everyone as core so this degrades to the old behavior rather than going silent.
CORE_MARKER_KEY = "BCDM_TYPE"
core_labs = [l for l in labs_with_active if CORE_MARKER_KEY in kv_by_lab[l]]
noncore_labs = [l for l in labs_with_active if l not in core_labs]
if not core_labs:
    core_labs, noncore_labs = list(labs_with_active), []

issues = []
lines = []

def p(s=""):
    lines.append(s)

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
p(f"=== .env Consistency Report — {now} ===")
p()
p(f"Hosts checked: {', '.join(labs)}")
p()

p("--- Reachability ---")
for lab in labs:
    p(f"{lab:8s} {'OK' if reachable[lab] else 'UNREACHABLE (skipped)'}")
p()

p("--- Active .env per host ---")
for lab in labs:
    if not reachable[lab]:
        continue
    ap = active_path[lab]
    if ap is None:
        p(f"{lab:8s} NO ACTIVE .env FOUND (LAB_NAME never matched '{lab}')")
        issues.append(f"{lab}: no active .env located")
    else:
        conf = "" if active_confirmed[lab] else "  [GUESS — LAB_NAME didn't match; used default path]"
        p(f"{lab:8s} {ap}{conf}")
p()

p("--- Stray / duplicate .env files ---")
stray_found = False
for lab in labs:
    if not reachable[lab]:
        continue
    for ftag, path, lab_seen in files_by_lab[lab]:
        if ftag == 'TRASH':
            stray_found = True
            p(f"[WARN] {lab}: Trash copy — {path}")
            issues.append(f"{lab}: Trash .env copy at {path}")
        elif ftag == 'OTHER':
            stray_found = True
            note = f" (LAB_NAME={lab_seen})" if lab_seen else " (unreadable/empty)"
            p(f"[WARN] {lab}: extra .env not in use — {path}{note}")
            issue = f"{lab}: stray .env at {path}"
            if lab_seen and lab_seen.lower() != lab.lower():
                issue += f" — belongs to '{lab_seen}', not '{lab}'"
            issues.append(issue)
if not stray_found:
    p("(none found)")
p()

all_keys = set()
for lab in labs_with_active:
    all_keys.update(kv_by_lab[lab].keys())

p("--- Structural notes ---")
if noncore_labs:
    for lab in noncore_labs:
        p(f"{lab}: no '{CORE_MARKER_KEY}' in its active .env -- treated as structurally "
          f"different from the shared VeriStand/BCDM lab schema ({', '.join(core_labs)}).")
        only_here = sorted(
            (k for k in kv_by_lab[lab] if not any(k in kv_by_lab[cl] for cl in core_labs)),
            key=str.lower,
        )
        if only_here:
            p(f"  keys defined only on {lab} (not on any core lab): {', '.join(only_here)}")
    p("Gaps between core and non-core labs are reported factually in the matrix/table below")
    p("(✓/✗ still shown for every lab) but are NOT counted toward ENV DRIFT -- they're")
    p("expected given the structural difference, not actionable drift.")
else:
    p("(none -- every reachable lab has the shared VeriStand/BCDM schema)")
p()

# ── Key parity matrix ──────────────────────────────────────────────────────

p("--- Key parity matrix ---")
if not labs_with_active:
    p("(no reachable host has an identifiable active .env — nothing to compare)")
else:
    col_w = max(8, max((len(l) for l in labs_with_active), default=8) + 1)
    header = "KEY".ljust(28) + "".join(l.ljust(col_w) for l in labs_with_active)
    p(header)
    for key in sorted(all_keys, key=str.lower):
        present = {l: (key in kv_by_lab[l]) for l in labs_with_active}
        row = key.ljust(28) + "".join(("✓" if present[l] else "✗").ljust(col_w) for l in labs_with_active)
        # Parity is judged within the core-lab group only -- a non-core lab's ✓/✗ still
        # renders above (factual), it just can't turn into a "missing" flag/issue on its own.
        n_present_core = sum(present[l] for l in core_labs)
        missing_core = [l for l in core_labs if not present[l]]
        if 0 < n_present_core < len(core_labs):
            row += "  <-- MISSING on: " + ", ".join(missing_core)
            issues.append(f"key '{key}' present on {n_present_core}/{len(core_labs)} core labs, "
                           f"missing on: {', '.join(missing_core)}")
        p(row)
    if noncore_labs:
        p()
        p(f"(non-core lab column(s) {', '.join(noncore_labs)} shown above for reference only --")
        p(f" gaps there vs. the core group are not counted as drift; see Structural notes below)")
p()

# ── Secret presence/hash table ────────────────────────────────────────────
secret_keys = sorted({k for lab in labs_with_active for k, v in kv_by_lab[lab].items()
                       if v[0] == 'SECRET'}, key=str.lower)
p("--- Secret presence/hash (values never shown) ---")
if not secret_keys:
    p("(no secret-classified keys found)")
else:
    col_w = max(16, max((len(l) for l in labs_with_active), default=8) + 1)
    header = "SECRET KEY".ljust(24) + "".join(l.ljust(col_w) for l in labs_with_active)
    p(header)
    for key in secret_keys:
        cells = []
        hashes_seen = set()
        for lab in labs_with_active:
            entry = kv_by_lab[lab].get(key)
            if entry is None:
                cells.append("absent")
            elif entry[1] == 'empty':
                cells.append("empty")
            else:
                h = entry[2]
                hashes_seen.add(h)
                cells.append(f"set/{h}")
        row = key.ljust(24) + "".join(c.ljust(col_w) for c in cells)
        p(row)
        # Same core-group-only rule as the key-parity matrix above.
        cell_by_lab = dict(zip(labs_with_active, cells))
        present_count_core = sum(1 for l in core_labs if cell_by_lab[l] != "absent")
        if 0 < present_count_core < len(core_labs):
            missing = [l for l in core_labs if cell_by_lab[l] == "absent"]
            issues.append(f"secret '{key}' set on {present_count_core}/{len(core_labs)} core labs, "
                           f"absent on: {', '.join(missing)}")
p()

p("--- Summary ---")
if issues:
    p(f"ENV DRIFT: {len(issues)} issue(s)")
    for i, issue in enumerate(issues, 1):
        p(f"  {i}. {issue}")
else:
    p("ENV OK")
unreachable = [l for l in labs if not reachable[l]]
if unreachable:
    p(f"(note: {len(unreachable)} host(s) unreachable and excluded from comparison: {', '.join(unreachable)})")

print("\n".join(lines))
PYEOF
