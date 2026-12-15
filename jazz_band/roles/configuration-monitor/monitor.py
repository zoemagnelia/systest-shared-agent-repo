#!/usr/bin/env python3
"""Configuration monitor for the labs, backed by Jira Insight (Assets).

For each lab it pulls the "Inbound References" (the objects installed in the lab),
snapshots them, diffs against the previous snapshot to report config changes, and
produces naming-standardization SUGGESTIONS for parts that share a Model (treated
as the Part Number). It never writes to Jira.

Run:  python3 monitor.py
Reads the Jira PAT from ~/.config/jira/pat.txt (Bearer auth).
"""

import json
import os
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

BASE = "https://jira.na.joby.aero"
IQL_URL = BASE + "/rest/insight/1.0/iql/objects"
PAT_FILE = os.path.expanduser("~/.config/jira/pat.txt")
ROOT = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(ROOT, "state")
REPORTS_DIR = os.path.join(ROOT, "reports")
DASHBOARD_JSON = os.path.join(REPORTS_DIR, "dashboard.json")
CREATED_STATE = os.path.join(STATE_DIR, "suggestion_created.json")  # id -> first-proposed ISO
RUN_PERIOD_HOURS = 2  # cadence of the scheduled loop, for nextRunAt

LABS = [
    {"name": "ITL", "key": "AIR-6678", "v": 1},  # v=1 per Zoe (2026-12-02)
    {"name": "SCITL2", "key": "AIR-13220"},
    {"name": "SCITL1", "key": "AIR-10643"},
]

# Attributes compared when deciding whether an item "changed". Timestamps and the
# object key are recorded in the snapshot but excluded here to avoid noise.
IGNORE_FOR_DIFF = {"Created", "Updated", "Key"}

RESULT_PER_PAGE = 100
TIMEOUT = 60

# --- Databricks config source (ITL only; READ-ONLY) ------------------------
# The "system-lab-config-report" app is backed by this Unity Catalog table. Its
# web endpoint needs OAuth SSO (rejects a PAT), so we read the table directly via
# the SQL Statement Execution API, same durable pattern motor_expert uses.
DATABRICKS_HOST = "https://joby-aviation-main.cloud.databricks.com"
DATABRICKS_TOKEN_FILE = os.path.expanduser("~/.config/databricks/token.txt")
DATABRICKS_WAREHOUSE_ID = "47ea94a44c044503"  # Serverless Starter Warehouse
DATABRICKS_TABLE = "main.system_test.lab_config_history"
DATABRICKS_LAB_KEY = "AIR-6678"  # ITL only
# Databricks fields, namespaced "db:" so they never collide with Jira attrs.
# PER-ITEM fields vary by unit and are folded into each ITL item (diffed per item).
# LAB-WIDE fields are identical across all ITL items (1 distinct value), so they are
# attached to the ITL lab doc and diffed ONCE — a software update is one change row,
# not 415. (CPU/OS/Firmware/RAM exist in the table but are null for ITL; add when set.)
DATABRICKS_ITEM_FIELDS = ["FIN", "Status", "Rack", "Associated_Part"]
DATABRICKS_LAB_FIELDS = ["Software_Version", "Lab_Software"]
DATABRICKS_ARRAY_FIELDS = {"Associated_Part", "Lab_Software"}
LABCONFIG_STATE = os.path.join(STATE_DIR, "itl_labconfig.json")  # prev lab-wide db fields


def load_pat():
    with open(PAT_FILE) as fh:
        return fh.read().strip()


def api_get(url, pat):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + pat,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def attr_value(av):
    """Flatten one objectAttributeValue list into display strings."""
    out = []
    for v in av.get("objectAttributeValues", []):
        val = v.get("displayValue")
        if val is None:
            val = v.get("value")
        if val is None and v.get("referencedObject"):
            val = v["referencedObject"].get("label")
        if val is not None:
            out.append(val)
    return out


