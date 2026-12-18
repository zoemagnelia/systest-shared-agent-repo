#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Correspondent Kit — per-team config loader.

One kit, many teams: the mechanism and the rules are identical for every team; only this small
config differs per install. Reads $CORRESPONDENT_CONFIG, else ~/.config/correspondent/team.toml,
and falls back to built-in defaults so an unconfigured install still runs (as jazz_band).

Stdlib only (tomllib, Python 3.11+).
"""
import os

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

CONFIG_PATH = os.path.expanduser(
    os.environ.get("CORRESPONDENT_CONFIG", "~/.config/correspondent/team.toml"))

_DEFAULTS = {
    "team": {
        "name": "jazz_band",
        "hub_url": "https://github.com/zoemagnelia/sys-test-shared-agent-repo.git",
    },
    "understudy": {
        "model": "claude-sonnet-5-5",
        "effort": "medium",
        "idle_timeout": "3h",
        "max_file_bytes": 2_000_000,
        "timeout": 300,
    },
    "sanitizer": {
        # Out-of-repo file of extra literal regexes (e.g. passphrases). Never hardcode secrets.
        "extra_patterns_file": "~/.config/correspondent/scrub.txt",
    },
}


def _merge(base, over):
    out = {k: dict(v) for k, v in base.items()}
    for sec, vals in (over or {}).items():
        out.setdefault(sec, {}).update(vals or {})
    return out


def load():
    data = {}
    if tomllib:
        try:
            with open(CONFIG_PATH, "rb") as f:
                data = tomllib.load(f)
        except OSError:
            pass
    return _merge(_DEFAULTS, data)


CFG = load()
OWNER       = CFG["team"]["name"]
HUB_URL     = CFG["team"]["hub_url"]
U_MODEL     = CFG["understudy"]["model"]
U_EFFORT    = CFG["understudy"]["effort"]
U_IDLE      = CFG["understudy"]["idle_timeout"]
U_MAXBYTES  = int(CFG["understudy"]["max_file_bytes"])
U_TIMEOUT   = int(CFG["understudy"]["timeout"])
EXTRA_SCRUB = os.path.expanduser(CFG["sanitizer"]["extra_patterns_file"])
