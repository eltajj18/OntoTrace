import re
import tomllib
from dataclasses import dataclass

@dataclass
class Entry:
    source: str
    table: str
    column: str
    type: str
    description: str | None
    terms: list[str]
    grain: str | None


def load_notes(path):
    with open(path, "rb") as f:  # tomllib needs binary mode
        return tomllib.load(f)


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))



def build_entries(source, notes):

    entries = []
    for table in source.tables:
        table_notes = notes.get(table.name, {})
        for column in table.columns:
            column_notes = table_notes.get("columns", {}).get(column.name, {})
            description = column_notes.get("description")
            terms = column_notes.get("terms", [])
            grain = table_notes.get("grain")
            entries.append(
                Entry(
                    source=source.location,
                    table=table.name,
                    column=column.name,
                    type=column.data_type,
                    description=description,
                    terms=terms,
                    grain=grain,
                )
            )
    return entries
def search_entries(entries, query):
    query_words = words(query)
    if not query_words:
        return []
    matches = []
    for entry in entries:
        text = " ".join([entry.column, entry.description or "", *entry.terms])
        if query_words <= words(text):
            matches.append(entry)
    return matches