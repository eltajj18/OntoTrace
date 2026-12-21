from pathlib import Path

from rdflib import RDF, RDFS, Graph, Literal

from ontotrace.graph import OT


def find_by_label(graph, kind, label):
    """Return the item of the given kind (such as OT.Concept) with this label, or None."""
    for item in graph.subjects(RDF.type, kind):
        if str(graph.value(item, RDFS.label)).lower() == label.lower():
            return item
    return None


def find_concept(graph, label):
    return find_by_label(graph, OT.Concept, label)


def record_decision(path, concepts, table, column, label, status, evidence, scheme=None):
    concept = find_concept(concepts, label)
    if concept is None:
        raise ValueError(f"No concept is labelled '{label}'.")

    scheme_item = None
    if scheme:
        scheme_item = find_by_label(concepts, OT.IdentifierScheme, scheme)
        if scheme_item is None:
            raise ValueError(f"No identifier scheme is labelled '{scheme}'.")

    decisions = Graph()
    if Path(path).exists():
        decisions.parse(path, format="turtle")

    # A new decision replaces any earlier decision for the same column
    mapping = OT[f"decision-{table}-{column}"]
    decisions.remove((mapping, None, None))
    decisions.set((mapping, RDF.type, OT.Mapping))
    decisions.set((mapping, OT.table, Literal(table)))
    decisions.set((mapping, OT.column, Literal(column)))
    decisions.set((mapping, OT.concept, concept))
    decisions.set((mapping, OT.status, Literal(status)))
    decisions.set((mapping, OT.evidence, Literal(evidence)))
    if scheme_item is not None:
        decisions.set((mapping, OT.scheme, scheme_item))
    decisions.bind("ot", OT)
    decisions.serialize(path, format="turtle")
