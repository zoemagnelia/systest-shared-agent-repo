"""s4sysv_scope.py - which software versions the S4SYSV dashboard data covers (one toggle).

The store (s4sysv-store.db) keeps EVERY build; the exclusion is applied at COMPUTE time only, by every script that writes
webroot/*.json. To fold a software version back in, drop its tag prefix from EXCLUDE_SOFTWARE_TAGS (empty tuple = all
builds) and re-run the pipeline; nothing in the store needs touching.

Builds whose build_tag is still NULL (not yet enriched) or is not an `s4tc-v*` tag are kept: they can't be attributed.
"""

EXCLUDE_SOFTWARE_TAGS = ("s4tc-v5",)      # v5 blocked out for now: dataset = v3 + v4


def tag_like(col="build_tag"):
    """SQL predicate that is true for a build_tag in an excluded software version; None when nothing is excluded."""
    if not EXCLUDE_SOFTWARE_TAGS:
        return None
    return "(" + " OR ".join("%s LIKE '%s%%'" % (col, t.replace("'", "''")) for t in EXCLUDE_SOFTWARE_TAGS) + ")"


def keep_builds(col="build_id"):
    """SQL predicate: `col` (a build_id column of builds/results) belongs to an INCLUDED software version. For a plain
    `results` query, which does not join builds, so excluded builds' rows cannot leak in. '1' when nothing is excluded."""
    p = tag_like()
    return "1" if p is None else "%s NOT IN (SELECT build_id FROM builds WHERE %s)" % (col, p)


def excluded_build_ids(db):
    p = tag_like()
    return set() if p is None else {r[0] for r in db.execute("SELECT build_id FROM builds WHERE " + p)}
