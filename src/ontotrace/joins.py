from rdflib import RDFS, Literal

from ontotrace.graph import OT


def find_scheme(graph, table, column):
    for mapping in graph.subjects(OT.table, Literal(table)): #finds every mapping whose table matches
        if graph.value(mapping, OT.column) == Literal(column): 
            status = graph.value(mapping, OT.status)
            if status != Literal("approved"):
                continue
            return graph.value(mapping, OT.scheme)
    return None

def check_join(graph, left, right):
    left_table, left_column = left.split(".", 1)
    right_table, right_column = right.split(".", 1)

    left_scheme = find_scheme(graph, left_table, left_column)
    right_scheme = find_scheme(graph, right_table, right_column)

    if not left_scheme or not right_scheme:
        missing = left if not left_scheme else right
        return "unknown", f"No identifier scheme is recorded for {missing}."

    left_label = graph.value(left_scheme, RDFS.label)
    right_label = graph.value(right_scheme, RDFS.label)
    if left_scheme != right_scheme:
        return "blocked", f"{left} uses {left_label}, but {right} uses {right_label}."
    else:
        return "compatible", f"Both use {left_label}."
    