def fetch_lab_items(lab, pat):
    """Return {objectKey: {label, type, attrs}} for the lab's inbound references."""
    iql = 'object having outboundReferences(Key="%s")' % lab["key"]
    items = {}
    defs = {}
    page = 1
    while True:
        qs = urllib.parse.urlencode({
            "iql": iql,
            "page": page,
            "resultPerPage": RESULT_PER_PAGE,
            "includeAttributes": "true",
        })
        data = api_get(IQL_URL + "?" + qs, pat)
        for d in data.get("objectTypeAttributes", []):
            defs[d["id"]] = d.get("name", str(d["id"]))
        entries = data.get("objectEntries", [])
        for o in entries:
            attrs = {}
            for av in o.get("attributes", []):
                name = defs.get(av.get("objectTypeAttributeId"),
                                str(av.get("objectTypeAttributeId")))
                attrs[name] = attr_value(av)
            items[o["objectKey"]] = {
                "label": o.get("label"),
                "type": (o.get("objectType") or {}).get("name"),
                "attrs": attrs,
            }
        total_pages = data.get("pageSize", 1) or 1
        if page >= total_pages or not entries:
            break
        page += 1
    return items


def _databricks_post(path, payload, token):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(DATABRICKS_HOST + path, data=data, method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _databricks_get(path, token):
    req = urllib.request.Request(DATABRICKS_HOST + path,
                                 headers={"Authorization": "Bearer " + token,
                                          "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _db_field_values(raw, is_array):
    """Normalise one Databricks cell to a list of display strings, or None."""
    if raw is None:
        return None
    if is_array:
        vals = raw
        if isinstance(raw, str):
            try:
                vals = json.loads(raw)
            except Exception:
                vals = [raw]
        if not isinstance(vals, list):
            vals = [vals]
        vals = [str(x) for x in vals if x is not None and str(x) != ""]
        return vals or None
    return [str(raw)] if str(raw) != "" else None


def fetch_itl_databricks():
    """Return {"items": {objectKey: {"db:Field":[...]}}, "lab": {"db:Field":[...]}}.

    Per-item fields go in "items" (joined to Jira on the Insight object Key); lab-wide
    fields (identical across items) go in "lab". READ-ONLY (SELECT only). On ANY
    failure returns {"items": {}, "lab": {}} and logs, so a Databricks outage never
    fails the Jira-based run.
    """
    empty = {"items": {}, "lab": {}}
    try:
        token = open(DATABRICKS_TOKEN_FILE).read().strip()
    except OSError as e:
        sys.stderr.write("Databricks token unavailable: %s\n" % e)
        return empty
    cols = ["Key"] + DATABRICKS_ITEM_FIELDS + DATABRICKS_LAB_FIELDS
    sql = ("WITH latest AS (SELECT MAX(Snapshot_Timestamp) t FROM %s "
           "WHERE Lab_Key='%s') SELECT %s FROM %s c, latest l "
           "WHERE c.Lab_Key='%s' AND c.Snapshot_Timestamp=l.t" % (
               DATABRICKS_TABLE, DATABRICKS_LAB_KEY, ", ".join(cols),
               DATABRICKS_TABLE, DATABRICKS_LAB_KEY))
    try:
        resp = _databricks_post("/api/2.0/sql/statements", {
            "warehouse_id": DATABRICKS_WAREHOUSE_ID, "statement": sql,
            "wait_timeout": "50s", "disposition": "INLINE",
            "format": "JSON_ARRAY"}, token)
        sid = resp.get("statement_id")
        state = (resp.get("status") or {}).get("state")
        waited = 0
        while state in ("PENDING", "RUNNING") and sid and waited < 120:
            time.sleep(2)
            waited += 2
            resp = _databricks_get("/api/2.0/sql/statements/%s" % sid, token)
            state = (resp.get("status") or {}).get("state")
        if state != "SUCCEEDED":
            msg = ((resp.get("status") or {}).get("error") or {}).get("message", "")
            sys.stderr.write("Databricks query not SUCCEEDED (%s) %s\n" % (state, msg))
            return empty
        schema = ((resp.get("manifest") or {}).get("schema") or {}).get("columns") or []
        names = [c["name"] for c in schema] if schema else cols
        idx = {n: i for i, n in enumerate(names)}
        rows = (resp.get("result") or {}).get("data_array") or []
        items = {}
        lab = {}
        for r in rows:
            key = r[idx["Key"]] if "Key" in idx else None
            if not key:
                continue
            attrs = {}
            for f in DATABRICKS_ITEM_FIELDS:
                if f in idx:
                    v = _db_field_values(r[idx[f]], f in DATABRICKS_ARRAY_FIELDS)
                    if v is not None:
                        attrs["db:" + f] = v
            if attrs:
                items[key] = attrs
            # lab-wide fields are identical across items — capture the first non-null
            for f in DATABRICKS_LAB_FIELDS:
                dk = "db:" + f
                if dk not in lab and f in idx:
                    v = _db_field_values(r[idx[f]], f in DATABRICKS_ARRAY_FIELDS)
                    if v is not None:
                        lab[dk] = v
        return {"items": items, "lab": lab}
    except Exception as e:  # network/HTTP/JSON — fail soft
        sys.stderr.write("Databricks fetch failed: %s\n" % e)
        return empty


def compute_labconfig_changes(lab_attrs):
    """Diff lab-wide Databricks fields against the stored copy; persist the new one.

    Returns {"config": {field: [vals]}, "changes": [(field, old, new), ...]}. First-ever
    population (None -> value) is not reported. On a Databricks outage (empty lab_attrs)
    the previous config is kept for display and nothing is flagged.
    """
    prev = {}
    if os.path.exists(LABCONFIG_STATE):
        try:
            with open(LABCONFIG_STATE) as fh:
                prev = json.load(fh)
        except Exception:
            prev = {}
    if not lab_attrs:  # outage — keep last known, flag nothing
        return {"config": prev, "changes": []}
    changes = []
    for f in sorted(set(prev) | set(lab_attrs)):
        ov = prev.get(f)
        nv = lab_attrs.get(f)
        if ov != nv and ov is not None:
            changes.append((f, ov, nv))
    with open(LABCONFIG_STATE, "w") as fh:
        json.dump(lab_attrs, fh, indent=2, sort_keys=True)
    return {"config": lab_attrs, "changes": changes}


def first(vals):
    return vals[0] if vals else None


def diff_items(old, new):
    """Return (added, removed, changed) where changed maps key -> list of (attr, old, new)."""
    old_keys = set(old)
    new_keys = set(new)
    added = sorted(new_keys - old_keys)
    removed = sorted(old_keys - new_keys)
    changed = {}
    for k in sorted(new_keys & old_keys):
        oa = old[k].get("attrs", {})
        na = new[k].get("attrs", {})
        names = (set(oa) | set(na)) - IGNORE_FOR_DIFF
        deltas = []
        for n in sorted(names):
            ov = oa.get(n)
            nv = na.get(n)
            if ov == nv:
                continue
            # db:* fields are enrichment from Databricks. Don't report their first
            # appearance (None -> value): that fires once at rollout and for every
            # newly-installed item (already reported as "(installed)"). Only genuine
            # value changes (incl. a value being cleared) are config signals.
            if n.startswith("db:") and ov is None:
                continue
            deltas.append((n, ov, nv))
        if deltas:
            changed[k] = deltas
    return added, removed, changed


# --- Distinguishing-token model (Zoe, 2026-11-02) ---------------------------
# Tokens that mark a legitimately different unit/location/variant are PRESERVED
# and never collapsed; only the surrounding base-name formatting is standardized.
_DELIMS = {"-", "–", "—", "/", "|", ":", "+", "&"}
_COLOR_WORDS = {"blue", "green", "red", "yellow", "orange", "purple",
                "white", "black", "grey", "gray", "cyan", "magenta"}
_INDEX_WORDS = {"battery", "unit", "channel", "station", "position",
                "slot", "bay", "rack", "port", "node"}
_LOCATION_WORDS = {"dyno", "tilt", "vpa", "stbd", "starboard", "forward",
                   "aft", "transmitter", "receiver", "tx", "rx", "left", "right"}
# Non-location but legitimately-distinguishing tokens (length/role/type).
# Extend this set as new intentional variants appear.
_DISTINGUISHING_WORDS = {"maintenance", "veristand", "dual", "ethernet"}
# Part Numbers Zoe has ruled intentional — never raise a naming suggestion for them
# (their name differences are meaningful qualifiers, e.g. ETH_CAT6: "(VSC Ground)",
# "SCITL2 Emulator"). Extend as Zoe confirms more.
_SUPPRESS_PART_NUMBERS = {"ETH_CAT6"}
_STATION_RE = re.compile(r"^[A-Za-z]{1,5}\d+[A-Za-z]?$")   # C4, CVA2, HRR01, J4, V1
_MEASURE_RE = re.compile(r'^\d+(?:\.\d+)?(?:ft|m|cm|mm|in|v|a|w|hz|khz|mhz|kg|g|")$',
                         re.I)                              # 46FT, 10V, 20A


def _norm(s):
    """Normalize for comparison: collapse whitespace, case-fold."""
    return " ".join(s.split()).casefold()


def _clean_ws(s):
    return " ".join(s.split())


def _tokens(name):
    return _clean_ws(name.replace(",", " ")).split()


def _is_distinguishing(tok):
    t = tok.casefold()
    if t in _COLOR_WORDS or t in _INDEX_WORDS or t in _LOCATION_WORDS:
        return True
    if t in _DISTINGUISHING_WORDS:
        return True
    if tok.isdigit():
        return True
    return bool(_STATION_RE.match(tok) or _MEASURE_RE.match(tok))


def _base_tokens(name):
    """Name tokens with distinguishing tokens and lone delimiters removed, case-folded."""
    return tuple(t.casefold() for t in _tokens(name)
                 if t not in _DELIMS and not _is_distinguishing(t))


def _base_raw(name):
    """Base tokens preserving original case — for detecting casing drift."""
    return " ".join(t for t in _tokens(name)
                    if t not in _DELIMS and not _is_distinguishing(t))


def _pick_canonical(raws):
    """Most common whitespace-cleaned form."""
    return Counter(_clean_ws(r) for r in raws).most_common(1)[0][0]


def analyze_name_group(pairs):
    """Analyze Names across one Part-Number group under the generalized rule.

    Distinguishing tokens (locators + length/role/type) are preserved and never
    drive a suggestion on their own. Returns None (nothing to flag) or a dict:
      kind      - 'formatting'      same written name, differing case/whitespace
                  'format_template' differs only by distinguishing tokens, but the
                                    base-name formatting (case/whitespace) varies
                  'majority'        a base-name word difference; a minority deviates
                  'review'          a base-name word difference, no clear majority
      standard  - a suggested/exemplar name (None for 'review')
      variants  - {raw_value: count}
      deviators - [(object_key, raw_value)] items to clean up / align
    """
    present = [(k, v) for k, v in pairs if v not in (None, "")]
    n = len(present)
    if n < 2:
        return None
    raws = [v for _, v in present]
    raw_counts = Counter(raws)

    # 1) Same name everywhere except case/whitespace -> pure formatting.
    if len({_norm(v) for v in raws}) == 1:
        if len(raw_counts) == 1:
            return None
        standard = _pick_canonical(raws)
        deviators = [(k, v) for k, v in present if v != standard]
        return {"kind": "formatting", "standard": standard,
                "variants": dict(raw_counts), "deviators": deviators}

    # 2) Differ only by distinguishing tokens? (identical base names)
    bases = Counter(_base_tokens(v) for v in raws)
    if len(bases) == 1:
        base_raws = [(k, _base_raw(v)) for k, v in present]
        majority_base = Counter(b for _, b in base_raws).most_common(1)[0][0]
        deviators = [(k, v) for (k, v), (_, b) in zip(present, base_raws)
                     if v != _clean_ws(v) or b != majority_base]
        if not deviators:
            return None  # clean, purely distinguishing -> nothing to do
        # standard = the base-name form to standardize to (locator added per unit).
        return {"kind": "format_template", "standard": majority_base,
                "variants": dict(raw_counts), "deviators": deviators}

    # 3) Genuine base-name word difference — only flag when a clear majority base
    #    exists and a minority deviates. No clear majority (near-all-distinct or a
    #    balanced split) means an intentional per-unit/variant naming scheme -> skip.
    top_base, top_count = bases.most_common(1)[0]
    if top_count > n - top_count:
        maj_raws = [v for _, v in present if _base_tokens(v) == top_base]
        deviators = [(k, v) for k, v in present if _base_tokens(v) != top_base]
        return {"kind": "majority", "standard": _pick_canonical(maj_raws),
                "variants": dict(raw_counts), "deviators": deviators}
    return None


def naming_suggestions(items):
    """Group by Model (Part Number); flag Name inconsistencies within a group."""
    groups = defaultdict(list)
    for key, it in items.items():
        model = first(it["attrs"].get("Model", []))
        if model:
            groups[model].append(key)
    suggestions = []
    for model, keys in sorted(groups.items()):
        if len(keys) < 2 or model in _SUPPRESS_PART_NUMBERS:
            continue
        name_pairs = [(k, first(items[k]["attrs"].get("Name", []))) for k in sorted(keys)]
        name = analyze_name_group(name_pairs)
        if not name:
            continue
        suggestions.append({"model": model, "count": len(keys), "name": name})
    return suggestions


def write_report(stamp, per_lab):
    os.makedirs(REPORTS_DIR, exist_ok=True)
    lines = ["# Configuration Monitor Report", "", "Generated: %s UTC" % stamp, ""]
    for lab, info in per_lab.items():
        lines.append("## %s (%s)" % (lab, info["key"]))
        if info["baseline"]:
            lines.append("- Baseline established: %d items (no prior snapshot to diff)."
                         % info["count"])
        else:
            a, r, c = info["added"], info["removed"], info["changed"]
            lines.append("- Total items: %d" % info["count"])
            lines.append("- Changes since last run: %d added, %d removed, %d modified."
                         % (len(a), len(r), len(c)))
            if a:
                lines.append("")
                lines.append("### Added")
                for k in a:
                    lines.append("- %s — %s" % (k, info["items"][k]["label"]))
            if r:
                lines.append("")
                lines.append("### Removed")
                for k in r:
                    lines.append("- %s — %s" % (k, info["removed_labels"].get(k, "")))
            if c:
                lines.append("")
                lines.append("### Modified")
                for k, deltas in c.items():
                    lines.append("- %s — %s" % (k, info["items"][k]["label"]))
                    for n, ov, nv in deltas:
                        lines.append("    - %s: %r -> %r" % (n, ov, nv))
        sugg = info["suggestions"]
        lines.append("")
        lines.append("### Naming standardization suggestions (SUGGESTIONS ONLY)")
        if not sugg:
            lines.append("- None — names consistent across shared Models "
                         "(per-unit designator schemes are not flagged).")
        else:
            for s in sugg:
                lines.append("- Model `%s` (%d units):" % (s["model"], s["count"]))
                a = s["name"]
                kind = a["kind"]
                if kind == "review":
                    lines.append("    - Name: differs, no clear standard — review:")
                    for raw, cnt in sorted(a["variants"].items(),
                                           key=lambda x: (-x[1], str(x[0]))):
                        lines.append("        - %r x%d" % (raw, cnt))
                elif kind == "format_template":
                    lines.append("    - Name: normalize formatting only, keep each "
                                 "locator/variant (e.g. %r):" % a["standard"])
                    for k, v in a["deviators"]:
                        lines.append("        - %s: currently %r" % (k, v))
                else:  # formatting | majority
                    lines.append("    - Name: suggest %r (%s inconsistency)"
                                 % (a["standard"], kind))
                    for k, v in a["deviators"]:
                        lines.append("        - %s: currently %r" % (k, v))
        lines.append("")
    report = "\n".join(lines)
    path = os.path.join(REPORTS_DIR, "%s.md" % stamp.replace(":", "").replace(" ", "_"))
    with open(path, "w") as fh:
        fh.write(report)
    with open(os.path.join(REPORTS_DIR, "latest.md"), "w") as fh:
        fh.write(report)
    return path


def asset_url(lab):
    # Per-lab asset-page view. ITL is to move to v=1 pending Zoe's visual
    # confirmation that v=1 shows the same inbound set (set "v": 1 on its LABS entry).
    return "%s/secure/insight/assets/%s?v=%d" % (BASE, lab["key"], lab.get("v", 0))


def disp(v):
    """Render an attribute value (stored as a list) as a display string or None."""
    if v is None:
        return None
    if isinstance(v, list):
        return "; ".join(str(x) for x in v) if v else None
    return str(v)


def sanitize_doc_id(prefix, raw):
    safe = "".join(c if c.isalnum() or c in "_-.~:@+" else "_" for c in str(raw))
    return (prefix + safe)[:200]


def global_naming_suggestions(combined, item_lab, created_iso, created_map):
    """Aggregate naming suggestions per Model across all labs for the dashboard."""
    groups = defaultdict(list)
    for key, it in combined.items():
        model = first(it["attrs"].get("Model", []))
        if model:
            groups[model].append(key)
    out = []
    for model, keys in sorted(groups.items()):
        if len(keys) < 2 or model in _SUPPRESS_PART_NUMBERS:
            continue
        name_pairs = [(k, first(combined[k]["attrs"].get("Name", []))) for k in sorted(keys)]
        name = analyze_name_group(name_pairs)
        if not name:
            continue
        current_names = sorted({v for _, v in name_pairs if v})
        labs = sorted({item_lab.get(k) for k in keys if item_lab.get(k)})
        kind = name["kind"]
        suggested = name["standard"]
        if kind == "formatting":
            reason = "Name formatting varies (casing/whitespace); standardize the written form."
        elif kind == "format_template":
            reason = ("Same part in different locations/variants; normalize base-name "
                      "formatting only and keep each distinguishing token "
                      "(%d item(s) need cleanup)." % len(name["deviators"]))
        elif kind == "majority":
            reason = "Name differs from the majority for this Part Number; align the odd one(s)."
        else:
            reason = "Name differs with no clear standard — review."
        sid = sanitize_doc_id("sug-", model)
        # Preserve the first-proposed time across runs so unchanged suggestions
        # stay byte-identical (idempotent sync, no version churn).
        cid = created_map.get(sid) or created_iso
        created_map[sid] = cid
        out.append({
            "id": sid,
            "partNumber": model,
            "labs": labs,
            "currentNames": current_names,
            "suggestedName": suggested,
            "rationale": "%d units across %s; %s" % (
                len(keys), ", ".join(labs) or "?", reason),
            "status": "proposed",
            "createdAt": cid,
        })
    return out


def build_dashboard(per_lab, combined, item_lab, run_iso, next_iso, created_map, lab_db=None):
    """Assemble the dashboard payload written to reports/dashboard.json."""
    lab_db = lab_db or {}
    changes = []
    seq = 0
    cstamp = run_iso.replace("-", "").replace(":", "")
    for name, info in per_lab.items():
        lab = name
        for k in info["added"]:
            it = info["items"][k]
            seq += 1
            changes.append({
                "id": "chg-%s-%03d" % (cstamp, seq), "lab": lab,
                "item": it.get("label"), "partNumber": first(it["attrs"].get("Model", [])),
                "field": "(installed)", "oldValue": None,
                "newValue": it.get("label"), "detectedAt": run_iso})
        for k in info["removed"]:
            seq += 1
            changes.append({
                "id": "chg-%s-%03d" % (cstamp, seq), "lab": lab,
                "item": info["removed_labels"].get(k), "partNumber": None,
                "field": "(removed)", "oldValue": info["removed_labels"].get(k),
                "newValue": None, "detectedAt": run_iso})
        for k, deltas in info["changed"].items():
            it = info["items"][k]
            pn = first(it["attrs"].get("Model", []))
            for attr, ov, nv in deltas:
                seq += 1
                changes.append({
                    "id": "chg-%s-%03d" % (cstamp, seq), "lab": lab,
                    "item": it.get("label"), "partNumber": pn,
                    "field": attr, "oldValue": disp(ov), "newValue": disp(nv),
                    "detectedAt": run_iso})

    # Lab-wide Databricks config changes (one row each, never per-item).
    for lab_name, dbinfo in lab_db.items():
        for field, ov, nv in dbinfo.get("changes", []):
            seq += 1
            changes.append({
                "id": "chg-%s-%03d" % (cstamp, seq), "lab": lab_name,
                "item": "(lab config)", "partNumber": None,
                "field": field, "oldValue": disp(ov), "newValue": disp(nv),
                "detectedAt": run_iso})

    labs = []
    for lab in LABS:
        info = per_lab[lab["name"]]
        dbinfo = lab_db.get(lab["name"], {})
        csl = (len(info["added"]) + len(info["removed"]) + len(info["changed"])
               + len(dbinfo.get("changes", [])))
        doc = {
            "key": lab["name"], "name": lab["name"], "assetId": lab["key"],
            "assetUrl": asset_url(lab), "itemCount": info["count"],
            "status": "changes" if csl else "ok", "changesSinceLast": csl,
            "lastCheckedAt": run_iso}
        if dbinfo.get("config"):
            doc["config"] = dbinfo["config"]
        labs.append(doc)

    status = {
        "agentState": "idle", "lastRunAt": run_iso, "nextRunAt": next_iso,
        "host": socket.gethostname(), "labsMonitored": len(LABS),
        "updatedAt": run_iso}

    return {
        "status": status,
        "labs": labs,
        "changes": changes,
        "suggestions": global_naming_suggestions(combined, item_lab, run_iso, created_map),
    }


DB_DIR = os.path.join(REPORTS_DIR, "db")


def write_db_files(dashboard):
    """Write one JSON file per dashboard document, plus a manifest of doc ids.

    Lets the ArtifactData sync reference each document by file_path (so large
    payloads never pass through the conversation) and know exactly which ids
    exist this run (for upsert/delete reconciliation).
    """
    import shutil
    if os.path.isdir(DB_DIR):
        shutil.rmtree(DB_DIR)
    for sub in ("labs", "changes", "suggestions"):
        os.makedirs(os.path.join(DB_DIR, sub), exist_ok=True)

    def dump(path, obj):
        with open(path, "w") as fh:
            json.dump(obj, fh, indent=2, sort_keys=True)

    dump(os.path.join(DB_DIR, "meta_status.json"), dashboard["status"])
    manifest = {"labs": [], "changes": [], "suggestions": []}
    for l in dashboard["labs"]:
        dump(os.path.join(DB_DIR, "labs", l["key"] + ".json"), l)
        manifest["labs"].append(l["key"])
    for c in dashboard["changes"]:
        dump(os.path.join(DB_DIR, "changes", c["id"] + ".json"),
             {k: v for k, v in c.items() if k != "id"})
        manifest["changes"].append(c["id"])
    for s in dashboard["suggestions"]:
        dump(os.path.join(DB_DIR, "suggestions", s["id"] + ".json"),
             {k: v for k, v in s.items() if k != "id"})
        manifest["suggestions"].append(s["id"])
    dump(os.path.join(DB_DIR, "manifest.json"), manifest)
    return manifest


def main():
    pat = load_pat()
    os.makedirs(STATE_DIR, exist_ok=True)
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    run_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    next_iso = (now + timedelta(hours=RUN_PERIOD_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    per_lab = {}
    combined = {}
    item_lab = {}
    lab_db = {}  # lab-wide Databricks config + changes, per lab name
    for lab in LABS:
        state_path = os.path.join(STATE_DIR, lab["key"] + ".json")
        old = {}
        baseline = True
        if os.path.exists(state_path):
            with open(state_path) as fh:
                old = json.load(fh)
            baseline = False
        new = fetch_lab_items(lab, pat)
        if lab["key"] == DATABRICKS_LAB_KEY:
            db = fetch_itl_databricks()
            item_map = db.get("items", {})
            matched = 0
            for k, extra in item_map.items():
                if k in new:
                    new[k]["attrs"].update(extra)
                    matched += 1
            lab_db[lab["name"]] = compute_labconfig_changes(db.get("lab", {}))
            sys.stderr.write(
                "ITL Databricks enrichment: %d item rows, %d/%d matched; "
                "lab fields: %s; lab config changes: %d\n"
                % (len(item_map), matched, len(new), ",".join(sorted(db.get("lab", {}))),
                   len(lab_db[lab["name"]]["changes"])))
        added, removed, changed = diff_items(old, new)
        per_lab[lab["name"]] = {
            "key": lab["key"],
            "count": len(new),
            "baseline": baseline,
            "added": added,
            "removed": removed,
            "changed": changed,
            "removed_labels": {k: old[k].get("label") for k in removed},
            "items": new,
            "suggestions": naming_suggestions(new),
        }
        for k, it in new.items():
            combined[k] = it
            item_lab[k] = lab["name"]
        with open(state_path, "w") as fh:
            json.dump(new, fh, indent=2, sort_keys=True)
    path = write_report(stamp, per_lab)
    created_map = {}
    if os.path.exists(CREATED_STATE):
        with open(CREATED_STATE) as fh:
            created_map = json.load(fh)
    dashboard = build_dashboard(per_lab, combined, item_lab, run_iso, next_iso,
                                created_map, lab_db)
    # Keep only the ids still present this run, then persist first-proposed times.
    live_ids = {s["id"] for s in dashboard["suggestions"]}
    created_map = {k: v for k, v in created_map.items() if k in live_ids}
    with open(CREATED_STATE, "w") as fh:
        json.dump(created_map, fh, indent=2, sort_keys=True)
    with open(DASHBOARD_JSON, "w") as fh:
        json.dump(dashboard, fh, indent=2, sort_keys=True)
    write_db_files(dashboard)
    print("Report written: %s" % path)
    print("Dashboard data: %s (%d changes, %d suggestions)"
          % (DASHBOARD_JSON, len(dashboard["changes"]), len(dashboard["suggestions"])))
    print("DB docs: %s" % DB_DIR)
    for name, info in per_lab.items():
        if info["baseline"]:
            print("  %s: baseline %d items; %d naming suggestions"
                  % (name, info["count"], len(info["suggestions"])))
        else:
            print("  %s: %d items; +%d/-%d/~%d; %d naming suggestions"
                  % (name, info["count"], len(info["added"]), len(info["removed"]),
                     len(info["changed"]), len(info["suggestions"])))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        print("HTTP error %s: %s" % (e.code, e.reason), file=sys.stderr)
        sys.exit(1)
