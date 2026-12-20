import pytest
from rdflib import Graph

from ontotrace.graph import find_columns, find_problems, load_graph
from ontotrace.models import Column, Source, Table

# Place > Station > Coastal station, with one differently named column at each level
CONCEPTS = """
@prefix ot:   <https://example.org/ontotrace#> .
@prefix ex:   <https://example.org/weather#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Place a ot:Concept ; rdfs:label "Place" .
ex:Station a ot:Concept ; rdfs:label "Station" ; rdfs:subClassOf ex:Place .
ex:CoastalStation a ot:Concept ; rdfs:label "Coastal station" ; rdfs:subClassOf ex:Station .

ex:map-region a ot:Mapping ;
    ot:table "regions" ; ot:column "region_code" ;
    ot:concept ex:Place ; ot:status "approved" ; ot:evidence "Primary key." .

ex:map-station a ot:Mapping ;
    ot:table "readings" ; ot:column "stn" ;
    ot:concept ex:Station ; ot:status "approved" ; ot:evidence "Column description." .

ex:map-buoy a ot:Mapping ;
    ot:table "readings" ; ot:column "buoy_ref" ;
    ot:concept ex:CoastalStation ; ot:status "approved" ; ot:evidence "Supplier documentation." .

ex:map-rain a ot:Mapping ;
    ot:table "readings" ; ot:column "rain_mm" ;
    ot:concept ex:Station ; ot:status "proposed" ; ot:evidence "Guess." .
"""


@pytest.fixture
def source():
    return Source(
        location="weather.db",
        type="sqlite",
        tables=[
            Table("regions", [Column("region_code", "TEXT", False)], []),
            Table(
                "readings",
                [
                    Column("stn", "TEXT", False),
                    Column("buoy_ref", "TEXT", True),
                    Column("rain_mm", "REAL", True),
                ],
                [],
            ),
        ],
    )


def parse(text):
    return Graph().parse(data=text, format="turtle")


def replace_once(old, new):
    assert CONCEPTS.count(old) == 1
    return CONCEPTS.replace(old, new)


def found(graph, label):
    return [str(row.column) for row in find_columns(graph, label)]


def test_broad_concept_finds_columns_at_every_narrower_level():
    assert found(parse(CONCEPTS), "Place") == ["buoy_ref", "stn", "region_code"]


def test_narrow_concept_does_not_find_broader_columns():
    assert found(parse(CONCEPTS), "Coastal station") == ["buoy_ref"]


def test_result_shows_the_concept_and_evidence_behind_it():
    row = find_columns(parse(CONCEPTS), "Place")[0]

    assert (str(row.table), str(row.column)) == ("readings", "buoy_ref")
    assert str(row.conceptLabel) == "Coastal station"
    assert str(row.evidence) == "Supplier documentation."


def test_label_ignores_case():
    assert found(parse(CONCEPTS), "coastal STATION") == ["buoy_ref"]


def test_unknown_concept_finds_nothing():
    assert found(parse(CONCEPTS), "Planet") == []


@pytest.mark.parametrize("status", ["proposed", "rejected"])
def test_only_approved_mappings_are_used(status):
    text = replace_once(
        'ex:CoastalStation ; ot:status "approved"', f'ex:CoastalStation ; ot:status "{status}"'
    )

    assert found(parse(text), "Coastal station") == []


def test_valid_mappings_have_no_problems(source):
    assert find_problems(parse(CONCEPTS), source) == []


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('ot:status "proposed"', 'ot:status: "proposed"', "missing a status"),
        ('ot:status "proposed"', 'ot:status "aproved"', "unknown status 'aproved'"),
        ('ot:evidence "Guess."', 'ot:evidence: "Guess."', "missing evidence"),
        ('ot:table "regions"', 'ot:table: "regions"', "missing a table"),
        ('ot:table "regions" ; ot:column', 'ot:table "regions" ; ot:column:', "missing a column"),
        ('ot:column "rain_mm"', 'ot:column "rain_in"', "column 'rain_in'"),
        ("ot:concept ex:Place", "ot:concept: ex:Place", "missing a concept"),
        ("ot:concept ex:Place", "ot:concept ex:Plaice", "isn't defined"),
    ],
)
def test_broken_mapping_is_reported(source, old, new, message):
    problems = find_problems(parse(replace_once(old, new)), source)

    assert len(problems) == 1
    assert message in problems[0]


def test_unknown_table_is_reported(source):
    problems = find_problems(parse(replace_once('ot:table "regions"', 'ot:table "areas"')), source)

    assert any("table 'areas'" in problem for problem in problems)


def test_every_problem_in_one_mapping_is_reported(source):
    text = replace_once(
        'ot:column "rain_mm" ;\n    ot:concept ex:Station ; ot:status "proposed"',
        'ot:column "rain_in" ;\n    ot:concept ex:Statoin ; ot:status "aproved"',
    )

    assert len(find_problems(parse(text), source)) == 3


def test_load_graph_reads_a_file(tmp_path):
    path = tmp_path / "concepts.ttl"
    path.write_text(CONCEPTS, encoding="utf-8")

    assert found(load_graph(path), "Coastal station") == ["buoy_ref"]
