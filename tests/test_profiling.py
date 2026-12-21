import sqlite3

import pytest

from ontotrace.profiling import profile_join


@pytest.fixture
def db_path(tmp_path):
    # Libraries and loans: L1 has two loans, L9 is unknown, one loan has no library
    path = tmp_path / "library.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE libraries (library_code TEXT PRIMARY KEY);
        CREATE TABLE book_loans (loan_no INTEGER PRIMARY KEY, library_code TEXT);
        CREATE TABLE "branch list" ("group" TEXT);

        INSERT INTO libraries VALUES ('L1'), ('L2');
        INSERT INTO book_loans VALUES (1, 'L1'), (2, 'L1'), (3, 'L9'), (4, NULL);
        INSERT INTO "branch list" VALUES ('L1'), ('L1'), ('L2');
        """
    )
    conn.close()
    return path


def test_counts_rows_with_a_value_and_matches(db_path):
    profile = profile_join(db_path, "book_loans.library_code", "libraries.library_code")

    assert profile["rows_with_value"] == 3  # the NULL row has nothing to join
    assert profile["matched"] == 2  # L9 has no partner


def test_many_to_one(db_path):
    profile = profile_join(db_path, "book_loans.library_code", "libraries.library_code")

    assert profile["left_repeats"] is True
    assert profile["right_unique"] is True
    assert profile["cardinality"] == "many-to-one"


def test_matches_are_not_multiplied_by_a_repeating_right_side(db_path):
    # L1 appears twice in book_loans, but each library is counted once
    profile = profile_join(db_path, "libraries.library_code", "book_loans.library_code")

    assert profile["rows_with_value"] == 2
    assert profile["matched"] == 1
    assert profile["cardinality"] == "one-to-many"


def test_one_to_one(db_path):
    profile = profile_join(db_path, "libraries.library_code", "libraries.library_code")

    assert profile["cardinality"] == "one-to-one"


def test_many_to_many_and_names_that_need_quoting(db_path):
    profile = profile_join(db_path, "book_loans.library_code", "branch list.group")

    assert profile["matched"] == 2
    assert profile["cardinality"] == "many-to-many"


def test_does_not_change_the_database(db_path):
    before = db_path.read_bytes()

    profile_join(db_path, "book_loans.library_code", "libraries.library_code")

    assert db_path.read_bytes() == before


def test_missing_database_is_not_created(tmp_path):
    path = tmp_path / "missing.db"

    with pytest.raises(sqlite3.OperationalError):
        profile_join(path, "a.b", "c.d")

    assert not path.exists()
