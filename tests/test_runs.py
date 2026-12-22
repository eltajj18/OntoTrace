import sqlite3
from pathlib import Path

import pytest

from ontotrace.runs import compare_runs, owner_match_stats, preview_repair

INCIDENT_DIR = Path(__file__).parent.parent / "demo" / "incident"
INCIDENT_SQL = INCIDENT_DIR / "incident.sql"
NEGATIVE_SQL = INCIDENT_DIR / "negative.sql"


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "incident.db"
    conn = sqlite3.connect(path)
    conn.executescript(INCIDENT_SQL.read_text())
    conn.close()
    return path


def test_healthy_run(db_path):
    assert owner_match_stats(db_path, "run_1") == {
        "run_id": "run_1",
        "owner_links": 4,
        "matched": 4,
        "missing": 0,
        "distinct_matched": 3,
    }


def test_changed_run_loses_padded_ids(db_path):
    stats = owner_match_stats(db_path, "run_2")

    assert (stats["matched"], stats["missing"], stats["distinct_matched"]) == (2, 2, 1)


def test_non_owner_links_are_ignored(db_path):
    # Each run has 5 links, but A1 -> 102 is a non-owner link. If it were counted,
    # 102 would still look matched in run_2 and the drop would be hidden.
    conn = sqlite3.connect(db_path)
    (links,) = conn.execute("SELECT COUNT(*) FROM account_links WHERE run_id = 'run_2'").fetchone()
    conn.close()

    stats = owner_match_stats(db_path, "run_2")

    assert links == 5
    assert stats["owner_links"] == 4
    assert stats["distinct_matched"] == 1


def test_unknown_run_gives_zeros(db_path):
    stats = owner_match_stats(db_path, "run_9")

    assert (stats["owner_links"], stats["matched"], stats["missing"]) == (0, 0, 0)


def test_does_not_change_the_database(db_path):
    before = db_path.read_bytes()

    owner_match_stats(db_path, "run_1")

    assert db_path.read_bytes() == before


def test_missing_database_is_not_created(tmp_path):
    path = tmp_path / "missing.db"

    with pytest.raises(sqlite3.OperationalError):
        owner_match_stats(path, "run_1")

    assert not path.exists()


def test_compare_shows_what_changed_between_runs(db_path):
    comparison = compare_runs(db_path, "run_1", "run_2")

    assert comparison["run_a"]["run_id"] == "run_1"
    assert comparison["run_b"]["run_id"] == "run_2"
    assert comparison["changes"] == {"owner_links": 0, "matched": -2, "missing": 2, "distinct_matched": -2}


def test_comparing_a_run_with_itself_shows_no_change(db_path):
    changes = compare_runs(db_path, "run_2", "run_2")["changes"]

    assert set(changes.values()) == {0}


@pytest.fixture
def negative_db_path(db_path):
    # Same data, plus 00101 as a separate, valid CRM party
    conn = sqlite3.connect(db_path)
    conn.executescript(NEGATIVE_SQL.read_text())
    conn.close()
    return db_path


def test_safe_repair_restores_the_matches(db_path):
    preview = preview_repair(db_path, "run_2")

    assert preview["safe"] is True
    assert preview["collisions"] == 0
    after = preview["after_fix"]
    assert (after["matched"], after["missing"], after["distinct_matched"]) == (4, 0, 3)


def test_repair_is_refused_when_it_would_merge_parties(negative_db_path):
    preview = preview_repair(negative_db_path, "run_2")

    assert preview["safe"] is False
    assert preview["collisions"] == 1
    assert "after_fix" not in preview
    assert "merge" in preview["reason"]


@pytest.mark.parametrize("run_id", ["run_1", "run_2"])
def test_preview_never_changes_the_original(db_path, run_id):
    before = db_path.read_bytes()

    preview_repair(db_path, run_id)

    assert db_path.read_bytes() == before
    assert owner_match_stats(db_path, "run_2")["matched"] == 2  # the raw input still has the padded IDs

