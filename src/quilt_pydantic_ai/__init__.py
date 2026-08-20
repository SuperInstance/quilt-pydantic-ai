"""
quilt_pydantic_ai — Quilt as a type-safe Pydantic-AI agent.

The modern equivalent of PLATO Tutor. Where Tutor was the authoring
language of a 1970s timesharing system, Pydantic-AI is the authoring
framework of a 2020s LLM ecosystem. Both are designed for users who
want to express structured knowledge — Tutor for teachers, Pydantic-AI
for AI engineers. The DNA is the same: type-safe, declarative, composable.

This module re-exports the public API.

ITERATIVE ATTENTION NOTE (round 2):
After the initial release, this module was enhanced with insights
from the 11 other Quilt polyformalism ports:
- @value_cell, @formula_cell, @listener_cell decorators (inspired by
  Swift's @Published, JavaScript's @observable)
- CellQuery for LINQ-style cell graph queries (inspired by C# LINQ)
- ReactiveSheet base class (inspired by the "cells as properties" insight
  that emerged from the Julia, Mojo, and Swift versions)
"""
from quilt_pydantic_ai.cells import (
    Cell,
    ValueCell,
    FormulaCell,
    ListenerCell,
    APICell,
    AICell,
    CellKind,
)
from quilt_pydantic_ai.sheet import Sheet
from quilt_pydantic_ai.engine import ReactiveEngine
from quilt_pydantic_ai.agent import QuiltAgent
from quilt_pydantic_ai.query import CellQuery
from quilt_pydantic_ai.reactive import (
    ReactiveSheet,
    value_cell,
    formula_cell,
    listener_cell,
    _ValueCellDescriptor,
    _FormulaCellDescriptor,
    _ListenerCellDescriptor,
)

__all__ = [
    "Cell",
    "ValueCell",
    "FormulaCell",
    "ListenerCell",
    "APICell",
    "AICell",
    "CellKind",
    "Sheet",
    "ReactiveEngine",
    "QuiltAgent",
    "CellQuery",
    "ReactiveSheet",
    "value_cell",
    "formula_cell",
    "listener_cell",
    "_ValueCellDescriptor",
    "_FormulaCellDescriptor",
    "_ListenerCellDescriptor",
]

__version__ = "0.2.0"  # Iterative attention round 2
