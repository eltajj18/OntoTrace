import sqlite3
from pathlib import Path
import shutil
import tempfile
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


def preview_repair(db_path, run_id):
    # Check for collisions in the CRM parties after stripping leading zeros
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        collision_count = conn.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT LTRIM(party_id, '0') AS stripped_id
                FROM crm_parties
                GROUP BY stripped_id
                HAVING COUNT(*) > 1
            ) AS collisions
        """).fetchone()[0]
    finally:
        conn.close()

    if collision_count > 0:
        return {"safe": False, "collisions": collision_count,"reason": f"{collision_count} group(s) of CRM party IDs become identical without leading zeros, so stripping them could merge different parties."}


    with tempfile.TemporaryDirectory() as tmpdirname:
        temp_db_path = Path(tmpdirname) / Path(db_path).name
        shutil.copy(db_path, temp_db_path)

        # Strip leading zeros from party_ref for the specified run_id in the temporary copy
        temp_conn = sqlite3.connect(temp_db_path)
        try:
            temp_conn.execute("""
                UPDATE account_links
                SET party_ref = LTRIM(party_ref, '0')
                WHERE run_id = ? AND role = 'owner'
            """, (run_id,))
            temp_conn.commit()
        finally:
            temp_conn.close()

        # Get the stats after the fix on the temporary copy
        after_fix_stats = owner_match_stats(temp_db_path, run_id)

    return {
        "safe": True,
        "collisions": 0,
        "reason": "No CRM party IDs collide without leading zeros. Preview made on a temporary copy.",
        "after_fix": after_fix_stats,
    }


def list_runs(db_path):
    """The run IDs in the incident database, in order. Read-only."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute("SELECT DISTINCT run_id FROM account_links ORDER BY run_id").fetchall()
    finally:
        conn.close()
    return [run_id for (run_id,) in rows]
