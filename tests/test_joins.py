import pytest
from rdflib import Graph

from ontotrace.joins import check_join, find_scheme

# Two shipping systems number ports independently
CONCEPTS = """
@prefix ot:   <https://example.org/ontotrace#> .
@prefix ex:   <https://example.org/shipping#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:PortCode a ot:Concept ; rdfs:label "Port code" .

ex:HarbourRegister a ot:IdentifierScheme ; rdfs:label "Harbour register" .
ex:CarrierList a ot:IdentifierScheme ; rdfs:label "Carrier port list" .

ex:map-ports a ot:Mapping ;
    ot:table "ports" ; ot:column "port_code" ; ot:concept ex:PortCode ;
    ot:scheme ex:HarbourRegister ; ot:status "approved" ; ot:evidence "Primary key." .

ex:map-voyages a ot:Mapping ;
    ot:table "voyages" ; ot:column "origin_port" ; ot:concept ex:PortCode ;
    ot:scheme ex:HarbourRegister ; ot:status "approved" ; ot:evidence "Declared foreign key." .

ex:map-carriers a ot:Mapping ;
    ot:table "carrier_routes" ; ot:column "port_ref" ; ot:concept ex:PortCode ;
    ot:scheme ex:CarrierList ; ot:status "approved" ; ot:evidence "Supplier documentation." .

ex:map-berths a ot:Mapping ;
    ot:table "berths" ; ot:column "port_code" ; ot:concept ex:PortCode ;
    ot:status "approved" ; ot:evidence "Column name." .

ex:map-guess a ot:Mapping ;
    ot:table "voyages" ; ot:column "dest_port" ; ot:concept ex:PortCode ;
    ot:scheme ex:HarbourRegister ; ot:status "proposed" ; ot:evidence "Guess." .
"""


@pytest.fixture
def graph():
    return Graph().parse(data=CONCEPTS, format="turtle")


def label(graph, scheme):
    return str(graph.value(scheme, graph.namespace_manager.expand_curie("rdfs:label")))


def test_finds_the_scheme_of_an_approved_mapping(graph):
    assert label(graph, find_scheme(graph, "carrier_routes", "port_ref")) == "Carrier port list"


def test_same_column_name_in_another_table_is_not_confused(graph):
    # "port_code" exists in ports (with a scheme) and berths (without one)
    assert find_scheme(graph, "ports", "port_code") is not None
    assert find_scheme(graph, "berths", "port_code") is None


def test_proposed_mapping_gives_no_scheme(graph):
    assert find_scheme(graph, "voyages", "dest_port") is None


def test_unmapped_column_gives_no_scheme(graph):
    assert find_scheme(graph, "ports", "country") is None


def test_same_scheme_is_compatible(graph):
    answer, reason = check_join(graph, "voyages.origin_port", "ports.port_code")

    assert answer == "compatible"
    assert "Harbour register" in reason


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("carrier_routes.port_ref", "ports.port_code"),
        ("ports.port_code", "carrier_routes.port_ref"),
    ],
)
def test_different_schemes_are_blocked_in_either_order(graph, left, right):
    answer, reason = check_join(graph, left, right)

    assert answer == "blocked"
    assert "Harbour register" in reason and "Carrier port list" in reason


@pytest.mark.parametrize(
    ("left", "right", "missing"),
    [
        ("berths.port_code", "ports.port_code", "berths.port_code"),
        ("ports.port_code", "berths.port_code", "berths.port_code"),
        ("voyages.dest_port", "ports.port_code", "voyages.dest_port"),
    ],
)
def test_missing_scheme_is_unknown_and_named(graph, left, right, missing):
    answer, reason = check_join(graph, left, right)

    assert answer == "unknown"
    assert missing in reason


def test_two_missing_schemes_are_unknown_not_compatible(graph):
    answer, _ = check_join(graph, "berths.port_code", "voyages.dest_port")

    assert answer == "unknown"


def test_name_without_a_table_raises_value_error(graph):
    with pytest.raises(ValueError):
        check_join(graph, "ports", "voyages.origin_port")
