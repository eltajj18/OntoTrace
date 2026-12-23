"""OntoTrace web interface.

Run from the project folder with:
    streamlit run src/ontotrace/app.py

Every screen reads the same files as the command line. Only the review buttons
on the Onboard screen write anything, and they write only to the decisions file.
"""

import contextlib
import io
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from rdflib import RDF, RDFS

from ontotrace.agent import run_agent
from ontotrace.catalogue import build_entries, load_notes, search_entries
from ontotrace.connectors.sqlite import scan_sqlite
from ontotrace.decisions import record_decision
from ontotrace.graph import OT, find_columns, find_problems, load_graph
from ontotrace.joins import check_join
from ontotrace.lineage import depends_on, depends_on_upstream
from ontotrace.models import column_exists
from ontotrace.profiling import profile_join
from ontotrace.runs import compare_runs, list_runs, preview_repair
from ontotrace.suggest import suggest_mappings
from ontotrace.tools import Context


# ---------- helpers ----------

def exists(path):
    return bool(path) and Path(path).exists()


def labels_of(graph, kind):
    return sorted(str(graph.value(item, RDFS.label)) for item in graph.subjects(RDF.type, kind))


def all_columns(source):
    return [f"{table.name}.{column.name}" for table in source.tables for column in table.columns]


def show_rows(rows, empty_message):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info(empty_message)


def missing_files(**paths):
    """Show a warning for each required file that does not exist. Returns True if any are missing."""
    missing = [name for name, path in paths.items() if not exists(path)]
    for name in missing:
        st.warning(f"The {name} file was not found: {paths[name] or '(not set)'}. Check the sidebar.")
    return bool(missing)


# ---------- page ----------

st.set_page_config(page_title="OntoTrace", layout="wide")
st.title("OntoTrace")
st.caption("Find, understand and safely combine data. Demo data is synthetic.")

with st.sidebar:
    st.header("Banking source")
    db_path = st.text_input("Database", "demo/banking/demo.db")
    notes_path = st.text_input("Catalogue notes", "demo/banking/catalogue.toml")
    concepts_path = st.text_input("Concepts", "demo/banking/concepts.ttl")
    decisions_path = st.text_input("Review decisions", "demo/banking/decisions.ttl")

    st.header("Incident source")
    incident_db = st.text_input("Incident database", "demo/incident/incident.db")
    lineage_path = st.text_input("Lineage", "demo/incident/lineage.ttl")

discover, onboard, investigate, ask = st.tabs(["Discover", "Onboard a field", "Investigate a change", "Ask"])


# ---------- 1. Discover ----------

with discover:
    st.subheader("Find data")
    if not missing_files(database=db_path, notes=notes_path):
        source = scan_sqlite(db_path)
        entries = build_entries(source, load_notes(notes_path))

        by_words, by_concept = st.columns(2)

        with by_words:
            query = st.text_input("Search by words", "date", help="Matches column names, descriptions and business terms.")
            matches = search_entries(entries, query) if query else []
            show_rows(
                [
                    {
                        "column": f"{e.table}.{e.column}",
                        "type": e.type,
                        "description": e.description or "missing",
                        "grain": e.grain or "missing",
                    }
                    for e in matches
                ],
                "No columns match those words.",
            )

        with by_concept:
            graph = load_graph(concepts_path, decisions_path)
            concept_labels = labels_of(graph, OT.Concept)
            if concept_labels:
                default = concept_labels.index("Party identifier") if "Party identifier" in concept_labels else 0
                label = st.selectbox(
                    "Search by business concept", concept_labels, index=default,
                    help="Includes narrower concepts. Uses approved mappings only.",
                )
                show_rows(
                    [
                        {
                            "column": f"{row.table}.{row.column}",
                            "concept": str(row.conceptLabel),
                            "ID scheme": str(row.schemeLabel) if row.schemeLabel else "not recorded",
                            "evidence": str(row.evidence),
                        }
                        for row in find_columns(graph, label)
                    ],
                    "No approved columns for this concept yet.",
                )
            else:
                st.info("No concepts found. Check the concepts file in the sidebar.")

        undocumented = [f"{e.table}.{e.column}" for e in entries if e.description is None]
        if undocumented:
            with st.expander(f"Columns without a description ({len(undocumented)})"):
                st.write(", ".join(undocumented))

        problems = find_problems(load_graph(concepts_path, decisions_path), source)
        if problems:
            with st.expander(f"Problems in the mappings ({len(problems)})"):
                for problem in problems:
                    st.write(f"- {problem}")


# ---------- 2. Onboard a field ----------

