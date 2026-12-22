from rdflib import Literal

def depends_on(graph, label):
    DOWNSTREAM = """
PREFIX ot:   <https://example.org/ontotrace#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?label ?kind
WHERE {
    ?start rdfs:label ?startLabel .
    FILTER(LCASE(STR(?startLabel)) = LCASE(STR(?wanted)))

    ?thing ot:dependsOn+ ?start ;
           rdfs:label ?label ;
           a ?kind .
}
ORDER BY ?label
"""

    rows = graph.query(DOWNSTREAM, initBindings={"wanted": Literal(label)})
    return [
        {"label": str(row.label), "kind": str(row.kind).split("#")[-1]}
        for row in rows
    ]


def depends_on_upstream(graph, label):
    """Everything the labelled item is built from, directly or indirectly."""
    UPSTREAM = """
PREFIX ot:   <https://example.org/ontotrace#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?label ?kind
WHERE {
    ?start rdfs:label ?startLabel .
    FILTER(LCASE(STR(?startLabel)) = LCASE(STR(?wanted)))

    ?start ot:dependsOn+ ?thing .
    ?thing rdfs:label ?label ;
           a ?kind .
}
ORDER BY ?label
"""

    rows = graph.query(UPSTREAM, initBindings={"wanted": Literal(label)})
    return [
        {"label": str(row.label), "kind": str(row.kind).split("#")[-1]}
        for row in rows
    ]
