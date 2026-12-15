#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal read-only Jira Data Center REST client for Quincy.

Reads a Personal Access Token from disk AT RUNTIME (never hardcoded, logged, or
printed) and issues POST /rest/api/2/search. This is the SAME auth method
configuration-monitor (Stan) uses against https://jira.na.joby.aero. Read-only:
only the search endpoint is implemented.

Stdlib only.
"""
import json, os, urllib.request, urllib.error


def _load_pat(path):
    """Load the bearer PAT from disk. Never returned to callers verbatim beyond the
    Authorization header; never logged."""
    with open(os.path.expanduser(path), "r") as f:
        tok = f.read().strip()
    if not tok:
        raise RuntimeError("Jira PAT file is empty: %s" % path)
    return tok


def search(base_url, pat_path, jql, fields, max_results=50, start_at=0, timeout=30):
    """POST a JQL search; return the parsed JSON dict {total,startAt,maxResults,issues[]}.
    `fields` may be a comma string or a list."""
    token = _load_pat(pat_path)
    if isinstance(fields, str):
        fields = [f.strip() for f in fields.split(",") if f.strip()]
    body = json.dumps({
        "jql": jql,
        "fields": fields,
        "maxResults": int(max_results),
        "startAt": int(start_at),
    }).encode("utf-8")
    url = base_url.rstrip("/") + "/rest/api/2/search"
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # Surface status without leaking the token (never in the header echo)
        detail = ""
        try:
            detail = e.read().decode("utf-8")[:300]
        except Exception:
            pass
        raise RuntimeError("Jira search HTTP %s: %s" % (e.code, detail))