with onboard:
    st.subheader("Review suggested mappings")
    if not missing_files(database=db_path, notes=notes_path, concepts=concepts_path):
        source = scan_sqlite(db_path)
        entries = build_entries(source, load_notes(notes_path))
        graph = load_graph(concepts_path, decisions_path)
        concepts_only = load_graph(concepts_path)

        suggestions = suggest_mappings(entries, graph)
        if not suggestions:
            st.success("No open suggestions: every column with matching words already has a decision.")

        scheme_labels = ["(not recorded)"] + labels_of(concepts_only, OT.IdentifierScheme)
        for s in suggestions:
            column = f"{s['table']}.{s['column']}"
            with st.container(border=True):
                st.markdown(f"**{column}** → **{s['concept']}**?")
                st.caption(f"Evidence: shares {', '.join(s['shared'])} with the concept label.")
                scheme = st.selectbox("ID scheme to record if accepted", scheme_labels, key=f"scheme-{column}")
                accept, reject = st.columns(2)
                if accept.button("Accept", key=f"accept-{column}", type="primary"):
                    record_decision(
                        decisions_path, concepts_only, s["table"], s["column"], s["concept"],
                        "approved", "Accepted by a reviewer.",
                        None if scheme == "(not recorded)" else scheme,
                    )
                    st.rerun()
                if reject.button("Reject", key=f"reject-{column}"):
                    record_decision(
                        decisions_path, concepts_only, s["table"], s["column"], s["concept"],
                        "rejected", "Rejected by a reviewer.",
                    )
                    st.rerun()

        st.subheader("Check a join")
        columns = all_columns(source)
        left_col, right_col = st.columns(2)
        left = left_col.selectbox("Left column", columns, index=columns.index("crm_contacts.client_ref") if "crm_contacts.client_ref" in columns else 0)
        right = right_col.selectbox("Right column", columns, index=columns.index("customers.customer_id") if "customers.customer_id" in columns else 0)
        if st.button("Check join"):
            if column_exists(source, left) and column_exists(source, right):
                status, reason = check_join(graph, left, right)
                profile = profile_join(db_path, left, right)
                shown = {"compatible": st.success, "blocked": st.error}.get(status, st.warning)
                shown(f"**{status}**: {reason}")
                st.write(
                    f"Matched {profile['matched']} of {profile['rows_with_value']} rows with a value. "
                    f"Cardinality: {profile['cardinality']}."
                )


# ---------- 3. Investigate a change ----------

with investigate:
    st.subheader("Compare two runs")
    if not missing_files(**{"incident database": incident_db}):
        runs = list_runs(incident_db)
        if len(runs) < 2:
            st.info("The incident database needs at least two runs to compare.")
        else:
            before_col, after_col = st.columns(2)
            run_a = before_col.selectbox("Earlier run", runs, index=0)
            run_b = after_col.selectbox("Later run", runs, index=len(runs) - 1)

            comparison = compare_runs(incident_db, run_a, run_b)
            counts = ["owner_links", "matched", "missing", "distinct_matched"]
            st.dataframe(
                pd.DataFrame(
                    {
                        "count": counts,
                        run_a: [comparison["run_a"][c] for c in counts],
                        run_b: [comparison["run_b"][c] for c in counts],
                        "change": [comparison["changes"][c] for c in counts],
                    }
                ),
                hide_index=True,
            )

            if exists(lineage_path):
                lineage = load_graph(lineage_path)
                metrics = labels_of(lineage, OT.Metric)
                metric = st.selectbox("Metric to trace", metrics, index=metrics.index("Matched owner count") if "Matched owner count" in metrics else 0)
                built_from, affects = st.columns(2)
                with built_from:
                    st.markdown("**Built from**")
                    show_rows(depends_on_upstream(lineage, metric), "Nothing upstream is recorded.")
                with affects:
                    st.markdown("**Affects**")
                    show_rows(depends_on(lineage, metric), "Nothing depends on this metric.")
            else:
                st.warning("No lineage file, so the step and affected reports can't be traced.")

            st.subheader("Preview a repair")
            st.caption("Strips leading zeros from owner references on a temporary copy. The database is never changed.")
            if st.button(f"Preview repair for {run_b}"):
                preview = preview_repair(incident_db, run_b)
                if preview["safe"]:
                    after = preview["after_fix"]
                    st.success(preview["reason"])
                    st.write(
                        f"After the fix: {after['matched']} of {after['owner_links']} owner links matched, "
                        f"{after['distinct_matched']} distinct owners."
                    )
                else:
                    st.error(f"Refused: {preview['reason']}")


# ---------- 4. Ask ----------

with ask:
    st.subheader("Ask in plain language")
    st.caption("Calls the Claude API, which is billed per use. The model sees metadata and counts only.")

    target = st.radio("Ask about", ["Banking source", "Incident source"], horizontal=True)
    question = st.text_area("Question", "Can I join crm_contacts.client_ref to customers.customer_id?")

    if st.button("Ask Claude"):
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:
            pass

        if not os.environ.get("ANTHROPIC_API_KEY"):
            st.error("No ANTHROPIC_API_KEY found. Add it to .env, or install the llm extra.")
        else:
            from ontotrace.llm import AnthropicModel

            if target == "Banking source":
                context = Context(db_path, notes_path, concepts_path, decisions_path)
            else:
                context = Context(incident_db, lineage_path=lineage_path)

            trace = io.StringIO()
            with st.spinner("Claude is working..."), contextlib.redirect_stdout(trace):
                try:
                    answer = run_agent(question, AnthropicModel(), context)
                except Exception as e:  # show API errors instead of a blank page
                    answer = f"The request failed: {type(e).__name__}: {e}"

            st.markdown(answer)
            with st.expander("Tool calls"):
                st.code(trace.getvalue() or "No tools were used.")
