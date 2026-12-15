#!/usr/bin/env bash
# validate-report.sh — shared validity check for a Lab Project Manager report,
# used by BOTH the cron path (run-activity-cycle.sh) and any manual/ad-hoc
# regeneration (run this by hand after writing lab-activity.md before calling it done).
# See lab-team#y09b: a prior version of this check let a non-report chat reply
# through because it only checked "contains [STATUS] somewhere" / matched against
# the wrong text; this version is deliberately stricter and self-testable.
#
# Usage: validate-report.sh <file-or-text-on-stdin>
#   - Reads the REPORT BODY (not a wrapped page with a "# lab-activity.md — updated..."
#     metadata header prepended — pass the raw report text/variable, same as $REPORT
#     in run-activity-cycle.sh).
#   - Exit 0 = looks like a real report. Exit 1 = rejected, reason on stderr.
#
# Checks:
#   1. The FIRST non-empty line starts with literal "[STATUS]" (anchored, not "contains").
#   2. At least 3 of the 5 fleet lab names (scitl1, scitl2, critl, itl1, mcl) appear
#      in the body — a real per-lab report is dense with per-lab rows; a chat reply
#      or delivery-error string is not.
set -euo pipefail

if [ "${1:-}" = "--self-test" ]; then
  echo "[STATUS] fake good report" > /tmp/.validate-report-selftest-good.txt
  { echo "scitl1: ok"; echo "scitl2: ok"; echo "critl: ok"; echo "itl1: ok"; echo "mcl: ok"; } >> /tmp/.validate-report-selftest-good.txt
  echo "Both dashboard pages are fixed and current." > /tmp/.validate-report-selftest-bad.txt
  echo "not a report, no lab names, no [STATUS] prefix" >> /tmp/.validate-report-selftest-bad.txt
  pass=1
  if "$0" /tmp/.validate-report-selftest-good.txt >/tmp/.vr-good.out 2>&1; then
    echo "SELF-TEST: good report correctly ACCEPTED"
  else
    echo "SELF-TEST FAIL: good report was rejected: $(cat /tmp/.vr-good.out)"; pass=0
  fi
  if "$0" /tmp/.validate-report-selftest-bad.txt >/tmp/.vr-bad.out 2>&1; then
    echo "SELF-TEST FAIL: bad report was ACCEPTED (should have been rejected)"; pass=0
  else
    echo "SELF-TEST: bad report correctly REJECTED — reason: $(cat /tmp/.vr-bad.out)"
  fi
  rm -f /tmp/.validate-report-selftest-good.txt /tmp/.validate-report-selftest-bad.txt /tmp/.vr-good.out /tmp/.vr-bad.out
  [ "$pass" -eq 1 ] && { echo "SELF-TEST: ALL PASS"; exit 0; } || { echo "SELF-TEST: FAILED"; exit 1; }
fi

if [ -n "${1:-}" ]; then
  BODY="$(cat "$1")"
else
  BODY="$(cat)"
fi

FIRST_LINE="$(printf '%s\n' "$BODY" | grep -v '^[[:space:]]*$' | head -1)"
case "$FIRST_LINE" in
  '[STATUS]'*) : ;;
  *) echo "REJECTED: first non-empty line does not start with [STATUS] (got: ${FIRST_LINE:0:60})" >&2; exit 1 ;;
esac

LAB_HITS=0
for lab in scitl1 scitl2 critl itl1 mcl; do
  if printf '%s' "$BODY" | grep -qi "$lab"; then
    LAB_HITS=$((LAB_HITS + 1))
  fi
done
if [ "$LAB_HITS" -lt 3 ]; then
  echo "REJECTED: only $LAB_HITS/5 lab names mentioned (need >=3) — doesn't look like a per-lab report" >&2
  exit 1
fi

exit 0
