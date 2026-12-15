#!/usr/bin/env python3
"""s4sysv-releases.py — map USID -> real release DATE from the Joby docs release pages.

For each distinct build_tag in the S4SYSV store, fetch
https://docs.az.joby.aero/releases/<tag>/index.html and read its authoritative
USID / Date / RELEASE_BUILD_ID / SHA fields. Writes webroot/s4sysv-releases.json:
  { updated, by_usid: { <usid>: {released, tag, sha} }, by_tag: {<tag>: released} }
so the dashboard can sort software builds by actual release date. READ-ONLY (GETs only).
"""
import os, re, sys, json, sqlite3, datetime, urllib.request

HOME = os.path.expanduser("~")
STORE = os.environ.get("S4SYSV_DB", os.path.join(HOME, "lab-team/s4sysv-store.db"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4sysv_terms as TERMS
import s4sysv_scope as SCOPE
OUT = TERMS.out_path("s4sysv-releases.json")
BASE = "https://docs.az.joby.aero/releases/{}/index.html"


def field(html, label):
    m = re.search(r"<strong>\s*" + re.escape(label) + r"\s*:?\s*</strong>\s*(?:<[^>]+>)*\s*([^<]{1,60})", html)
    return m.group(1).strip() if m else None


def fetch(tag):
    try:
        req = urllib.request.Request(BASE.format(tag), headers={"User-Agent": "s4sysv-releases"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:                                    # noqa: BLE001
        return None


def main():
    tags = [r[0] for r in sqlite3.connect(STORE).execute(
        "SELECT DISTINCT build_tag FROM builds WHERE build_tag IS NOT NULL AND build_tag != '' AND " + SCOPE.keep_builds())]
    by_usid, by_tag, miss = {}, {}, []
    for tag in tags:
        h = fetch(tag)
        if not h:
            miss.append(tag); continue
        usid = field(h, "USID"); date = field(h, "Date")
        rbid = field(h, "RELEASE_BUILD_ID"); sha = field(h, "SHA")
        if date and re.match(r"\d{4}-\d{2}-\d{2}", date):
            by_tag[tag] = date
            if usid:
                prev = by_usid.get(usid)            # keep EARLIEST date = first release of that software
                if (not prev) or date < prev["released"]:
                    by_usid[usid] = {"released": date, "tag": rbid or tag, "sha": sha}
        else:
            miss.append(tag)
    doc = {"updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "tags_checked": len(tags), "tags_resolved": len(by_tag),
           "missing": miss, "by_usid": by_usid, "by_tag": by_tag}
    json.dump(doc, open(OUT, "w"), indent=2)
    print("tags=%d resolved=%d usids_dated=%d missing=%s" % (len(tags), len(by_tag), len(by_usid), miss))


main()
