import argparse
import sqlite3
import tomllib


from ontotrace.catalogue import build_entries, load_notes, search_entries
from ontotrace.connectors.sqlite import scan_sqlite
from ontotrace.decisions import record_decision
from ontotrace.graph import find_columns, find_problems, load_graph
from ontotrace.joins import check_join
from ontotrace.profiling import profile_join
from ontotrace.suggest import suggest_mappings
from ontotrace.models import column_exists
from ontotrace.tools import Context
from ontotrace.agent import run_agent
from ontotrace.llm import AnthropicModel
def main():
    parser = argparse.ArgumentParser(description="Scan a SQLite database and output its schema.")
    parser.add_argument("db_path", help="Path to the SQLite database file")
    parser.add_argument("--notes", help="Path to a catalogue file (TOML)")
    parser.add_argument("--search", help="Words to look for")
    parser.add_argument("--concepts", help="Path to a concepts file (TTL)")
    parser.add_argument("--concept", help="The label to find")
    parser.add_argument("--join", nargs=2, metavar=("LEFT", "RIGHT"), help="Two columns to check, as table.column")
    parser.add_argument("--decisions", help="Path to a decisions file (TTL)")
    parser.add_argument("--suggest", action="store_true", help="Suggest mappings for columns without a mapping")
    parser.add_argument("--accept", nargs=2, metavar=("TABLE.COLUMN", "CONCEPT"), help="Accept a mapping for a column")
    parser.add_argument("--reject", nargs=2, metavar=("TABLE.COLUMN", "CONCEPT"), help="Reject a mapping for a column")
    parser.add_argument("--scheme", help="Identifier scheme label to record with --accept")
    parser.add_argument("--ask", help="Ask a question about the data in plain language")

    args = parser.parse_args()

    try:
        source = scan_sqlite(args.db_path)
    except sqlite3.Error as e:
        print(f"Error scanning database: {e}")
        exit(1)

    if args.search:
        try:
            notes = load_notes(args.notes) if args.notes else {}
        except (OSError, tomllib.TOMLDecodeError) as e:
            print(f"Error reading notes: {e}")
            exit(1)

        entries = build_entries(source, notes)
        matches = search_entries(entries, args.search)

        if not matches:
            print("No matches found.")
        for entry in matches:
            print(f"{entry.table}.{entry.column} ({entry.type})")
            print(f"  Description: {entry.description or 'missing'}")
            print(f"  Grain: {entry.grain or 'missing'}")
            print(f"  Source: {entry.source}")

        undocumented = [entry for entry in entries if entry.description is None]
        if args.notes and undocumented:
            print("\nColumns without a description:")
            for entry in undocumented:
                print(f"  {entry.table}.{entry.column}")
        return



    
    if args.concept:
        if not args.concepts:
            print("Use --concepts to say which concepts file to read.")
            exit(1)
        try:
            concepts = load_graph(args.concepts,args.decisions) 
        except (OSError, SyntaxError) as e:  
            print(f"Error reading concepts: {e}")
            exit(1)

        matches = find_columns(concepts, args.concept)

        if not matches:
            print("No matches found.")
        
        for table, column, concept, evidence, scheme in matches:
            print(f"{table}.{column} ({concept})")
            print(f"  Evidence: {evidence or 'missing'}")
            print(f"  ID scheme: {scheme or 'not recorded'}")

        problems = find_problems(concepts, source)
        if problems:
            print("\nProblems found:")
            for problem in problems:
                print(f"  {problem}")
        return
    if args.join:

        if not args.concepts:
            print("Use --concepts to say which concepts file to read.")
            exit(1)
        try:
            concepts = load_graph(args.concepts,args.decisions) 
        except (OSError, SyntaxError) as e:  
            print(f"Error reading concepts: {e}")
            exit(1)

        left, right = args.join
        for name in (left, right):
            if "." not in name:
                print(f"Write {name} as table.column.")
                exit(1)
            if not column_exists(source, name):
                print(f"{name} is not a column in {args.db_path}.")
                exit(1)

        try:
            status, reason = check_join(concepts, left, right)
        except ValueError:
            print("Write columns as table.column.")
            exit(1)

        print(f"Join {left} -> {right}: {status}")
        print(f"  Reason: {reason}")

        profile = profile_join(args.db_path, left, right)
        print(f"  Matched: {profile['matched']} of {profile['rows_with_value']} rows with a value")
        print(f"  Cardinality: {profile['cardinality']}")
        return
    if args.suggest:
        if not args.notes:
            print("Use --notes to say which notes file to read.")
            exit(1)
        if not args.concepts:
            print("Use --concepts to say which concepts file to read.")
            exit(1)
        try:
            notes = load_notes(args.notes)
            concepts = load_graph(args.concepts, args.decisions)
        except (OSError, SyntaxError, tomllib.TOMLDecodeError) as e:
            print(f"Error reading files: {e}")
            exit(1)

        suggestions = suggest_mappings(build_entries(source, notes), concepts)
        if not suggestions:
            print("No suggestions: every column with matching words is already mapped.")
        for s in suggestions:
            print(f"{s['table']}.{s['column']} -> {s['concept']}?")
            print(f"  Evidence: shares {', '.join(s['shared'])} with the concept label")
        return

    if args.accept or args.reject:
        if not args.decisions:
            print("Use --decisions to say which decisions file to write to.")
            exit(1)
        if not args.concepts:
            print("Use --concepts to say which concepts file to read.")
            exit(1)
        try:
            concepts = load_graph(args.concepts)
        except (OSError, SyntaxError) as e:
            print(f"Error reading concepts: {e}")
            exit(1)
        column, concept = args.accept or args.reject
        status = "approved" if args.accept else "rejected"
        evidence = "Accepted by a reviewer." if args.accept else "Rejected by a reviewer."
        if not column_exists(source, column):
            print(f"{column} is not a column in {args.db_path}.")
            exit(1)
        try:
            scheme = args.scheme if args.accept else None
            record_decision(args.decisions, concepts, *column.split(".", 1), concept, status, evidence, scheme)
            print(f"Recorded decision: {status} mapping of {column} to {concept}.")
        except ValueError as e:
            print(f"Error recording decision: {e}")
            exit(1)
        return
    if args.ask:
        from dotenv import load_dotenv 
        load_dotenv()
        if not args.concepts or not args.notes:
            print("Use --concepts and --notes to say which files to read.")
            exit(1)
        
        
        context = Context(args.db_path, args.notes, args.concepts, args.decisions)
    

        # Run run_agent(args.ask, AnthropicModel(), context) and print the answer.
        answer = run_agent(args.ask, AnthropicModel(), context)
        print(answer)
        return
    for table in source.tables:
        print(table.name)
        for column in table.columns:
            pk_marker = " (PK)" if column.primary_key_position is not None else ""
            print(f"  {column.name}: {column.data_type}{pk_marker}")
        if table.foreign_keys:
            print("  Foreign Keys:")
            for fk in table.foreign_keys:
                local = ", ".join(fk.local_column_names)
                target = ", ".join(fk.target_column_names)
                print(f"    {local} -> {fk.target_table}({target})")


if __name__ == "__main__":
    main()
