#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy event ingestion + watermarking.

Each cron tick, Quincy polls its event sources (Polarion / Jira) and turns new or
changed items into cases. The poll is treated as AT-LEAST-ONCE:

  * The per-source cursor (cases/_sources.json) cuts the work: query items with
    updated >= (cursor - overlap).  ~30 min overlap catches boundary/late writes.
  * The external-key -> case map (index.json source_index) prevents DUPLICATES:
    a key already mapped UPDATES its case; a new key OPENS one. A per-item
    fingerprint makes an unchanged re-see a no-op.
  * Cursor advances only AFTER the batch is durably written (a crashed run re-pulls).
  * Cold start = fresh from now: the first run just sets the cursor and processes
    nothing historical.
  * A new event on a CLOSED case is flagged for Zoe, never auto-reopened.

Fetchers are pluggable: process_source(name, fetcher, ...). Real Polarion/Jira
fetchers are stubs to be wired to pylero / the MCP cache; tests pass a fixture
fetcher. Stdlib only.
"""
import os, json, hashlib, datetime

import config as C
import casestore as cs
import routing as rt

DEFAULT_OVERLAP_MIN = 30


# ---------- sources file ----------

def load_sources():
    return cs._read_json(C.SOURCES, {"sources": {}})


def save_sources(s):
    cs._write_json(C.SOURCES, s)


def ensure_source(s, name):
    src = s.setdefault("sources", {}).setdefault(name, {})
    src.setdefault("cursor", {"updated_gte": None})
    src.setdefault("overlap_min", DEFAULT_OVERLAP_MIN)
    src.setdefault("seen", {})
    src.setdefault("last_run", None)
    src.setdefault("last_success", None)
    src.setdefault("last_error", None)
    return src


# ---------- helpers ----------

def _parse_iso(s):
    if not s:
        return None
    try:
        return datetime.datetime.fromisoformat(s)
    except ValueError:
        m = cs.re.search(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}", s)
        return datetime.datetime.fromisoformat(m.group(0)) if m else None


def fingerprint(event):
    fields = {k: event.get(k) for k in ("updated", "title", "status", "summary")}
    return hashlib.sha1(json.dumps(fields, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _extkey(name, key):
    return "%s:%s" % (name, key)


# ---------- case creation / update from an event ----------

def open_case_from_event(name, event):
    occurred = event.get("occurred") or {}
    if not occurred.get("start") and event.get("updated"):
        occurred = {"start": event["updated"]}
    case = cs.new_case(
        title=event.get("title", "(untitled %s event)" % name),
        question=event.get("summary", ""),
        subsystems=event.get("subsystems", []) or [],
        occurred=occurred,
        created_by="Quincy",
    )
    # links
    links = case["links"]
    if name == "polarion":
        links["polarion_run"] = event.get("key")
    elif name == "jira":
        links["jira"] = [event.get("key")]
    # route
    result = rt.route(case)
    case["assigned_smes"] = result["assigned"]
    cs.add_history(case, "Quincy", "opened from %s event %s; routed to %s" % (
        name, event.get("key"), ", ".join(s["sme"] for s in result["assigned"]) or "(no owner)"))
    cs.save_case(case)
    cs.map_source(_extkey(name, event.get("key")), case["id"])
    return case["id"], result


def update_case_from_event(name, event, case_id):
    case = cs.load_case(case_id)
    if case.get("status") == "closed":
        # flag, do NOT auto-reopen
        case.setdefault("flags", []).append({
            "ts": cs.now_iso(), "kind": "event_on_closed",
            "detail": "new %s activity on %s (%s)" % (name, event.get("key"), event.get("updated")),
        })
        cs.add_history(case, "Quincy", "flagged: new %s event on a CLOSED case (Zoe decides reopen)" % name)
    else:
        cs.add_history(case, "Quincy", "updated from %s event %s (%s)" % (
            name, event.get("key"), event.get("updated")))
    cs.save_case(case)
    return case_id


# ---------- the per-source pass ----------

def process_source(name, fetcher, dry_run=False):
    """Pull, dedupe, open/update cases, advance the cursor. Returns a summary dict."""
    s = load_sources()
    src = ensure_source(s, name)
    now = cs.now_iso()
    src["last_run"] = now

    cursor = src["cursor"].get("updated_gte")
    # cold start: set cursor to now, process nothing historical
    if cursor is None:
        src["cursor"]["updated_gte"] = now
        src["last_success"] = now
        if not dry_run:
            save_sources(s)
        return {"source": name, "cold_start": True, "opened": [], "updated": [], "noop": 0, "cursor": now}

    # query window = cursor - overlap
    cdt = _parse_iso(cursor)
    qfrom = (cdt - datetime.timedelta(minutes=src["overlap_min"])).isoformat() if cdt else cursor

    try:
        events = fetcher(qfrom) or []
    except Exception as e:  # a failing source must not block others
        src["last_error"] = "%s: %s" % (type(e).__name__, e)
        if not dry_run:
            save_sources(s)
        return {"source": name, "error": src["last_error"]}

    events.sort(key=lambda e: e.get("updated", ""))
    opened, updated, noop = [], [], 0
    max_updated = cursor

    for ev in events:
        key = ev.get("key")
        if not key:
            continue
        fp = fingerprint(ev)
        extk = _extkey(name, key)
        case_id = cs.lookup_source(extk)
        seen_fp = src["seen"].get(key)

        if case_id:
            if seen_fp == fp:
                noop += 1
            else:
                if not dry_run:
                    update_case_from_event(name, ev, case_id)
                updated.append({"key": key, "case": case_id})
        else:
            if dry_run:
                opened.append({"key": key, "case": "(would open)"})
            else:
                cid, _ = open_case_from_event(name, ev)
                opened.append({"key": key, "case": cid})

        src["seen"][key] = fp
        if ev.get("updated", "") > max_updated:
            max_updated = ev["updated"]

    # advance cursor only after the batch is processed
    src["cursor"]["updated_gte"] = max_updated
    src["last_success"] = cs.now_iso()
    src["last_error"] = None
    if not dry_run:
        save_sources(s)
    return {"source": name, "cold_start": False, "opened": opened,
            "updated": updated, "noop": noop, "cursor": max_updated}


# ---------- real fetchers (to be wired) ----------

def _to_cursor_tz(polarion_ts):
    """Polarion 'YYYY-MM-DD HH:MM:SS.ffffff+00:00' -> ISO in the ITL zone (-08:00),
    so timestamps compare lexically with the stored cursor."""
    dt = _parse_iso(polarion_ts)
    if dt is None:
        return polarion_ts
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    tz = datetime.timezone(datetime.timedelta(hours=-8))
    return dt.astimezone(tz).replace(microsecond=0).isoformat()


_GATEWAY = None


def _gateway():
    global _GATEWAY
    if _GATEWAY is None:
        import mcp_client
        _GATEWAY = mcp_client.Gateway()
        _GATEWAY.initialize()
    return _GATEWAY


def fetch_polarion(since_iso):
    """Query the Polarion gateway for triage-worthy work items updated since the
    cursor. Returns events: {key, updated, title, subsystems[], summary, occurred}.
    Day-granularity date range (Polarion Lucene); the overlap + fingerprint dedupe
    make the coarse boundary safe."""
    import json, routing as rt
    since_day = (since_iso or "")[:10].replace("-", "") or "20200101"
    now_day = cs.now_iso()[:10].replace("-", "")
    types = " OR ".join("type:%s" % t for t in C.POLARION_EVENT_TYPES)
    query = "updated:[%s TO %s] AND (%s)" % (since_day, now_day, types)

    res = _gateway().call_tool("polarion_query_work_items", {
        "query": query, "project_id": C.POLARION_PROJECT, "limit": C.POLARION_QUERY_LIMIT})
    import mcp_client
    text, struct = mcp_client._text_of(res)
    items = (struct or {}).get("result") if isinstance(struct, dict) else None
    if items is None:
        try:
            items = json.loads(text)
        except ValueError:
            items = []

    events = []
    for it in items or []:
        title = it.get("title", "")
        events.append({
            "key": it.get("id"),
            "updated": _to_cursor_tz(it.get("updated")),
            "title": title,
            "summary": "%s [%s/%s]" % (title, it.get("type", ""), it.get("status", "")),
            "subsystems": rt.classify_subsystems(title),
            "occurred": {"start": _to_cursor_tz(it.get("updated"))},
        })
    return events


def fetch_jira(since_iso):
    """Query the on-prem Jira Data Center (https://jira.na.joby.aero) for issues
    updated since the cursor, mapped to the common event shape {key, updated, title,
    subsystems[], summary, occurred}. Read-only POST /rest/api/2/search via a PAT
    (jira_client, PAT read at runtime -- the same method configuration-monitor uses).

    DISABLED (returns []) until config.JIRA_PROJECTS is set -- a safe no-op."""
    import routing as rt, jira_client as jc
    scope = getattr(C, "JIRA_SCOPE_JQL", "") or ""
    if not scope and not C.JIRA_PROJECTS:
        return []  # not configured yet -> no-op

    since_jql = (since_iso or "2020-01-01T00:00")[:16].replace("T", " ")
    parts = ['updated >= "%s"' % since_jql]
    if scope:
        parts.append("(%s)" % scope)
    else:
        parts.append("project in (%s)" % ", ".join(C.JIRA_PROJECTS))
    if C.JIRA_EVENT_TYPES:
        parts.append("issuetype in (%s)" % ", ".join('"%s"' % t for t in C.JIRA_EVENT_TYPES))
    if C.JIRA_EXTRA_JQL:
        parts.append("(%s)" % C.JIRA_EXTRA_JQL)
    jql = " AND ".join(parts) + " ORDER BY updated ASC"

    page = min(int(C.JIRA_QUERY_LIMIT), 100)
    fields = "summary,issuetype,status,updated,created,project"
    issues, start_at, total, guard = [], 0, None, 0
    while True:
        guard += 1
        if guard > 50:
            break  # runaway guard
        data = jc.search(C.JIRA_BASE_URL, C.JIRA_PAT_PATH, jql, fields,
                         max_results=page, start_at=start_at)
        batch = (data or {}).get("issues", []) or []
        issues.extend(batch)
        if total is None:
            total = (data or {}).get("total", len(issues))
        start_at += len(batch)
        if not batch or start_at >= (total or 0):
            break

    events = []
    for it in issues:
        f = it.get("fields", {}) or {}
        title = f.get("summary", "") or ""
        itype = (f.get("issuetype") or {}).get("name", "")
        status = (f.get("status") or {}).get("name", "")
        updated = f.get("updated", "")
        events.append({
            "key": it.get("key"),
            "updated": _to_cursor_tz(updated),
            "title": title,
            "summary": "%s [%s/%s]" % (title, itype, status),
            "subsystems": rt.classify_subsystems(title),
            "occurred": {"start": _to_cursor_tz(updated)},
        })
    return events


FETCHERS = {"polarion": fetch_polarion, "jira": fetch_jira}


def _auto_enabled(name):
    """Which sources the autonomous cron may ingest. Zoe's rule (2026-12-14): the cron
    NEVER auto-opens investigations -- both Polarion and Jira are on-demand only unless
    the matching *_AUTOINGEST flag is explicitly True. Quincy opens a case only when asked."""
    if name == "jira":
        return bool(getattr(C, "JIRA_AUTOINGEST", False))
    if name == "polarion":
        return bool(getattr(C, "POLARION_AUTOINGEST", False))
    return True


def run_all(dry_run=False, only=None):
    out = []
    for name, fetcher in FETCHERS.items():
        if only and name != only:
            continue
        if only is None and not _auto_enabled(name):
            out.append({"source": name, "skipped": "on-demand only", "opened": [], "updated": [], "noop": 0})
            continue
        out.append(process_source(name, fetcher, dry_run=dry_run))
    return out


# ---------- Jira on-demand (Zoe-initiated; never autonomous) ----------

def fetch_jira_issue(key):
    """Fetch a single Jira issue by key -> one event dict (or None)."""
    import jira_client as jc, routing as rt
    data = jc.search(C.JIRA_BASE_URL, C.JIRA_PAT_PATH, "key = %s" % key,
                     "summary,issuetype,status,updated,created,project", max_results=1)
    issues = (data or {}).get("issues", []) or []
    if not issues:
        return None
    it = issues[0]; f = it.get("fields", {}) or {}
    title = f.get("summary", "") or ""
    itype = (f.get("issuetype") or {}).get("name", "")
    status = (f.get("status") or {}).get("name", "")
    updated = f.get("updated", "")
    return {"key": it.get("key"), "updated": _to_cursor_tz(updated), "title": title,
            "summary": "%s [%s/%s]" % (title, itype, status),
            "subsystems": rt.classify_subsystems(title),
            "occurred": {"start": _to_cursor_tz(updated)}}


def scan_jira(since_days=30, limit=50):
    """READ-ONLY: list in-scope Jira issues updated in the last `since_days`, with
    whether each already maps to a case. Opens NOTHING."""
    import datetime as _dt
    since = (_dt.datetime.now(_dt.timezone(_dt.timedelta(hours=-8)))
             - _dt.timedelta(days=since_days)).replace(microsecond=0).isoformat()
    evs = fetch_jira(since)[:limit]
    rows = []
    for ev in evs:
        existing = cs.lookup_source(_extkey("jira", ev["key"]))
        rows.append({"key": ev["key"], "updated": ev["updated"], "summary": ev["summary"],
                     "subsystems": ev["subsystems"], "case": existing})
    return {"scanned_since": since, "count": len(rows), "issues": rows}


def open_jira_issue(key, dry_run=False):
    """Zoe-initiated: open (or find) a case for ONE named Jira issue. Routes it like
    any event; dispatch still requires tasks added separately."""
    existing = cs.lookup_source(_extkey("jira", key))
    if existing:
        return {"key": key, "case": existing, "created": False}
    ev = fetch_jira_issue(key)
    if not ev:
        return {"key": key, "error": "not found or not readable"}
    if dry_run:
        return {"key": key, "would_open": True, "title": ev["title"], "subsystems": ev["subsystems"]}
    case_id, result = open_case_from_event("jira", ev)
    return {"key": key, "case": case_id, "created": True,
            "assigned": [a.get("alias") for a in result.get("assigned", [])]}
