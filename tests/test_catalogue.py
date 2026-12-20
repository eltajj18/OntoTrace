import pytest

from ontotrace.catalogue import build_entries, load_notes, search_entries
from ontotrace.models import Column, Source, Table

NOTES = """
[readings]
description = "Measurements from weather stations."
grain = "One row per station per day."

[readings.columns.obs_dt]
description = "When the measurement was taken."
terms = ["date", "day"]

[readings.columns.rain_mm]
description = "Rainfall in millimetres."
terms = ["precipitation"]
"""


@pytest.fixture
def entries(tmp_path):
    notes_path = tmp_path / "notes.toml"
    notes_path.write_text(NOTES, encoding="utf-8")

    source = Source(
        location="weather.db",
        type="sqlite",
        tables=[
            Table(
                name="readings",
                columns=[
                    Column("obs_dt", "TEXT", False),
                    Column("rain_mm", "REAL", True),
                    Column("county_code", "TEXT", True),
                ],
                foreign_keys=[],
            ),
            Table(name="stations", columns=[Column("station_id", "TEXT", False)], foreign_keys=[]),
        ],
    )
    return build_entries(source, load_notes(notes_path))


def found(entries, query):
    return [f"{entry.table}.{entry.column}" for entry in search_entries(entries, query)]


def test_entry_combines_scan_and_notes(entries):
    entry = entries[0]

    assert (entry.source, entry.table, entry.column) == ("weather.db", "readings", "obs_dt")
    assert entry.type == "TEXT"
    assert entry.description == "When the measurement was taken."
    assert entry.grain == "One row per station per day."


def test_columns_without_notes_are_kept(entries):
    undocumented = [entry.column for entry in entries if entry.description is None]

    assert undocumented == ["county_code", "station_id"]


def test_term_finds_column_with_a_different_name(entries):
    assert found(entries, "precipitation") == ["readings.rain_mm"]


def test_search_ignores_case(entries):
    assert found(entries, "DATE") == ["readings.obs_dt"]


def test_query_words_can_match_across_fields(entries):
    # "obs" is in the name, "measurement" in the description, "date" in the terms
    assert found(entries, "obs measurement date") == ["readings.obs_dt"]


def test_every_query_word_must_match(entries):
    assert found(entries, "precipitation date") == []


def test_search_matches_whole_words_only(entries):
    # "count" is inside "county" but is a different word
    assert found(entries, "count") == []
    assert found(entries, "county") == ["readings.county_code"]


def test_query_without_words_finds_nothing(entries):
    assert found(entries, "!!!") == []
