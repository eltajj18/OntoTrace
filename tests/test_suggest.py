from rdflib import Graph

from ontotrace.catalogue import Entry
from ontotrace.suggest import suggest_mappings

CONCEPTS = """
@prefix ot:   <https://example.org/ontotrace#> .
@prefix ex:   <https://example.org/library#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Member a ot:Concept ; rdfs:label "Member number" .
ex:Branch a ot:Concept ; rdfs:label "Branch code" .

ex:map-members a ot:Mapping ;
    ot:table "members" ; ot:column "member_no" ; ot:concept ex:Member ;
    ot:status "approved" ; ot:evidence "Primary key." .

ex:map-rejected a ot:Mapping ;
    ot:table "visits" ; ot:column "visit_no" ; ot:concept ex:Member ;
    ot:status "rejected" ; ot:evidence "Not a member." .
"""


def entry(table, column, description=None, terms=()):
    return Entry("library.db", table, column, "TEXT", description, list(terms), None)


def suggest(*entries):
    return suggest_mappings(list(entries), Graph().parse(data=CONCEPTS, format="turtle"))


def test_suggests_the_concept_with_most_shared_words():
    suggestions = suggest(entry("loans", "borrower", "The member who borrowed.", ["member", "number"]))

    assert suggestions == [
        {"table": "loans", "column": "borrower", "concept": "Member number", "shared": ["member", "number"]}
    ]


def test_column_name_alone_can_match():
    suggestions = suggest(entry("stock", "branch_code"))

    assert [s["concept"] for s in suggestions] == ["Branch code"]


def test_no_shared_words_gives_no_suggestion():
    assert suggest(entry("loans", "due_on", "When the book is due back.")) == []


def test_mapped_columns_are_not_suggested_again():
    # One mapping is approved and one is rejected; both count as decided
    assert suggest(entry("members", "member_no"), entry("visits", "visit_no", terms=["member"])) == []


def test_same_column_name_in_an_unmapped_table_is_still_suggested():
    suggestions = suggest(entry("loans", "member_no"))

    assert [(s["table"], s["concept"]) for s in suggestions] == [("loans", "Member number")]
