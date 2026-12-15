#!/usr/bin/env python3
"""
rashad_bridge -- READ-ONLY access to Rashad Ajward's lab-team agent knowledge.

Lets Zoe's jazz_band orchestrator consult Rashad's agent memories and the shared
supervisor-memory to answer questions, WITHOUT adopting his agents into jazz_band.

Scope: can ONLY read the two directories below. It never writes anything, and it
refuses any path that resolves outside these roots. (Future: a separate command to
query his LIVE agents via agent-deck -- intentionally not included here.)

Usage:
  rashad_bridge.py list                         # inventory both dirs (file, size, first heading)
  rashad_bridge.py search "<query>" [-n N] [-C ctx]   # case-insensitive search across all files
  rashad_bridge.py read <name> [--query Q] [--max-chars N]  # read a file (or only Q-matching chunks)

<name> may be a bare filename (e.g. teamcity-monitor.md) or agent/topic stem (teamcity-monitor).
"""
import argparse, os, re, sys

ROOTS = [
    ("memory",            "/home/rashad.ajward/lab-team/memory"),
    ("supervisor-memory", "/home/rashad.ajward/lab-team/supervisor-memory"),
]
REAL_ROOTS = [(lbl, os.path.realpath(p)) for lbl, p in ROOTS]


def _iter_files():
    for lbl, root in REAL_ROOTS:
        if not os.path.isdir(root):
            continue
        for fn in sorted(os.listdir(root)):
            full = os.path.join(root, fn)
            if os.path.isfile(full) and fn.lower().endswith(".md"):
                yield lbl, root, fn, full


def _safe(full):
    """True iff full resolves strictly under one of the roots."""
    rp = os.path.realpath(full)
    return any(rp == root or rp.startswith(root + os.sep) for _, root in REAL_ROOTS)


def _first_heading(full):
    """Prefer a frontmatter description:; else the first real heading/line (skipping frontmatter)."""
    try:
        with open(full, "r", encoding="utf-8", errors="replace") as f:
            head = [f.readline() for _ in range(80)]
    except OSError:
        return ""
    # YAML frontmatter block?
    in_fm = head and head[0].strip() == "---"
    if in_fm:
        for line in head[1:]:
            if line.strip() == "---":
                in_fm = False
                fm_end = head.index(line)
                break
            m = re.match(r'\s*description\s*:\s*"?(.*?)"?\s*$', line)
            if m and m.group(1).strip():
                return m.group(1).strip()[:100]
        else:
            fm_end = len(head)
        body = head[fm_end + 1:]
    else:
        body = head
    for line in body:
        s = line.strip().lstrip("#").strip()
        if s and s != "---":
            return s[:100]
    return ""


def cmd_list(_):
    n = 0
    for lbl, root, fn, full in _iter_files():
        try:
            sz = os.path.getsize(full)
        except OSError:
            sz = 0
        kb = sz / 1024.0
        szs = ("%.0fK" % kb) if kb >= 1 else ("%dB" % sz)
        print("[%-16s] %-48s %7s  %s" % (lbl, fn, szs, _first_heading(full)))
        n += 1
    print("\n%d files across %d dirs." % (n, len(REAL_ROOTS)))


def _resolve(name):
    """Map a bare name/stem to a file under the roots."""
    cands = []
    for lbl, root, fn, full in _iter_files():
        stem = fn[:-3] if fn.lower().endswith(".md") else fn
        if name == fn or name == stem:
            return full
        if name.lower() in fn.lower():
            cands.append(full)
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        sys.stderr.write("Ambiguous '%s' -> %s\n" % (name, ", ".join(os.path.basename(c) for c in cands)))
    return None


def cmd_search(a):
    terms = [t for t in re.split(r"\s+", a.query.strip()) if t]
    if not terms:
        sys.exit("empty query")
    pats = [re.compile(re.escape(t), re.IGNORECASE) for t in terms]
    hits_shown = 0
    for lbl, root, fn, full in _iter_files():
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except OSError:
            continue
        match_idx = [i for i, ln in enumerate(lines) if all(p.search(ln) for p in pats)]
        if not match_idx:
            continue
        print("\n=== %s/%s  (%d match%s) ===" % (lbl, fn, len(match_idx), "" if len(match_idx) == 1 else "es"))
        shown_here = 0
        for i in match_idx:
            if shown_here >= a.per_file:
                print("   ... (%d more in this file)" % (len(match_idx) - shown_here))
                break
            lo, hi = max(0, i - a.context), min(len(lines), i + a.context + 1)
            for j in range(lo, hi):
                mark = ">>" if j == i else "  "
                print("   %s %5d  %s" % (mark, j + 1, lines[j].rstrip()[:200]))
            if a.context:
                print("   " + "-" * 8)
            shown_here += 1
            hits_shown += 1
            if hits_shown >= a.limit:
                print("\n[stopped at --limit %d; narrow the query for more]" % a.limit)
                return
    if hits_shown == 0:
        print("No matches for: %s" % a.query)


def cmd_read(a):
    full = _resolve(a.name)
    if not full or not _safe(full):
        sys.exit("Not found (or outside allowed dirs): %s" % a.name)
    try:
        with open(full, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        sys.exit("read error: %s" % e)
    print("# FILE: %s  (%d chars)\n" % (full, len(text)))
    if a.query:
        pat = re.compile(re.escape(a.query), re.IGNORECASE)
        chunks = re.split(r"\n\s*\n", text)
        out = [c for c in chunks if pat.search(c)]
        body = ("\n\n".join(out)) if out else "(no paragraphs matched '%s')" % a.query
    else:
        body = text
    if len(body) > a.max_chars:
        body = body[:a.max_chars] + "\n\n...[truncated at --max-chars %d; use --query or search to target]" % a.max_chars
    print(body)


def main():
    ap = argparse.ArgumentParser(description="READ-ONLY bridge to Rashad's lab-team knowledge.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(func=cmd_list)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-n", "--limit", type=int, default=40)
    s.add_argument("--per-file", type=int, default=6); s.add_argument("-C", "--context", type=int, default=1)
    s.set_defaults(func=cmd_search)
    r = sub.add_parser("read"); r.add_argument("name"); r.add_argument("--query", default="")
    r.add_argument("--max-chars", type=int, default=24000); r.set_defaults(func=cmd_read)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
