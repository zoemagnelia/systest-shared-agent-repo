#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy case store — the system of record.

One case per file: cases/CASE-YYYYMMDD-<SLUG>.json
Registry:         cases/index.json  (summary rows + source_index + meta)
Watermarks:       cases/_sources.json  (managed by events.py)

Design decisions baked in here:
  * ID = CASE-YYYYMMDD-<SLUG> using the EVENT date (occurred.start), falling
    back to the creation date when there is no event date.
  * A finding cannot reach status "confirmed" without validated.ok == true.
  * Atomic writes (tmp + os.replace) so a crashed run never leaves half a file.

Stdlib only. Import as a sibling module (the CLI puts this dir on sys.path).
"""
import os, re, json, tempfile, datetime

import config as C


# ---------- time ----------

def now_iso():
    """Local wall-clock ISO8601 with the ITL offset (PST, UTC-8)."""
    tz = datetime.timezone(datetime.timedelta(hours=-8))
    return datetime.datetime.now(tz).replace(microsecond=0).isoformat()


def _date_compact(iso_or_none):
    """Pull YYYYMMDD out of an ISO date/datetime string; None if absent."""
    if not iso_or_none:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", iso_or_none)
    return (m.group(1) + m.group(2) + m.group(3)) if m else None


# ---------- io ----------

def _write_json(path, obj):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default


def case_path(case_id):
    return os.path.join(C.CASES, case_id + ".json")


# ---------- ids ----------

def slugify(title, max_tokens=5, max_len=28):
    toks = re.sub(r"[^A-Za-z0-9]+", " ", (title or "")).upper().split()
    slug = "-".join(toks[:max_tokens])[:max_len].strip("-")
    return slug or "CASE"


def new_id(title, occurred_start=None, created=None):
    """CASE-YYYYMMDD-<SLUG>; event date wins, else creation date, else today.
    Appends -2, -3, ... on collision with an existing case file."""
    date = _date_compact(occurred_start) or _date_compact(created) or _date_compact(now_iso())
    base = "CASE-%s-%s" % (date, slugify(title))
    cid, n = base, 1
    while os.path.exists(case_path(cid)):
        n += 1
        cid = "%s-%d" % (base, n)
    return cid


# ---------- case scaffold ----------

def new_case(title, question="", owner=None, created_by="Quincy",
             subsystems=None, lab="ITL-Marina", occurred=None, priority="normal"):
    created = now_iso()
    occurred = occurred or {}
    cid = new_id(title, occurred.get("start"), created)
    case = {
        "id": cid,
        "title": title,
        "status": "open",
        "created": created,
        "created_by": created_by,
        "owner": owner or C.OWNER,
        "priority": priority,
        "subsystems": subsystems or [],
        "lab": lab,
        "tags": [],
        "occurred": occurred,                     # {start, end}
        "links": {"polarion_run": None, "jira": [], "grafana": [], "related_cases": []},
        "question": question,
        "data_windows": [],                       # {label,start,end,sources,dataset_ids,clock}
        "assigned_smes": [],                      # {sme, alias, for}
        "tasks": [],                              # dependency DAG (dispatch.py)
        "findings": [],                           # {id,sme,ts,summary,evidence_refs,validated,status,...}
        "root_cause": {"statement": "", "confidence": "", "status": "draft"},
        "next_actions": [],                       # {action, owner, status}
        "governance": {"pending": [], "approvals": [], "memory_commits": [], "history": []},
    }
    add_history(case, created_by, "opened")
    return case


def add_history(case, actor, action):
    case.setdefault("governance", {}).setdefault("history", []).append(
        {"ts": now_iso(), "actor": actor, "action": action}
    )


# ---------- validation ----------

def validate(case):
    """Return a list of human-readable problems; empty list == valid."""
    errs = []
    for f in ("id", "title", "status", "created"):
        if not case.get(f):
            errs.append("missing required field: %s" % f)
    cid = case.get("id", "")
    if cid and not re.match(C.ID_RE, cid):
        errs.append("id %r does not match CASE-YYYYMMDD-<SLUG>" % cid)
    st = case.get("status")
    if st and st not in C.CASE_STATUSES:
        errs.append("bad status: %r" % st)

    for i, f in enumerate(case.get("findings", [])):
        tag = "findings[%d]" % i
        if not f.get("id"):
            errs.append("%s missing id" % tag)
        if not f.get("sme"):
            errs.append("%s missing sme" % tag)
        fst = f.get("status")
        if fst and fst not in C.FINDING_STATUSES:
            errs.append("%s bad status: %r" % (tag, fst))
        # the mandatory rule: no confirmed finding without validated.ok
        if fst == "confirmed":
            v = f.get("validated") or {}
            if v.get("ok") is not True:
                errs.append("%s is 'confirmed' but validated.ok is not true" % tag)

    for i, t in enumerate(case.get("tasks", [])):
        tst = t.get("status")
        if tst and tst not in C.TASK_STATUSES:
            errs.append("tasks[%d] bad status: %r" % (i, tst))

    rc = case.get("root_cause") or {}
    if rc.get("status") and rc["status"] not in ("draft", "confirmed"):
        errs.append("root_cause bad status: %r" % rc["status"])

    gov = case.get("governance") or {}
    for i, p in enumerate(gov.get("pending", [])):
        if p.get("gate") and p["gate"] not in C.GATES:
            errs.append("governance.pending[%d] bad gate: %r" % (i, p["gate"]))
    for i, a in enumerate(gov.get("approvals", [])):
        if a.get("decision") and a["decision"] not in C.APPROVAL_DECISIONS:
            errs.append("governance.approvals[%d] bad decision: %r" % (i, a["decision"]))
    return errs


# ---------- case read/write ----------

def load_case(case_id):
    c = _read_json(case_path(case_id))
    if c is None:
        raise FileNotFoundError("no such case: %s" % case_id)
    return c


def refresh_board():
    """Regenerate cases/board.json (the webapp Case Board view) from the store.
    Best-effort and lazy-imported (board imports casestore): a board-render error
    must NEVER break a case write. Called after every case open/edit/close/delete."""
    try:
        import board as _bd
        _write_json(C.BOARD, _bd.build_board())
        return True
    except Exception:
        return False


def save_case(case, reindex_after=True):
    errs = validate(case)
    if errs:
        raise ValueError("case %s invalid:\n  - %s" % (case.get("id"), "\n  - ".join(errs)))
    _write_json(case_path(case["id"]), case)
    if reindex_after:
        upsert_index(case)
        refresh_board()
    return case["id"]


# ---------- index / registry ----------

def _blank_index():
    return {"updatedAt": now_iso(), "cases": [], "source_index": {}}


def load_index():
    return _read_json(C.INDEX, _blank_index())


def save_index(idx):
    idx["updatedAt"] = now_iso()
    _write_json(C.INDEX, idx)


def _row(case):
    return {
        "id": case["id"],
        "title": case.get("title", ""),
        "status": case.get("status", ""),
        "owner": case.get("owner", ""),
        "priority": case.get("priority", ""),
        "subsystems": case.get("subsystems", []),
        "occurred": case.get("occurred", {}),
        "updated": now_iso(),
        "path": os.path.relpath(case_path(case["id"]), C.JAZZ),
    }


def upsert_index(case):
    idx = load_index()
    rows = [r for r in idx.get("cases", []) if r.get("id") != case["id"]]
    rows.append(_row(case))
    rows.sort(key=lambda r: r.get("id", ""))
    idx["cases"] = rows
    save_index(idx)


def reindex():
    """Rebuild index.json from the case files on disk, preserving source_index."""
    idx = load_index()
    src = idx.get("source_index", {})
    rows = []
    for fn in sorted(os.listdir(C.CASES)) if os.path.isdir(C.CASES) else []:
        if fn.startswith("CASE-") and fn.endswith(".json"):
            c = _read_json(os.path.join(C.CASES, fn))
            if c and c.get("id"):
                rows.append(_row(c))
    # drop source_index entries whose case no longer exists
    live = {r["id"] for r in rows}
    src = {k: v for k, v in src.items() if v in live}
    save_index({"updatedAt": now_iso(), "cases": rows, "source_index": src})
    refresh_board()
    return len(rows)


# ---------- source_index (idempotent event -> case mapping) ----------

def lookup_source(key):
    return load_index().get("source_index", {}).get(key)


def map_source(key, case_id):
    idx = load_index()
    idx.setdefault("source_index", {})[key] = case_id
    save_index(idx)


# ---------- store init ----------

def init_store():
    os.makedirs(C.CASES, exist_ok=True)
    if _read_json(C.INDEX) is None:
        save_index(_blank_index())
    if _read_json(C.SOURCES) is None:
        _write_json(C.SOURCES, {"sources": {}})
    return C.CASES
