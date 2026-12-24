"""
quilt_pydantic_ai.cells — Type-safe cell definitions.

A Quilt cell is a typed, validated unit of state. Pydantic models give us:
  - Type safety (you can't put a string in an int cell)
  - Validation (you can't have a formula cell without a function)
  - Serialization (cells serialize to JSON for federation)
  - Schema generation (cells become OpenAPI schemas automatically)

Compare to the Tutor version (src/quilter.lesson):
  - Tutor: cells are global variables ($income, $expenses)
  - Pydantic: cells are typed models with validation
  - Tutor: no nested data, no lists
  - Pydantic: rich nested data via Pydantic models
  - Tutor: formulas are Fortran subroutine calls
  - Pydantic: formulas are typed callable attributes
"""
from __future__ import annotations

import asyncio
import inspect
from enum import Enum
from typing import Any, Callable, Generic, TypeVar, Union
from pydantic import BaseModel, Field, field_validator
from pydantic.json_schema import SkipJsonSchema

T = TypeVar("T")


class CellKind(str, Enum):
    """The kind of cell — same as Quilt's 9 cell kinds, but type-checked."""

    VALUE = "value"
    FORMULA = "formula"
    LISTENER = "listener"
    API = "api"
    AI = "ai"
    PROGRAM = "program"
    SENSOR = "sensor"
    ROUTER = "router"
    VECTOR_STORE = "vector_store"


# -----------------------------------------------------------------------------
# Base cell
# -----------------------------------------------------------------------------
class Cell(BaseModel, Generic[T]):
    """A single typed cell.

    The path is the cell's address (e.g. 'income', 'savings', 'config.timeout').
    The kind is one of CellKind. The value is the current state.
    """

    path: str = Field(..., description="Dot-separated path, e.g. 'income'")
    kind: CellKind
    value: T | None = None
    depends_on: list[str] = Field(default_factory=list)
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    value_type: SkipJsonSchema[type | None] = None  # Optional type annotation for runtime checking

    class Config:
        """Pydantic config — allow arbitrary types for formula functions."""

        arbitrary_types_allowed = True
        extra = "forbid"

    def __hash__(self) -> int:
        return hash(self.path)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Cell):
            return False
        return self.path == other.path


# -----------------------------------------------------------------------------
# Value cell — the input, the constant, the state
# -----------------------------------------------------------------------------
class ValueCell(Cell[T]):
    """A value cell. The leaf node of the reactive graph.

    In Tutor: a global variable like $income = 5000.
    In Pydantic: a typed field with a default.
    """

    kind: CellKind = CellKind.VALUE
    value: T

    def set(self, new_value: T) -> None:
        """Change the value. Triggers reactive re-evaluation."""
        self.value = new_value


# -----------------------------------------------------------------------------
# Formula cell — the computation
# -----------------------------------------------------------------------------
FormulaFn = Callable[[dict[str, Any]], Any]


class FormulaCell(Cell[T]):
    """A formula cell. Computes its value from other cells.

    In Tutor: a Fortran subroutine called via `do fortran.compute_tax(...)`.
    In Pydantic: a typed function with a typed return.

    The polyformalism insight: a formula is "a function of the current
    sheet state." In Fortran, that's a subroutine with arguments. In
    Pydantic, that's a callable attribute. In Tutor, that's an arrow
    chain to a `do fortran` call. Same model, different expression.
    """

    kind: CellKind = CellKind.FORMULA
    value: T | None = None  # Computed, not stored
    fn: FormulaFn
    cached: bool = True

    @field_validator("depends_on")
    @classmethod
    def depends_on_must_not_be_empty(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("FormulaCell must depend on at least one other cell")
        return v

    def compute(self, ctx: dict[str, Any]) -> T:
        """Evaluate the formula against the current sheet context."""
        result = self.fn(ctx)
        if self.cached:
            self.value = result
        return result


# -----------------------------------------------------------------------------
# Listener cell — the reaction
# -----------------------------------------------------------------------------
class ListenerCell(Cell[None]):
    """A listener cell. Fires when a dependency changes.

    In Tutor: a unit with `arrow :on_change if $value != $last_seen_value`.
    In Pydantic: a typed callable that runs on change.

    The polyformalism insight: a listener is "a function to call when
    a cell changes." In Tutor, that's a unit. In Pydantic, that's a
    callable. In TypeScript, that's a callback. Same model.
    """

    kind: CellKind = CellKind.LISTENER
    value: None = None
    fn: Callable[[dict[str, Any]], None]
    listens: str  # The cell path to watch

    async def fire(self, ctx: dict[str, Any]) -> None:
        """Call the listener with the current context."""
        if inspect.iscoroutinefunction(self.fn):
            await self.fn(ctx)
        else:
            self.fn(ctx)

    def fire_sync(self, ctx: dict[str, Any]) -> None:
        """Call a sync listener without async overhead.

        Use this from the engine when there's no event loop running.
        """
        if inspect.iscoroutinefunction(self.fn):
            raise RuntimeError("Cannot fire async listener synchronously")
        self.fn(ctx)


# -----------------------------------------------------------------------------
# API cell — the network call
# -----------------------------------------------------------------------------
class APICell(Cell[T]):
    """An API cell. Fetches its value from an HTTP endpoint.

    In Tutor: a polling loop checking a `do fortran` call.
    In Pydantic: an httpx call wrapped in a typed cell.

    The polyformalism insight: an API cell is "a value that's fetched
    from somewhere else." In Tutor, that's a polling loop. In Pydantic,
    that's an async function call. In TypeScript, that's a fetch.
    """

    kind: CellKind = CellKind.API
    value: T | None = None
    endpoint: str
    interval: float = 60.0
    method: str = "GET"
    headers: dict[str, str] = Field(default_factory=dict)

    async def fetch(self) -> T:
        """Fetch the value from the endpoint. Override in subclass for real impl."""
        # In production, use httpx here
        raise NotImplementedError("APICell.fetch must be implemented")


# -----------------------------------------------------------------------------
# AI cell — the LLM call
# -----------------------------------------------------------------------------
class AICell(Cell[T]):
    """An AI cell. Computes its value via an LLM.

    This is the Pydantic-AI special. Pydantic-AI is the modern
    equivalent of PLATO's authoring system: a type-safe way to express
    structured knowledge that an AI can use.

    In Tutor: a teacher wrote a lesson for students.
    In Pydantic-AI: an engineer writes a typed agent for an LLM.

    The DNA is identical: structured authoring for a knowledge consumer.
    """

    kind: CellKind = CellKind.AI
    value: T | None = None
    prompt: str
    system: str | None = None
    model: str = "gpt-4o"
    temperature: float = 0.7
    response_model: type[BaseModel] | None = None

    async def generate(self, ctx: dict[str, Any]) -> T:
        """Generate a value via the LLM. Uses pydantic-ai internally."""
        try:
            from pydantic_ai import Agent
            agent = Agent(
                model=self.model,
                result_type=self.response_model or str,
                system_prompt=self.system or "",
            )
            prompt = self.prompt.format(**ctx)
            result = await agent.run(prompt)
            return result.data
        except ImportError:
            # Fallback when pydantic-ai is not installed
            return f"[AI cell at {self.path} would generate from prompt: {self.prompt[:50]}...]"


# -----------------------------------------------------------------------------
# Type alias for any cell
# -----------------------------------------------------------------------------
AnyCell = Union[
    ValueCell, FormulaCell, ListenerCell, APICell, AICell
]
