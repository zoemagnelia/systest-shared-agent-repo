#!/usr/bin/env bash
# sync_miles_sources.sh
# Mirror the ITL-concierge (Miles) source copies from the live agent files.
# Miles is a PUBLIC, webapp-facing, read-only agent. This script therefore:
#   - syncs ONLY an explicit allowlist (never "all files"), so deliberately
#     excluded files (e.g. power_network_expert/knowledge/network_findings.md,
#     which contains a secret) are never exposed;
#   - refuses to copy any file in which a known secret pattern appears, so a
#     secret that later lands in an allowlisted file cannot propagate to Miles;
#   - copies verbatim only when content actually changed (idempotent), and
#     never touches Miles-curated files (_available_diagrams.md, assets/,
#     CLAUDE.md, POLICY.md, ITL-concierge.md, MEMORY.md, TODO.md).
# Usage: sync_miles_sources.sh [--dry-run]
set -euo pipefail

ROOT=/home/zoe.magnelia/jazz_band/roles
SRC="$ROOT/ITL-concierge/sources"
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1

# Known secret VALUE patterns (extended regex). If any matches, the file is skipped.
SECRET_RE='<REDACTED>|RachelRests|Loop5!|mcp_8dbcc9|HRRPASS=|Hardware-Labs-Testing|BEGIN (RSA|OPENSSH|EC) PRIVATE KEY|xox[baprs]-|gh[pousr]_[A-Za-z0-9]{20,}'

# Allowlist: "<live path>::<dest filename in sources/>"
MANIFEST=(
  "$ROOT/configuration-monitor/MEMORY.md::configuration-monitor.MEMORY.md"
  "$ROOT/ITL-instructor/MEMORY.md::ITL-instructor.MEMORY.md"
  "$ROOT/lab_equipment_expert/MEMORY.md::lab_equipment_expert.MEMORY.md"
  "$ROOT/motor_expert/MEMORY.md::motor_expert.MEMORY.md"
  "$ROOT/polarion_expert/MEMORY.md::polarion_expert.MEMORY.md"
  "$ROOT/power_network_expert/MEMORY.md::power_network_expert.MEMORY.md"
  "$ROOT/motor_expert/knowledge/controls_sensors_plc.md::motor_expert.controls_sensors_plc.md"
  "$ROOT/motor_expert/knowledge/drives_power_electronics.md::motor_expert.drives_power_electronics.md"
  "$ROOT/motor_expert/knowledge/motors.md::motor_expert.motors.md"
  "$ROOT/motor_expert/knowledge/starting_protection.md::motor_expert.starting_protection.md"
  "$ROOT/power_network_expert/knowledge/esc_event_log_panels.md::power_network_expert.esc_event_log_panels.md"
  "$ROOT/power_network_expert/knowledge/network_dashboard.md::power_network_expert.network_dashboard.md"
  "$ROOT/power_network_expert/knowledge/network_dashboard_panels.md::power_network_expert.network_dashboard_panels.md"
  "$ROOT/power_network_expert/knowledge/network_primer.md::power_network_expert.network_primer.md"
  "$ROOT/power_network_expert/knowledge/network_telemetry_schema.md::power_network_expert.network_telemetry_schema.md"
  "$ROOT/ITL-instructor/training_material/itl_training.json::itl_training.json"
)
# INTENTIONALLY NOT SYNCED (require manual redaction / excluded for secrets):
#   ITL-instructor/reference/lab_itl_checklist.json -> sources/ITL-instructor.lab_itl_checklist.json
#     Live contains secret values (HRR password, '<REDACTED>'); Miles's copy is hand-redacted.
#     Update the redacted public copy by hand when the checklist changes. Do NOT verbatim-copy it.
#   power_network_expert/knowledge/network_findings.md -- contains a secret; never mirrored.

updated=0; unchanged=0; skipped_secret=0; missing=0
ts() { date "+%Y-%m-%d %H:%M:%S"; }
log() { echo "[$(ts)] $*"; }

log "miles-sync start (dry-run=$DRY) -> $SRC"
for entry in "${MANIFEST[@]}"; do
  live="${entry%%::*}"; dest="$SRC/${entry##*::}"
  if [ ! -f "$live" ]; then log "MISSING  live file: $live"; missing=$((missing+1)); continue; fi
  if grep -qE "$SECRET_RE" "$live"; then
    log "SKIP(secret)  $live  -- secret pattern present; NOT copied to public Miles"
    skipped_secret=$((skipped_secret+1)); continue
  fi
  if [ -f "$dest" ] && cmp -s "$live" "$dest"; then
    unchanged=$((unchanged+1)); continue
  fi
  if [ "$DRY" = "1" ]; then
    log "WOULD-UPDATE  ${entry##*::}"
  else
    cp -- "$live" "$dest"
    log "UPDATED  ${entry##*::}"
  fi
  updated=$((updated+1))
done
log "miles-sync done: updated=$updated unchanged=$unchanged skipped_secret=$skipped_secret missing=$missing"
# Non-zero exit if a secret was blocked, so a cron wrapper can alert.
[ "$skipped_secret" -eq 0 ]
