"""
quilt_pydantic_ai — Quilt as a type-safe Pydantic-AI agent.

The modern equivalent of PLATO Tutor. Where Tutor was the authoring
language of a 1970s timesharing system, Pydantic-AI is the authoring
framework of a 2020s LLM ecosystem. Both are designed for users who
want to express structured knowledge — Tutor for teachers, Pydantic-AI
for AI engineers. The DNA is the same: type-safe, declarative, composable.

This module re-exports the public API.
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
]

__version__ = "0.1.0"
