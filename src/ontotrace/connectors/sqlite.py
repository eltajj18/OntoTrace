#Returns a source
"""Build the read-only address with Path(path).resolve().as_uri() + "?mode=ro", and connect with uri=True. This handles the spaces in your folder path.
Get table names from sqlite_master, skipping names that start with sqlite_, which are SQLite's own.
For each table, SELECT * FROM pragma_table_info(?) returns position, name, type, not-null flag, default and primary key position.
The not-null flag is the opposite of your nullable. A primary key position of 0 means "not in the key", so store None."""


def scan_sqlite(path):
    from pathlib import Path
    import sqlite3

    from ontotrace.models import Column, ForeignKey, Table, Source

    # Build the read-only address with Path(path).resolve().as_uri() + "?mode=ro", and connect with uri=True. This handles the spaces in your folder path.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    cursor = conn.cursor()

    # Get table names from sqlite_master, skipping names that start with sqlite_, which are SQLite's own.
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    table_names = [row[0] for row in cursor.fetchall() if not row[0].startswith("sqlite_")]

    tables = []
    for table_name in table_names:
        # For each table, SELECT * FROM pragma_table_info(?) returns position, name, type, not-null flag, default and primary key position.
        cursor.execute("SELECT * FROM pragma_table_info(?)", (table_name,))
        columns_info = cursor.fetchall()
        columns = []
        for col in columns_info:
            position, name, data_type, not_null_flag, default_value, primary_key_position = col
            nullable = not not_null_flag  # The not-null flag is the opposite of your nullable.
            primary_key_position = primary_key_position if primary_key_position != 0 else None  # A primary key position of 0 means "not in the key", so store None.
            columns.append(Column(name=name, data_type=data_type, nullable=nullable, primary_key_position=primary_key_position))

        # One row per column, so group rows that belong to the same key
        cursor.execute("SELECT * FROM pragma_foreign_key_list(?)", (table_name,))
        rows = sorted(cursor.fetchall(), key=lambda row: (row[0], row[1]))

        groups = {}
        for id_, seq, target_table, from_col, to_col, *_ in rows:
            groups.setdefault(id_, []).append((target_table, from_col, to_col))

        foreign_keys = []
        for group in groups.values():
            target_table = group[0][0]
            local_columns = [from_col for _, from_col, _ in group]
            target_columns = [to_col for _, _, to_col in group]
            if None in target_columns:
                # No target column declared: it means the target's primary key
                cursor.execute(
                    "SELECT name FROM pragma_table_info(?) WHERE pk > 0 ORDER BY pk",
                    (target_table,),
                )
                target_columns = [row[0] for row in cursor.fetchall()]
            foreign_keys.append(ForeignKey(local_columns, target_table, target_columns))

        tables.append(Table(name=table_name, columns=columns, foreign_keys=foreign_keys))

    conn.close()
    return Source(location=path, type="sqlite", tables=tables)
