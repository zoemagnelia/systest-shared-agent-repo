#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Correspondent Kit — outbound sanitizer.

Scrubs token-shaped secrets from any text that crosses the team boundary or is written to the
audit log. NO secret VALUE is hardcoded here (that would both leak and trip the backup/mirror
scrub); extra literal patterns load from an out-of-repo file so plaintext secrets never live in
source control. Stdlib only.
"""
import re

# Token-shaped secrets, always scrubbed.
_TOKENS = [
    (re.compile(r"mcp_[A-Za-z0-9]{20,}"), "mcp_<REDACTED>"),
    (re.compile(r"Bearer [A-Za-z0-9._-]{8,}"), "Bearer <REDACTED>"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "<REDACTED>"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "<REDACTED>"),              # slack
    (re.compile(r"AKIA[0-9A-Z]{16}"), "<REDACTED>"),                         # aws key id
    (re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{6,}"), "<REDACTED-JWT>"),
]


def _extra(path):
    pats = []
    if not path:
        return pats
    try:
        with open(path, "r", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#"):
                    pats.append(re.compile(ln))
    except (OSError, re.error):
        pass
    return pats


def sanitize(s, extra_file=None):
    """Return s with token-shaped secrets (and any extra patterns) redacted."""
    for pat, rep in _TOKENS:
        s = pat.sub(rep, s)
    for pat in _extra(extra_file):
        s = pat.sub("<REDACTED>", s)
    return s
