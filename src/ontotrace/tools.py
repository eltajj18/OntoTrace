from collections.abc import Callable
from dataclasses import asdict, dataclass
from ontotrace.catalogue import Entry, load_notes, build_entries, search_entries
from ontotrace.connectors.sqlite import scan_sqlite
from ontotrace.graph import find_columns, load_graph
from ontotrace.joins import check_join
from ontotrace.profiling import profile_join
from ontotrace.models import column_exists
@dataclass
class Context: #small class that holds the file paths
    db_path: str
    notes_path: str
    concepts_path: str
    decisions_path: str | None = None

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # parameter name -> what it means
    run: Callable[[Context, dict], dict]



def search_catalogue(context, args):
    notes = load_notes(context.notes_path)
    entries = build_entries(scan_sqlite(context.db_path), notes)
    matches = search_entries(entries, args["query"])
    return {"matches": [asdict(entry) for entry in matches]}

# find_concept_columns takes label. Load the graph from concepts_path and decisions_path, call find_columns, and turn each row into a dict with its table, column, concept, evidence and scheme. Wrap each value in str(), using None when the scheme is missing.
# check_join_safety takes left and right. Call check_join and profile_join, and return the answer, the reason and the profile together.

def find_concept_columns(context, args):

    graph = load_graph(context.concepts_path, context.decisions_path)
    rows = find_columns(graph, args["label"])
    return {
        "matches": [
            {
                "table": str(table),
                "column": str(column),
                "concept": str(concept),
                "evidence": str(evidence),
                "scheme": str(scheme) if scheme is not None else None,
            }
            for table, column, concept, evidence, scheme in rows
        ]
    }
def check_join_safety(context, args):
    source = scan_sqlite(context.db_path)
    for name in (args["left"], args["right"]):
        if not column_exists(source, name):
            return {"error": f"{name} is not a column in the database. Use table.column."}
    
    graph = load_graph(context.concepts_path, context.decisions_path)
    status, reason = check_join(graph, args["left"], args["right"])
    profile = profile_join(context.db_path, args["left"], args["right"])
    return {"status": status, "reason": reason, "profile": profile}

TOOLS = [
    Tool(
        name="search_catalogue",
        description="Find columns whose name, description or business terms contain all the given words.",
        parameters={"query": "Words to look for, such as 'transaction date'."},
        run=search_catalogue,
    ),
    Tool(
        name="find_concept_columns",
        description="Find columns associated with a specific concept.",
        parameters={"label": "The concept label to search for."},
        run=find_concept_columns,
    ),
    Tool(
        name="check_join_safety",
        description="Check if a join between two columns is safe.",
        parameters={"left": "The left column in the join.", "right": "The right column in the join."},
        run=check_join_safety,
    ),
]