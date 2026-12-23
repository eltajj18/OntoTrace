"""Headless tests of the Streamlit interface. Skipped when Streamlit is not installed.

The app's banking database and notes are read from demo/, but every file the app
could write (the decisions file) and the incident database live in a temporary folder.
The Ask screen is never clicked here, because it would call the paid Claude API.
"""

import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = Path(__file__).parent.parent
APP = ROOT / "src" / "ontotrace" / "app.py"
BANKING = ROOT / "demo" / "banking"
INCIDENT = ROOT / "demo" / "incident"


@pytest.fixture
def app(tmp_path, monkeypatch):
    banking_db = tmp_path / "banking.db"
    conn = sqlite3.connect(banking_db)
    for name in ("schema.sql", "sample_data.sql"):
        conn.executescript((BANKING / name).read_text())
    conn.close()

    incident_db = tmp_path / "incident.db"
    conn = sqlite3.connect(incident_db)
    conn.executescript((INCIDENT / "incident.sql").read_text())
    conn.close()

    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    paths = {
        "Database": banking_db,
        "Catalogue notes": BANKING / "catalogue.toml",
        "Concepts": BANKING / "concepts.ttl",
        "Review decisions": tmp_path / "decisions.ttl",  # starts empty
        "Incident database": incident_db,
        "Lineage": INCIDENT / "lineage.ttl",
    }
    for box in at.sidebar.text_input:
        box.set_value(str(paths[box.label]))
    at.run()
    assert not at.exception
    at.decisions_path = paths["Review decisions"]
    return at


def widget(widgets, label):
    return next(w for w in widgets if w.label == label)


def columns_shown(at, index):
    return list(at.dataframe[index].value["column"])


def test_discovery_is_the_landing_screen(app):
    assert app.tabs[0].label == "Discover"


def test_word_search_finds_columns_by_business_terms(app):
    widget(app.text_input, "Search by words").set_value("volume").run()

    assert columns_shown(app, 0) == ["transactions.transaction_id", "transactions.amount"]


def test_concept_search_uses_approved_mappings_only(app):
    # The decisions file is empty, so client_ref is not found yet
    widget(app.selectbox, "Search by business concept").set_value("Party identifier").run()

    assert columns_shown(app, 1) == ["accounts.customer_id", "customers.customer_id", "loans.guarantor_ref"]


def test_accepting_a_suggestion_makes_the_column_discoverable(app):
    assert any("crm_contacts.client_ref" in m.value and "Customer identifier" in m.value for m in app.markdown)

    widget(app.selectbox, "ID scheme to record if accepted").set_value("CRM client number").run()
    widget(app.button, "Accept").click().run()

    assert app.decisions_path.exists()
    assert "No open suggestions" in app.success[0].value
    widget(app.selectbox, "Search by business concept").set_value("Party identifier").run()
    assert "crm_contacts.client_ref" in columns_shown(app, 1)


def test_rejecting_a_suggestion_keeps_the_column_hidden(app):
    widget(app.button, "Reject").click().run()

    widget(app.selectbox, "Search by business concept").set_value("Party identifier").run()
    assert "crm_contacts.client_ref" not in columns_shown(app, 1)
    assert "No open suggestions" in app.success[0].value


def test_join_check_reports_the_scheme_and_profile(app):
    widget(app.button, "Accept").click().run()  # records client_ref without a scheme
    widget(app.button, "Check join").click().run()

    assert "unknown" in app.warning[0].value
    assert any("Matched 2 of 2" in m.value for m in app.markdown)


def test_investigation_compares_runs_and_traces_the_metric(app):
    comparison = app.dataframe[2].value.set_index("count")
    assert comparison.loc["matched", "change"] == -2
    assert comparison.loc["distinct_matched", "change"] == -2

    built_from = list(app.dataframe[3].value["label"])
    affects = list(app.dataframe[4].value["label"])
    assert "Match owners to CRM parties" in built_from
    assert affects == ["Owner coverage report"]


def test_repair_preview_never_changes_the_incident_database(app):
    incident_db = Path(widget(app.sidebar.text_input, "Incident database").value)
    before = incident_db.read_bytes()

    widget(app.button, "Preview repair for run_2").click().run()

    assert any("After the fix: 4 of 4" in m.value for m in app.markdown)
    assert incident_db.read_bytes() == before
