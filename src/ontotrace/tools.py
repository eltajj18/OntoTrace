from collections.abc import Callable
from dataclasses import asdict, dataclass
from ontotrace.catalogue import Entry, load_notes, build_entries, search_entries
from ontotrace.connectors.sqlite import scan_sqlite
from ontotrace.graph import find_columns, load_graph
from ontotrace.joins import check_join
from ontotrace.lineage import depends_on, depends_on_upstream
from ontotrace.profiling import profile_join
from ontotrace.models import column_exists
from ontotrace.runs import compare_runs, preview_repair

@dataclass
class Context: #small class that holds the file paths
    db_path: str
    notes_path: str | None = None
    concepts_path: str | None = None
    decisions_path: str | None = None
    lineage_path: str | None = None

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # parameter name -> what it means
    run: Callable[[Context, dict], dict]
    requires: str | None = None



def search_catalogue(context, args):
    notes = load_notes(context.notes_path)
    entries = build_entries(scan_sqlite(context.db_path), notes)
    matches = search_entries(entries, args["query"])
    return {"matches": [asdict(entry) for entry in matches]}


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


def compare_runs_tool(context, args):
    return compare_runs(context.db_path, args["run_a"], args["run_b"])

def find_dependents_tool(context, args):
    if not context.lineage_path:
        return {"error": "No lineage file was given. Use --lineage."}
    graph = load_graph(context.lineage_path)
    return {"dependents": depends_on(graph, args["label"])}


def find_sources_tool(context, args):
    if not context.lineage_path:
        return {"error": "No lineage file was given. Use --lineage."}
    graph = load_graph(context.lineage_path)
    return {"sources": depends_on_upstream(graph, args["label"])}


def preview_repair_tool(context, args):
    return preview_repair(context.db_path, args["run_id"])

TOOLS = [
    Tool(
        name="search_catalogue",
        description="Find columns whose name, description or business terms contain all the given words.",
        parameters={"query": "Words to look for, such as 'transaction date'."},
        run=search_catalogue,
        requires="notes_path",
    ),
    Tool(
        name="find_concept_columns",
        description="Find columns associated with a specific concept.",
        parameters={"label": "The concept label to search for."},
        run=find_concept_columns,
        requires="concepts_path",
    ),
    Tool(
        name="check_join_safety",
        description="Check if a join between two columns is safe.",
        parameters={"left": "The left column in the join.", "right": "The right column in the join."},
        run=check_join_safety,
        requires="concepts_path",
    ),
    Tool(
        name="compare_runs",
        description=(
            "Compare owner-matching counts between two pipeline runs, such as run_1 and run_2. "
            "Returns, for each run, the owner links, how many matched a CRM party exactly, how many are missing, "
            "and how many distinct owners matched, plus the change in each count. "
            "Use it to find out what changed when the matched owner count moves. Returns counts only."
        ),
        parameters={"run_a": "The earlier run ID, such as run_1.", "run_b": "The later run ID, such as run_2."},
        run=compare_runs_tool,
    ),
    Tool(
        name="find_dependents",
        description=(
            "Find every step, metric and report that depends on an item in the data lineage, directly or indirectly. "
            "Give the item's label, such as a step name or a column written as table.column. "
            "Use it to work out which reports a change affects. Unrelated reports are not returned."
        ),
        parameters={"label": "The label of a step, metric or column."},
        run=find_dependents_tool,
        requires="lineage_path",
    ),
    Tool(
        name="find_sources",
        description=(
            "Find the steps and source columns that a metric or report is built from, directly or indirectly. "
            "Give the metric's or report's label. "
            "Use it to find which step produces a metric that changed, before comparing runs or previewing a fix."
        ),
        parameters={"label": "The label of a metric or report."},
        run=find_sources_tool,
        requires="lineage_path",
    ),
    Tool(
        name="preview_repair",
        description=(
            "Preview stripping leading zeros from owner party references in one run, on a temporary copy of the database. "
            "It never changes the real data. It first checks whether different CRM party IDs would become identical; "
            "if so, it refuses and explains why. Returns the owner match counts the fix would produce."
        ),
        parameters={"run_id": "The run to preview the fix for, such as run_2."},
        run=preview_repair_tool,
    ),
]

