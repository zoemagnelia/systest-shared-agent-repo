#!/usr/bin/env bash
# regenerate webroot/databricks-tables.json (schema + LIVE row counts) for the dashboard Databricks tab
cd "$HOME/lab-team" || exit 1
set -a; . secrets/extra-secrets.env 2>/dev/null; set +a
exec /usr/bin/python3 databricks-tables.py
