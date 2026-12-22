from rdflib import Graph

from ontotrace.lineage import depends_on, depends_on_upstream

# A small weather pipeline: two columns -> cleaning step -> metric -> two reports,
# plus a separate chain that must never be reported as affected
LINEAGE = """
@prefix ot:   <https://example.org/ontotrace#> .
@prefix ex:   <https://example.org/weather#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:rain a ot:Column ; rdfs:label "readings.rain_mm" .
ex:station a ot:Column ; rdfs:label "readings.station" .

ex:clean a ot:Step ; rdfs:label "Clean rainfall" ; ot:dependsOn ex:rain , ex:station .
ex:total a ot:Metric ; rdfs:label "Total rainfall" ; ot:dependsOn ex:clean .
ex:daily a ot:Report ; rdfs:label "Daily rain report" ; ot:dependsOn ex:total .
ex:alerts a ot:Report ; rdfs:label "Flood alerts" ; ot:dependsOn ex:total .

ex:temp a ot:Metric ; rdfs:label "Average temperature" .
ex:heat a ot:Report ; rdfs:label "Heat report" ; ot:dependsOn ex:temp .
"""


def labels(label):
    graph = Graph().parse(data=LINEAGE, format="turtle")
    return [item["label"] for item in depends_on(graph, label)]


def test_follows_the_whole_chain_downstream():
    assert labels("Clean rainfall") == ["Daily rain report", "Flood alerts", "Total rainfall"]


def test_starting_from_a_column_includes_the_step():
    assert "Clean rainfall" in labels("readings.rain_mm")


def test_unrelated_reports_are_excluded():
    assert "Heat report" not in labels("readings.rain_mm")
    assert labels("Average temperature") == ["Heat report"]


def test_does_not_include_the_starting_item_or_anything_upstream():
    assert labels("Total rainfall") == ["Daily rain report", "Flood alerts"]


def test_reports_the_kind_of_each_item():
    graph = Graph().parse(data=LINEAGE, format="turtle")

    kinds = {item["label"]: item["kind"] for item in depends_on(graph, "Clean rainfall")}

    assert kinds == {"Total rainfall": "Metric", "Daily rain report": "Report", "Flood alerts": "Report"}


def test_label_ignores_case_and_unknown_labels_find_nothing():
    assert labels("clean RAINFALL") == labels("Clean rainfall")
    assert labels("Wind speed") == []


def sources(label):
    graph = Graph().parse(data=LINEAGE, format="turtle")
    return [item["label"] for item in depends_on_upstream(graph, label)]


def test_upstream_finds_the_step_and_columns_behind_a_metric():
    assert sources("Total rainfall") == ["Clean rainfall", "readings.rain_mm", "readings.station"]


def test_upstream_does_not_include_downstream_or_unrelated_items():
    assert sources("Clean rainfall") == ["readings.rain_mm", "readings.station"]
    assert sources("Heat report") == ["Average temperature"]
