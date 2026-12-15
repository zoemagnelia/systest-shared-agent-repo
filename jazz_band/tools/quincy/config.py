#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quincy orchestrator — shared config (paths, roster, constants).

Stdlib only. The orchestrator ("Quincy Jones") sits above the jazz_band SMEs:
it triages events into cases, routes work to SMEs, tracks the case lifecycle,
and — only on Zoe's recorded sign-off — promotes confirmed findings to SME
memory. See the Agent Architecture doc for the full design.
"""
import os

JAZZ = "/home/zoe.magnelia/jazz_band"
ROLES = os.path.join(JAZZ, "roles")
CASES = os.path.join(JAZZ, "cases")
INDEX = os.path.join(CASES, "index.json")
SOURCES = os.path.join(CASES, "_sources.json")
BOARD = os.path.join(CASES, "board.json")   # webapp Case Board view, auto-regenerated on every case change

OWNER = "zoe.magnelia"          # the one approver; by_uid on any approval must equal this
TZ = "-08:00"                   # ITL is PST (UTC-8); all case times carry an explicit offset

# role -> human alias (jazz theme)
ROLE_TO_ALIAS = {
    "configuration-monitor": "Stan Getz",
    "motor_expert":          "Cory Wong",
    "ITL-instructor":        "Charlie Parker",
    "ITL-concierge":         "Miles Davis",
    "polarion_expert":       "Duke Ellington",
    "power_network_expert":  "Herbie Hancock",
    "lab_equipment_expert":  "Dizzy Gillespie",
}

# role -> agent-deck session id (for dispatch). Filled from `agent-deck list`.
ROLE_TO_DECK = {
    "motor_expert":          "99a26241-1796084514",
    "lab_equipment_expert":  "65ffda16-1796770709",
    "polarion_expert":       "c82f8b6a-1796317802",
    "power_network_expert":  "b86ce058-1796331085",
    "configuration-monitor": "00a845a0-1793313964",
    # ITL-* added as dispatch needs them
}

# lifecycle
CASE_STATUSES = {
    "open", "investigating", "awaiting_approval", "closed",
    "blocked", "deferred", "reopened",
}
# who may drive each transition (documentation / guard reference)
ZOE_ONLY_TRANSITIONS = {"deferred", "reopened"}  # + approve-to-close (via approval record)

FINDING_STATUSES = {"draft", "confirmed", "superseded"}
TASK_STATUSES = {"queued", "dispatched", "returned", "blocked"}
GATES = {"memory_promotion", "public", "ambiguous_write", "close", "dismiss"}
APPROVAL_DECISIONS = {"approve", "reject", "revise"}

ID_RE = r"^CASE-\d{8}-[A-Z0-9][A-Z0-9-]*$"

# ---- event ingestion (Polarion via the MCP gateway) ----
POLARION_PROJECT = "S4SYSV"
# work-item types that are triage-worthy events (tunable). Everything else
# (generic content, verifications, etc.) is ignored.
POLARION_EVENT_TYPES = ["testrun", "defect", "incidentreport"]
POLARION_QUERY_LIMIT = 100

# --- Jira event source (on-prem Jira Data Center via PAT; same method as Stan) ---
# Reads the bearer PAT at runtime from JIRA_PAT_PATH (never hardcoded/printed).
# DISABLED until JIRA_PROJECTS is non-empty -> fetch_jira returns [] (safe no-op).
JIRA_BASE_URL = "https://jira.na.joby.aero"
JIRA_PAT_PATH = "~/.config/jira/pat.txt"
JIRA_PROJECTS = []                            # unused when JIRA_SCOPE_JQL is set
JIRA_SCOPE_JQL = '"Epic Link" in (CST-16275, CST-24224, IFPCS-1784)'  # the 3 ITL/IFPCS epics
                                               # JIRA_PROJECTS/JIRA_EVENT_TYPES construction,
                                               # e.g. '"Epic Link" in (CST-16275, CST-24224)'
JIRA_EVENT_TYPES = []                          # [] = ALL child types (Zoe: ingest all, investigate on ask)
JIRA_QUERY_LIMIT = 50                          # page size (startAt pagination)
JIRA_EXTRA_JQL = ""                            # optional extra AND-clause, e.g. 'labels = itl'
POLARION_AUTOINGEST = False                    # Zoe's rule (2026-12-14): NO auto-opened investigations.
                                               # The cron NEVER opens a Polarion case on its own; Quincy
                                               # opens one only when Zoe asks (events --source polarion --live).
JIRA_AUTOINGEST = False                        # Zoe's rule: Jira is ON-DEMAND. The cron NEVER auto-opens
                                               # Jira cases; Quincy opens one only when Zoe asks
                                               # (jira-scan to browse, jira-open <KEY> to investigate).


