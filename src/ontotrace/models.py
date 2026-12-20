from dataclasses import dataclass


@dataclass
class Column:
    name: str
    data_type: str
    nullable: bool
    primary_key_position: int | None = None  # 1, 2... or None if not in the key

@dataclass
class ForeignKey:
    local_column_names: list[str]
    target_table: str
    target_column_names: list[str]
    origin: str = "declared"

@dataclass
class Table:
    name: str
    columns: list[Column]
    foreign_keys: list[ForeignKey]

@dataclass
class Source:
    location: str
    type: str
    tables: list[Table]

