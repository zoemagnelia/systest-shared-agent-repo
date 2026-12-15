#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse jazz_band TODO.md queues into Investigation Board records.

Source of truth = each ~/jazz_band/roles/<role>/TODO.md plus the orchestrator
~/jazz_band/roles/TODO.md. Agents log both tasks Zoe queued AND investigations
they are actively working; an item's state is an optional [tag], accepted either before or after
the (date): [active], [awaiting closure], [blocked]. No [tag] = a plain queued task
(open), or, if the agent raised it, something needing Zoe (blocked). A checked
box [x] is always done.

Use load_items() from other code (the webapp imports this); run as a script to
print JSON to stdout for the cloud-artifact sync.
"""
import os, re, json, hashlib, calendar

ROOT = "/home/zoe.magnelia/jazz_band/roles"
ROLE_TO_AGENT = {
    "configuration-monitor": "stan",
    "motor_expert":          "cory",
    "ITL-instructor":        "charlie",
    "ITL-concierge":         "miles",
    "polarion_expert":       "duke",
    "power_network_expert":  "herbie",
    "lab_equipment_expert":  "dizzy",
}
LINE = re.compile(r"^- \[( |x|X)\]\s*(?:\[([^\]]+)\]\s*)?\(([^)]*)\)\s*(.*)$")
DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
BYRE = re.compile(r"by\s+([A-Za-z][A-Za-z.\-]*)")
TAG = re.compile(r"^\[([^\]]+)\]\s*(.*)$")

# status tag aliases
_TAG_STATUS = {
    "awaiting closure": "awaiting", "awaiting-closure": "awaiting", "awaiting": "awaiting",
    "active": "active", "in progress": "active", "in-progress": "active", "wip": "active",
    "blocked": "blocked", "waiting": "blocked", "waiting on zoe": "blocked",
    "open": "open", "done": "done",
}


def _ms(y, mo, d):
    return calendar.timegm((int(y), int(mo), int(d), 12, 0, 0, 0, 0, 0)) * 1000

def epoch_ms(s):
    m = DATE.search(s or "")
    return _ms(*m.groups()) if m else 0

def last_date_ms(s):
    ds = DATE.findall(s or "")
    return _ms(*ds[-1]) if ds else 0

def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip().lower()

def stable_id(agent, title):
    return "td-" + hashlib.sha1((agent + "|" + norm(title)).encode("utf-8")).hexdigest()[:12]

def is_template(paren, title):
    return ("YYYY-MM-DD" in (paren or "")) or ("<the task" in title) or ("<who>" in title) or ("<why" in title)


def parse_file(path, agent, source):
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except FileNotFoundError:
        return out
    for ln in lines:
        m = LINE.match(ln.rstrip())
        if not m:
            continue
        box, pre_tag, paren, rest = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        if is_template(paren, rest):
            continue
        done = box.lower() == "x"
        # optional [status] tag -- accepted either BEFORE or AFTER the (date) paren
        tag_status = None
        if pre_tag is not None:
            pt = pre_tag.strip().lower()
            if pt in _TAG_STATUS:
                tag_status = _TAG_STATUS[pt]
            else:
                # not a status tag -> keep the bracketed text as part of the content
                rest = "[" + pre_tag + "] " + rest
        tm = TAG.match(rest)
        if tm and tm.group(1).strip().lower() in _TAG_STATUS:
            if tag_status is None:
                tag_status = _TAG_STATUS[tm.group(1).strip().lower()]
            rest = tm.group(2).strip()
        parts = re.split(r"\s--\s", rest, maxsplit=1)
        title = parts[0].strip().rstrip(" -")
        notes = parts[1].strip() if len(parts) > 1 else ""
        if not title:
            continue
        by = BYRE.search(paren)
        raiser = (by.group(1).lower() if by else "zoe")
        raised_by = "zoe" if raiser.startswith("zoe") else "agent"
        if done:
            status = "done"
        elif tag_status and tag_status != "done":
            status = tag_status
        elif raised_by == "agent":
            status = "blocked"
        else:
            status = "open"
        if status == "blocked":
            action = notes or title
        else:
            action = ""
        created = epoch_ms(paren)
        updated = last_date_ms(paren) or created
        out.append({
            "id": stable_id(agent, title), "agent": agent, "title": title,
            "status": status, "priority": "normal", "action": action, "notes": notes,
            "raisedBy": raised_by, "created": created, "updated": updated, "source": source,
        })
    return out


def load_items():
    items, seen = [], set()
    for it in parse_file(os.path.join(ROOT, "TODO.md"), "zoe", "orchestrator"):
        if it["id"] not in seen:
            seen.add(it["id"]); items.append(it)
    for role, agent in ROLE_TO_AGENT.items():
        for it in parse_file(os.path.join(ROOT, role, "TODO.md"), agent, role):
            if it["id"] not in seen:
                seen.add(it["id"]); items.append(it)
    return items


if __name__ == "__main__":
    its = load_items()
    print(json.dumps({"items": its, "count": len(its)}, ensure_ascii=False, indent=2))
