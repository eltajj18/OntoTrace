
# entries comes from build_entries in catalogue.py, which you already have. It gives each column's name, description and terms.
# graph comes from load_graph. It holds the concepts, with their labels, and the existing mappings.

from rdflib import RDF, RDFS, Literal
from ontotrace.catalogue import words
from ontotrace.graph import OT

def suggest_mappings(entries, graph):
    suggestions = []
    for entry in entries:


        # Check if there's already a mapping for this column
        existing_mapping = None
        for mapping in graph.subjects(OT.table, Literal(entry.table)):
            if graph.value(mapping, OT.column) == Literal(entry.column):
                existing_mapping = mapping
                break

        if existing_mapping:
            continue  # skip columns that already have a mapping

        # Find concepts that match the description
        column_words = words(" ".join([entry.column, entry.description or "", *entry.terms]))

        best_label, best_shared = None, set()
        for concept in graph.subjects(RDF.type, OT.Concept):
            label = str(graph.value(concept, RDFS.label))
            shared = column_words & words(label)
            if len(shared) > len(best_shared):
                best_label, best_shared = label, shared

        if best_label:
            suggestions.append({
                "table": entry.table,
                "column": entry.column,
                "concept": best_label,
                "shared": sorted(best_shared),
            })
        
    return suggestions