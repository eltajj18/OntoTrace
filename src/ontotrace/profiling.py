import sqlite3
from pathlib import Path

def profile_join(db_path, left, right):
    left_table, left_column = left.split(".", 1)
    right_table, right_column = right.split(".", 1)

    lt, lc = f'"{left_table}"', f'"{left_column}"'
    rt, rc = f'"{right_table}"', f'"{right_column}"'

    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    cursor = conn.cursor()

    # Count rows with a value in the left column
    cursor.execute(f"SELECT COUNT(*) FROM {lt} WHERE {lc} IS NOT NULL")
    rows_with_value = cursor.fetchone()[0]

    # Count matched rows
    cursor.execute(f"""
        SELECT COUNT(*)
        FROM {lt} AS l
        WHERE l.{lc} IS NOT NULL
            AND EXISTS (SELECT 1 FROM {rt} AS r WHERE r.{rc} = l.{lc})
    """)
    matched_rows = cursor.fetchone()[0]

    # Check if left values repeat
    cursor.execute(f"""
        SELECT COUNT(DISTINCT {lc}) < COUNT({lc})
        FROM {lt}
        WHERE {lc} IS NOT NULL
    """)
    left_repeats = cursor.fetchone()[0]

    # Check if right values are unique
    cursor.execute(f"""
        SELECT COUNT(DISTINCT {rc}) = COUNT({rc})
        FROM {rt}
        WHERE {rc} IS NOT NULL
    """)
    right_unique = cursor.fetchone()[0]

    conn.close()
    left_cardinality = "many" if left_repeats else "one"
    right_cardinality = "one" if right_unique else "many"

    
    return {
        "rows_with_value": rows_with_value,
        "matched": matched_rows,
        "left_repeats": bool(left_repeats),
        "right_unique": bool(right_unique),
        "cardinality": f"{left_cardinality}-to-{right_cardinality}",
    }