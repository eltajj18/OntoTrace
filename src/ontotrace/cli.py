import argparse
from ontotrace.connectors.sqlite import scan_sqlite
import sqlite3

def main():
    parser = argparse.ArgumentParser(description="Scan a SQLite database and output its schema.")
    parser.add_argument("db_path", help="Path to the SQLite database file")
    args = parser.parse_args()

    try:
        source = scan_sqlite(args.db_path)
    except sqlite3.Error as e:
        print(f"Error scanning database: {e}")
        exit(1)
    
    for table in source.tables:
        print(table.name)
        for column in table.columns:
            pk_marker = " (PK)" if column.primary_key_position is not None else ""
            print(f"  {column.name}: {column.data_type}{pk_marker}")
        if table.foreign_keys:
            print("  Foreign Keys:")
            for fk in table.foreign_keys:
                local = ", ".join(fk.local_column_names)
                target = ", ".join(fk.target_column_names)
                print(f"    {local} -> {fk.target_table}({target})")
if __name__ == "__main__":
    main()