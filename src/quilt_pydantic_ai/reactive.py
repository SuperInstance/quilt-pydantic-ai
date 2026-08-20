"""
quilt_pydantic_ai.reactive — Property-style reactive cells.

Iterative attention round 2: inspired by Swift's @Published and
JavaScript's @observable. This module adds a property-decorator API
that makes cells feel like native class attributes.

The insight: cells should feel like properties, not configuration objects.
A class with @value_cell attributes should "just work" as a sheet.

Examples:
    class BudgetSheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

        @value_cell
        def expenses(self) -> int:
            return 3000

        @formula_cell(depends_on=["income", "expenses"])
        def savings(self, income: int, expenses: int) -> int:
            return income - expenses

    sheet = BudgetSheet()
    sheet.income = 6000  # triggers re-evaluation
    print(sheet.savings)  # 3000
"""
from __future__ import annotations

import asyncio
import inspect
from typing import Any, Callable, TypeVar, Generic, get_type_hints
from pydantic import BaseModel

from quilt_pydantic_ai.cells import (
    Cell,
    CellKind,
    ValueCell,
    FormulaCell,
    ListenerCell,
    FormulaFn,
)
from quilt_pydantic_ai.engine import ReactiveEngine
from quilt_pydantic_ai.sheet import Sheet

T = TypeVar("T")


def value_cell(fn: Callable[[Any], T]) -> "_ValueCellDescriptor":
    """Decorator: mark a method as a value cell.

    Usage:
        class MySheet(ReactiveSheet):
            @value_cell
            def income(self) -> int:
                return 5000

    The method's return type becomes the cell's value type.
    The method's name (without the leading `_` or `get_`) becomes the path.

    The descriptor returns the cell's value when accessed and
    triggers reactive re-evaluation when set.
    """
    sig = inspect.signature(fn)
    return_type = sig.return_annotation
    if return_type is inspect.Signature.empty:
        return_type = Any

    path = fn.__name__.lstrip("_")
    if path.startswith("get_"):
        path = path[4:]

    return _ValueCellDescriptor(fn, path, return_type)


class _ValueCellDescriptor:
    """A descriptor that lazily creates a ValueCell on first access.

    This is the polyformalism move: in Swift, @Published is a property wrapper.
    In Pydantic, we use a descriptor. Same idea: defer the work to first use.

    Reading the attribute returns the cell's value (just like a regular attribute).
    Writing the attribute updates the cell and triggers reactive re-evaluation.
    """

    def __init__(self, fn: Callable, path: str, return_type: type) -> None:
        self.fn = fn
        self.path = path
        self.return_type = return_type
        self._cell: ValueCell | None = None

    def __set_name__(self, owner: type, name: str) -> None:
        if not self.path:
            self.path = name
        if self.path.startswith("get_"):
            self.path = self.path[4:]
        if self.path.startswith("compute_"):
            self.path = self.path[8:]

    def _get_cell(self, obj: Any) -> ValueCell:
        """Get or create the cell."""
        if self._cell is None:
            initial_value = self.fn(obj)
            self._cell = ValueCell(
                path=self.path,
                kind=CellKind.VALUE,
                value=initial_value,
                value_type=self.return_type,
            )
            # Register with the sheet if it exists
            if hasattr(obj, "_cells"):
                obj._cells[self.path] = self._cell
        return self._cell

    def __get__(self, obj: Any, objtype: type | None = None) -> Any:
        if obj is None:
            return self
        cell = self._get_cell(obj)
        return cell.value

    def __set__(self, obj: Any, value: Any) -> None:
        cell = self._get_cell(obj)
        old_value = cell.value
        cell.value = value
        # Trigger reactive re-evaluation if engine exists
        if hasattr(obj, "_engine") and obj._engine is not None and old_value != value:
            try:
                obj._engine.set(self.path, value)
            except (KeyError, RuntimeError):
                pass

    @property
    def cell(self) -> ValueCell | None:
        return self._cell


def formula_cell(depends_on: list[str] | None = None) -> Callable:
    """Decorator: mark a method as a formula cell.

    Usage:
        class MySheet(ReactiveSheet):
            @formula_cell(depends_on=["income", "expenses"])
            def savings(self, income: int, expenses: int) -> int:
                return income - expenses

    The method's parameters are matched against the depends_on list.
    """
    def decorator(fn: Callable) -> "_FormulaCellDescriptor":
        sig = inspect.signature(fn)
        return_type = sig.return_annotation
        if return_type is inspect.Signature.empty:
            return_type = Any

        path = fn.__name__.lstrip("_")
        if path.startswith("compute_"):
            path = path[8:]

        deps = depends_on or list(sig.parameters.keys())

        return _FormulaCellDescriptor(
            path=path,
            depends_on=deps,
            fn=fn,  # Pass the raw function; the descriptor wraps it
            return_type=return_type,
        )

    return decorator


