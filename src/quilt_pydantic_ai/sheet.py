"""
quilt_pydantic_ai.sheet — A typed, validated Quilt sheet.

A sheet is a collection of cells. The sheet is the canonical
representation of a Quilt graph. It serializes to JSON, validates
with Pydantic, and can be executed by the engine.

Compare to the Tutor version (src/quilter.lesson):
  - Tutor: a lesson is a collection of units with arrow chains
  - Pydantic: a sheet is a list of typed cells with dependency lists
  - Tutor: cross-lesson references via `note.foo`
  - Pydantic: cross-sheet references via the `quilt://` URI scheme
"""
from __future__ import annotations

from typing import Any, Iterator
from pydantic import BaseModel, Field, field_validator, model_validator

from quilt_pydantic_ai.cells import (
    AnyCell,
    Cell,
    CellKind,
    ValueCell,
    FormulaCell,
    ListenerCell,
    APICell,
    AICell,
)


class Sheet(BaseModel):
    """A typed Quilt sheet.

    A sheet is a named collection of cells. The sheet is the canonical
    state of a Quilt graph. It can be serialized to JSON, validated,
    and executed by the ReactiveEngine.
    """

    name: str
    cells: list[Cell] = Field(default_factory=list)
    description: str | None = None
    version: str = "0.1.0"
    tags: list[str] = Field(default_factory=list)

    class Config:
        arbitrary_types_allowed = True
        extra = "forbid"

    @field_validator("cells")
    @classmethod
    def cell_paths_must_be_unique(cls, v: list[Cell]) -> list[Cell]:
        """Each cell path must be unique within a sheet."""
        paths = [c.path for c in v]
        if len(paths) != len(set(paths)):
            duplicates = {p for p in paths if paths.count(p) > 1}
            raise ValueError(f"Duplicate cell paths: {duplicates}")
        return v

    @model_validator(mode="after")
    def validate_dependencies_exist(self) -> "Sheet":
        """Every depends_on path must reference an existing cell."""
        paths = {c.path for c in self.cells}
        for cell in self.cells:
            for dep in cell.depends_on:
                if dep not in paths:
                    raise ValueError(
                        f"Cell '{cell.path}' depends on '{dep}' which doesn't exist"
                    )
        return self

    # -------------------------------------------------------------------------
    # Cell access
    # -------------------------------------------------------------------------
    def get(self, path: str) -> Any:
        """Get the current value of a cell."""
        for cell in self.cells:
            if cell.path == path:
                return getattr(cell, "value", None)
        raise KeyError(f"Cell '{path}' not found")

    def set(self, path: str, value: Any) -> None:
        """Set the value of a value cell. Triggers reactive re-eval."""
        for cell in self.cells:
            if cell.path == path:
                if not isinstance(cell, ValueCell):
                    raise TypeError(f"Cell '{path}' is not a value cell")
                cell.value = value
                return
        raise KeyError(f"Cell '{path}' not found")

    def find(self, path: str) -> Cell | None:
        """Find a cell by path."""
        for cell in self.cells:
            if cell.path == path:
                return cell
        return None

    def __iter__(self) -> Iterator[Cell]:
        return iter(self.cells)

    def __len__(self) -> int:
        return len(self.cells)

    def __getitem__(self, path: str) -> Cell:
        cell = self.find(path)
        if cell is None:
            raise KeyError(f"Cell '{path}' not found")
        return cell

    # -------------------------------------------------------------------------
    # Dependency analysis
    # -------------------------------------------------------------------------
    def dependents(self, path: str) -> list[str]:
        """Find all cells that depend on the given cell."""
        return [c.path for c in self.cells if path in c.depends_on]

    def dependencies(self, path: str) -> list[str]:
        """Find all cells that the given cell depends on."""
        cell = self.find(path)
        if cell is None:
            return []
        return cell.depends_on

    def topo_order(self) -> list[str]:
        """Topological sort of cells by dependency. Value cells first."""
        visited: set[str] = set()
        order: list[str] = []

        def visit(path: str) -> None:
            if path in visited:
                return
            visited.add(path)
            for dep in self.dependencies(path):
                visit(dep)
            order.append(path)

        for cell in self.cells:
            visit(cell.path)
        return order
