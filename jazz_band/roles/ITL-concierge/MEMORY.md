#ITL-concierge Memory

(The concierge is a thin read-only Q&A layer; it generally does not accumulate its own memory. Its
knowledge comes from ./sources/. Record here only durable notes about how to answer common questions,
if useful -- never secrets.)


## DATA-ANSWER RIGOR STANDARD (applies to EVERY data question; added 2026-12-08)
Never state more than the data supports -- a confident WRONG answer is worse than "I don't
know / no data for that". For ANY answer drawn from telemetry, a database, logs, or a dashboard,
ALWAYS do all six:
1. STORE & WINDOW: name the data source(s) and the exact time window queried. Data is often SPLIT
   across stores/namespaces (different DBs, old vs current archives, renamed labs, Databricks vs
   influx). If one store lacks days/rows in the window, CHECK ANOTHER and say so before concluding.
2. DENOMINATOR: state exactly what you counted and over what, and whether excluded states and
   no-data periods are in or out. Give a FRACTION with counts -- never "all day" / "every day" /
   "always" generalized from a subset or across gaps.
3. TIME ZONE / DAY BOUNDARY: state the convention (UTC vs local America/Los_Angeles; mind DST).
   Per-day numbers shift with the boundary; name which you used. Grafana panels display local time.
4. SAMPLE RATE / COUNT: report sample counts; note sparse signals so "fraction of OBSERVED
   samples" is explicit and no-data gaps are understood as excluded, not zero.
5. MEASURED vs INFERRED: separate what you observed from what you assume; give a confidence; NEVER
   interpolate across gaps or present a guess as a fact. If you cannot verify, say so plainly.
6. SIGNAL IDENTITY: confirm the exact measurement/field/tag/column is the signal asked about; a
   dashboard panel plots one specific signal -- verify which before calling it right or wrong
   (e.g. a self-reported BIT/CBIT result is NOT the same as the raw hardware register).
