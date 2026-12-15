#!/usr/bin/env python3

"""Shared TeamCity credential loader for the analytics POC (stdlib only).

Reuses the same file teamcity-queue.py reads (~/lab-team/teamcity.env), not
a local .env -- one source of truth for the TeamCity token. Real process env
vars still win over the file, matching the reference project's env.py.
"""
import os

_ENV_PATH = os.path.join(os.path.expanduser("~"), "lab-team", "teamcity.env")

KNOWN_KEYS = ("TEAMCITY_URL", "TEAMCITY_TOKEN")


def load_env(path=None):
    path = path or _ENV_PATH
    env = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"')
    for k in KNOWN_KEYS:
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env
