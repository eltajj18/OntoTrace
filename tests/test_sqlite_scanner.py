import sqlite3

import pytest

from ontotrace.connectors.sqlite import scan_sqlite


def test_scans_unfamiliar_schema(tmp_path):
    db_path = tmp_path / "weather.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE readings (
            station TEXT,
            day     TEXT,
            rain_mm REAL,
            PRIMARY KEY (station, day)
        );
        CREATE TABLE alerts (
            alert_id INTEGER PRIMARY KEY,
            station  TEXT,
            day      TEXT,
            FOREIGN KEY (station, day) REFERENCES readings (station, day)
        );
        """
    )
    conn.close()

    source = scan_sqlite(db_path)
    tables = {table.name: table for table in source.tables}

    assert set(tables) == {"readings", "alerts"}

    key_positions = {c.name: c.primary_key_position for c in tables["readings"].columns}
    assert key_positions == {"station": 1, "day": 2, "rain_mm": None}

    # A two-column key must stay one foreign key, not become two
    assert len(tables["alerts"].foreign_keys) == 1
    foreign_key = tables["alerts"].foreign_keys[0]
    assert foreign_key.local_column_names == ["station", "day"]
    assert foreign_key.target_table == "readings"
    assert foreign_key.target_column_names == ["station", "day"]
    assert foreign_key.origin == "declared"


def test_missing_file_raises_and_is_not_created(tmp_path):
    db_path = tmp_path / "missing.db"

    with pytest.raises(sqlite3.OperationalError):
        scan_sqlite(db_path)

    assert not db_path.exists()
