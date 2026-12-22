import sqlite3
from pathlib import Path

OWNER_MATCH_SQL = """
SELECT COUNT(*),
       SUM(p.party_id IS NOT NULL),
       SUM(p.party_id IS NULL),
       COUNT(DISTINCT p.party_id)
FROM account_links AS l
LEFT JOIN crm_parties AS p ON p.party_id = l.party_ref
WHERE l.run_id = ? AND l.role = 'owner'
"""


def owner_match_stats(db_path, run_id):
    """Count owner links in one run that match a CRM party exactly. Returns counts only."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        total, matched, missing, distinct = conn.execute(OWNER_MATCH_SQL, (run_id,)).fetchone()
    finally:
        conn.close()

    return {
        "run_id": run_id,
        "owner_links": total or 0,
        "matched": matched or 0,
        "missing": missing or 0,
        "distinct_matched": distinct or 0
    }

# compare_runs(db_path, run_a, run_b) in runs.py calls owner_match_stats for both runs and returns them side by side, with the change in each count.
def compare_runs(db_path, run_a, run_b):
    stats_a = owner_match_stats(db_path, run_a)
    stats_b = owner_match_stats(db_path, run_b)

    comparison = {
        "run_a": stats_a,
        "run_b": stats_b,
        "changes": {
            "owner_links": stats_b["owner_links"] - stats_a["owner_links"],
            "matched": stats_b["matched"] - stats_a["matched"],
            "missing": stats_b["missing"] - stats_a["missing"],
            "distinct_matched": stats_b["distinct_matched"] - stats_a["distinct_matched"]
        }
    }

    return comparison