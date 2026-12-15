#!/usr/bin/env bash
# Quincy cron tick — one autonomous pass.
# NOT installed in cron yet. Enable only when Zoe says so (see README.md).
set -euo pipefail
cd /home/zoe.magnelia/jazz_band/tools/quincy
exec /usr/bin/python3 quincy.py run --live \
  >> /home/zoe.magnelia/jazz_band/tools/quincy/tick.log 2>&1
