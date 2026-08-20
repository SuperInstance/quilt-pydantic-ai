"""
quilt_pydantic_ai.query — LINQ-style cell graph queries.

Iterative attention round 2: inspired by quilt-csharp's LINQ integration.
This module adds a query language for traversing cell graphs.

The insight: a cell graph is a data structure. You should be able to
query it like a database.

Examples:
    # Find all formula cells
    formulas = sheet.where(kind=CellKind.FORMULA)

    # Find cells that depend on 'income'
    dependents = sheet.where(depends_on="income")

    # Find cells with a specific tag
    production = sheet.where(tag="production")

    # Chain: find formulas that depend on a value tagged 'critical'
    critical = sheet.where(kind=CellKind.FORMULA).where(depends_on__in=sheet.where(tag="critical"))
"""
from __future__ import annotations

from typing import Any, Callable, Iterator
from quilt_pydantic_ai.cells import Cell, CellKind
from quilt_pydantic_ai.sheet import Sheet


class CellQuery:
    """A LINQ-style query over a sheet's cell graph.

    Inspired by:
    - C# LINQ (quilt-csharp): the original query language
    - Swift's filter and map (quilt-swift): the functional style
    - Julia's filter (quilt-julia): the broadcast style
    """

    def __init__(self, cells: list[Cell]) -> None:
        self._cells = list(cells)

    def __iter__(self) -> Iterator[Cell]:
        return iter(self._cells)

    def __len__(self) -> int:
        return len(self._cells)

    def __getitem__(self, i: int) -> Cell:
        return self._cells[i]

    def where(self, **filters: Any) -> "CellQuery":
        """Filter cells by attribute values.

        Supports:
        - Equality: kind=CellKind.FORMULA
        - 'in': depends_on__in=["income", "expenses"]
          → cell.depends_on contains at least one of the given values
        - 'contains': tags__contains="production"
          → cell.tags contains the given value
        - Custom: predicate=lambda c: c.path.startswith("user.")
        """
        result = []
        for cell in self._cells:
            match = True
            for key, value in filters.items():
                # Handle special operators
                if "__in" in key:
                    attr_name, op = key.rsplit("__", 1)
                    attr_value = getattr(cell, attr_name, None)
                    if attr_value is None:
                        match = False
                        break
                    # 'in' means: any element of value is in attr_value
                    # (i.e., attr_value intersects with value)
                    if not isinstance(attr_value, (list, tuple, set)):
                        attr_value = [attr_value]
                    if not any(v in attr_value for v in value):
                        match = False
                        break
                elif "__contains" in key:
                    attr_name, op = key.rsplit("__", 1)
                    attr_value = getattr(cell, attr_name, None)
                    if attr_value is None or value not in attr_value:
                        match = False
                        break
                elif callable(value):
                    # Custom predicate
                    attr_value = getattr(cell, key, None)
                    if not value(attr_value):
                        match = False
                        break
                else:
                    attr_value = getattr(cell, key, None)
                    if attr_value != value:
                        match = False
                        break
            if match:
                result.append(cell)
        return CellQuery(result)

    def select(self, fn: Callable[[Cell], Any]) -> list[Any]:
        """Project cells to a new form."""
        return [fn(c) for c in self._cells]

    def paths(self) -> list[str]:
        """Return just the paths."""
        return [c.path for c in self._cells]

    def kinds(self) -> dict[str, int]:
        """Count cells by kind."""
        result: dict[str, int] = {}
        for cell in self._cells:
            kind = cell.kind.value if hasattr(cell.kind, "value") else str(cell.kind)
            result[kind] = result.get(kind, 0) + 1
        return result

    def first(self) -> Cell | None:
        """Return the first cell, or None."""
        return self._cells[0] if self._cells else None

    def any(self) -> bool:
        return len(self._cells) > 0

    def all(self) -> bool:
        return len(self._cells) > 0


# Add .where() to Sheet for convenient chaining
def _sheet_where(self: Sheet, **filters: Any) -> CellQuery:
    """LINQ-style query on the sheet's cells."""
    return CellQuery(self.cells).where(**filters)


def _sheet_query(self: Sheet) -> CellQuery:
    """Start a new query on the sheet's cells."""
    return CellQuery(self.cells)


# Monkey-patch Sheet to add query methods
Sheet.query = _sheet_query  # type: ignore[attr-defined]
Sheet.where = _sheet_where  # type: ignore[attr-defined]
