from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

OT = Namespace("https://example.org/ontotrace#")

FIND_COLUMNS = """
PREFIX ot:   <https://example.org/ontotrace#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?table ?column ?conceptLabel ?evidence ?schemeLabel
WHERE {
    # 1. Find the concept the user asked for, ignoring upper and lower case
    ?searched rdfs:label ?searchedLabel .
    FILTER(LCASE(STR(?searchedLabel)) = LCASE(STR(?wanted)))

    # 2. Include that concept and everything narrower
    ?concept rdfs:subClassOf* ?searched ;
             rdfs:label ?conceptLabel .

    # 3. Find columns with an approved mapping to any of those
    ?mapping ot:concept ?concept ;
             ot:status "approved" ;
             ot:table ?table ;
             ot:column ?column ;
             ot:evidence ?evidence;
             OPTIONAL { ?mapping ot:scheme ?scheme . ?scheme rdfs:label ?schemeLabel } .
}
ORDER BY ?table ?column
"""
def load_graph(*paths):
    g = Graph()
    for path in paths:
        if path and Path(path).exists():
            g.parse(path, format="turtle")
    return g
def find_columns(graph, label): 

    rows = graph.query(FIND_COLUMNS, initBindings={"wanted": Literal(label)})
    return list(rows)


def find_problems(graph,source):
    problems = []
    for mapping in graph.subjects(RDF.type, OT.Mapping):
        table = graph.value(mapping, OT.table)
        column = graph.value(mapping, OT.column)
        concept = graph.value(mapping, OT.concept)
        status = graph.value(mapping, OT.status)
        evidence = graph.value(mapping, OT.evidence)

        if not table:
            problems.append(f"Mapping {mapping} is missing a table.")
        elif not any(t.name == str(table) for t in source.tables):
            problems.append(f"Mapping {mapping} points to a table '{table}' that isn't in the scanned database.")

        if not column:
            problems.append(f"Mapping {mapping} is missing a column.")
        elif table and not any(c.name == str(column) for t in source.tables if t.name == str(table) for c in t.columns):
            problems.append(f"Mapping {mapping} points to a column '{column}' that isn't in the scanned database.")

        if not concept:
            problems.append(f"Mapping {mapping} is missing a concept.")
        elif (concept, RDF.type, OT.Concept) not in graph:
            problems.append(f"Mapping {mapping} uses a concept that isn't defined: {concept}")

        if not status:
            problems.append(f"Mapping {mapping} is missing a status.")
        elif str(status) not in ("approved", "proposed", "rejected"):
            problems.append(f"Mapping {mapping} has an unknown status '{status}'.")
        if not evidence:
            problems.append(f"Mapping {mapping} is missing evidence.")

    return problems
    