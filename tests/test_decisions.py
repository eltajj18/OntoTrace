import pytest
from rdflib import Graph

from ontotrace.decisions import record_decision
from ontotrace.graph import OT, find_columns, find_problems, load_graph
from ontotrace.models import Column, Source, Table

CONCEPTS = """
@prefix ot:   <https://example.org/ontotrace#> .
@prefix ex:   <https://example.org/library#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Person a ot:Concept ; rdfs:label "Person number" .
ex:Member a ot:Concept ; rdfs:label "Member number" ; rdfs:subClassOf ex:Person .

ex:Register a ot:IdentifierScheme ; rdfs:label "Member register" .
"""


@pytest.fixture
def paths(tmp_path):
    concepts = tmp_path / "concepts.ttl"
    concepts.write_text(CONCEPTS, encoding="utf-8")
    return concepts, tmp_path / "decisions.ttl"


def decide(paths, status, label="Member number", scheme=None, column="borrower"):
    concepts, decisions = paths
    record_decision(decisions, load_graph(concepts), "loans", column, label, status, f"{status} by test", scheme)


def found(paths, label="Person number"):
    return [str(row.column) for row in find_columns(load_graph(*paths), label)]


def test_accepted_mapping_is_found_through_a_broader_concept(paths):
    assert found(paths) == []

    decide(paths, "approved")

    assert found(paths) == ["borrower"]


def test_rejected_mapping_is_not_found(paths):
    decide(paths, "rejected")

    assert found(paths) == []


def test_a_new_decision_replaces_the_old_one(paths):
    decide(paths, "approved", scheme="Member register")
    decide(paths, "rejected")
    decide(paths, "approved")

    graph = Graph().parse(paths[1], format="turtle")
    mapping = OT["decision-loans-borrower"]
    assert [str(s) for s in graph.objects(mapping, OT.status)] == ["approved"]
    assert graph.value(mapping, OT.scheme) is None  # the latest decision had no scheme


def test_scheme_is_recorded(paths):
    decide(paths, "approved", scheme="member REGISTER")

    row = find_columns(load_graph(*paths), "Member number")[0]
    assert str(row.schemeLabel) == "Member register"


def test_decisions_pass_the_mapping_checks(paths):
    decide(paths, "approved", scheme="Member register")
    source = Source("library.db", "sqlite", [Table("loans", [Column("borrower", "TEXT", True)], [])])

    assert find_problems(load_graph(*paths), source) == []


@pytest.mark.parametrize(
    ("label", "scheme", "message"),
    [("Planet", None, "concept"), ("Member number", "Galaxy", "scheme")],
)
def test_unknown_labels_are_refused_and_nothing_is_written(paths, label, scheme, message):
    with pytest.raises(ValueError, match=message):
        decide(paths, "approved", label=label, scheme=scheme)

    assert not paths[1].exists()


def test_load_graph_skips_files_that_do_not_exist_yet(paths):
    assert len(load_graph(*paths)) == len(load_graph(paths[0]))