class _FormulaCellDescriptor:
    """A descriptor for formula cells.

    Like _ValueCellDescriptor but the formula is computed each time.
    """

    def __init__(
        self,
        path: str,
        depends_on: list[str],
        fn: Callable,
        return_type: type,
    ) -> None:
        self.path = path
        self.depends_on = depends_on
        self._raw_fn = fn  # The unbound function
        self.return_type = return_type
        self._cell: FormulaCell | None = None
        self._bound_obj: Any = None

    def __set_name__(self, owner: type, name: str) -> None:
        if not self.path:
            self.path = name
        if self.path.startswith("get_"):
            self.path = self.path[4:]
        if self.path.startswith("compute_"):
            self.path = self.path[8:]

    def _make_formula_fn(self) -> Callable:
        """Make a formula fn that binds self and accepts a context."""
        obj = self._bound_obj
        deps = self.depends_on
        raw_fn = self._raw_fn

        def formula_fn(ctx: dict[str, Any]) -> Any:
            kwargs = {name: ctx[name] for name in deps if name in ctx}
            return raw_fn(obj, **kwargs)

        return formula_fn

    def _get_cell(self) -> FormulaCell:
        if self._cell is None:
            self._cell = FormulaCell(
                path=self.path,
                kind=CellKind.FORMULA,
                depends_on=self.depends_on,
                fn=self._make_formula_fn(),
            )
        return self._cell

    def __get__(self, obj: Any, objtype: type | None = None) -> Any:
        if obj is None:
            return self
        self._bound_obj = obj
        cell = self._get_cell()
        # Register with the sheet if it exists
        if hasattr(obj, "_cells"):
            obj._cells[cell.path] = cell
        return None  # Formula cells don't have a value attribute

    @property
    def cell(self) -> FormulaCell | None:
        return self._cell


def listener_cell(listens: str) -> Callable:
    """Decorator: mark a method as a listener cell.

    Usage:
        class MySheet(ReactiveSheet):
            @listener_cell(listens="savings")
            def on_savings_change(self, savings: int) -> None:
                print(f"Savings changed: {savings}")

    The listener fires when the listened-to cell's value changes.
    """
    def decorator(fn: Callable) -> "_ListenerCellDescriptor":
        path = f"on_{listens}_change"
        return _ListenerCellDescriptor(
            path=path,
            listens=listens,
            fn=fn,
        )
    return decorator


class _ListenerCellDescriptor:
    """A descriptor for listener cells."""

    def __init__(self, path: str, listens: str, fn: Callable) -> None:
        self.path = path
        self.listens = listens
        self._raw_fn = fn
        self._cell: ListenerCell | None = None
        self._bound_obj: Any = None

    def __set_name__(self, owner: type, name: str) -> None:
        if not self.path:
            self.path = name

    def _make_listener_fn(self) -> Callable:
        obj = self._bound_obj
        raw_fn = self._raw_fn

        def listener_fn(ctx: dict[str, Any]) -> None:
            # Take a single value from ctx matching the listened cell
            value = ctx.get(self.listens)
            return raw_fn(obj, value)

        return listener_fn

    def _get_cell(self) -> ListenerCell:
        if self._cell is None:
            self._cell = ListenerCell(
                path=self.path,
                kind=CellKind.LISTENER,
                listens=self.listens,
                fn=self._make_listener_fn(),
            )
        return self._cell

    def __get__(self, obj: Any, objtype: type | None = None) -> Any:
        if obj is None:
            return self
        self._bound_obj = obj
        cell = self._get_cell()
        if hasattr(obj, "_cells"):
            obj._cells[cell.path] = cell
        return None

    @property
    def cell(self) -> ListenerCell | None:
        return self._cell


class ReactiveSheet:
    """Base class for property-style Quilt sheets.

    Inspired by:
    - Swift's @Published (quilt-swift)
    - Python @property
    - The "cells as properties" insight from polyformalism

    Usage:
        class BudgetSheet(ReactiveSheet):
            @value_cell
            def income(self) -> int:
                return 5000

            @value_cell
            def expenses(self) -> int:
                return 3000

            @formula_cell(depends_on=["income", "expenses"])
            def savings(self, income: int, expenses: int) -> int:
                return income - expenses

        sheet = BudgetSheet()
        print(sheet.savings)  # 2000
        sheet.income = 6000
        print(sheet.savings)  # 3000
    """

    def __init__(self) -> None:
        self._engine: ReactiveEngine | None = None
        self._cells: dict[str, Cell] = {}
        self._collect_cells()

    def _collect_cells(self) -> None:
        """Collect all decorated cells from the class.

        Iterates over the class MRO to find all cell descriptors and
        triggers their registration. This ensures that formula and
        listener cells are in _cells even if they haven't been
        accessed directly.
        """
        # Walk the MRO to find all descriptors
        for klass in type(self).__mro__:
            for name, attr in klass.__dict__.items():
                if isinstance(attr, (
                    _ValueCellDescriptor,
                    _FormulaCellDescriptor,
                    _ListenerCellDescriptor,
                )):
                    # Force creation/registration
                    try:
                        _ = attr.__get__(self, type(self))
                    except Exception:
                        pass
        # Also pick up any directly-set Cell instances
        for name in dir(self):
            try:
                attr = getattr(self, name, None)
                if isinstance(attr, Cell) and attr.path:
                    if attr.path not in self._cells:
                        self._cells[attr.path] = attr
            except Exception:
                pass

    @property
    def sheet(self) -> Sheet:
        """Get the sheet representation."""
        return Sheet(
            name=self.__class__.__name__,
            cells=list(self._cells.values()),
        )

    @property
    def engine(self) -> ReactiveEngine:
        """Get the reactive engine, creating it on first access."""
        if self._engine is None:
            self._engine = ReactiveEngine(self.sheet)
        return self._engine

    def evaluate(self) -> dict[str, Any]:
        """Evaluate all formulas and fire all listeners."""
        return self.engine.evaluate()

    def snapshot(self) -> dict[str, Any]:
        """Take a snapshot of all current cell values."""
        return self.engine.snapshot()
