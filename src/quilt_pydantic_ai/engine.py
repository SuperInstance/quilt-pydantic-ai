"""
quilt_pydantic_ai.engine — The reactive evaluation engine.

This is the runtime that evaluates a Sheet. When a value cell changes,
the engine re-evaluates all formula cells that depend on it, in
dependency order, and fires all listeners.

Compare to the Tutor version:
  - Tutor: a polling loop in a lesson (arrow chains)
  - Pydantic: an event-driven evaluation with async listeners
  - Tutor: sequential evaluation in a single thread
  - Pydantic: asyncio for concurrent listener firing
  - Tutor: no memoization (every poll re-evaluates)
  - Pydantic: optional memoization via `cached=True` on FormulaCell

The polyformalism insight: a reactive engine is "a thing that watches
for changes and re-computes dependents." The mechanism differs, but
the model is identical.
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict, deque
from typing import Any

from quilt_pydantic_ai.cells import (
    Cell,
    CellKind,
    ValueCell,
    FormulaCell,
    ListenerCell,
    APICell,
    AICell,
)
from quilt_pydantic_ai.sheet import Sheet

logger = logging.getLogger(__name__)


class ReactiveEngine:
    """The reactive evaluation engine.

    Usage:
        engine = ReactiveEngine()
        engine.load(sheet)
        engine.set('income', 6000)  # triggers re-evaluation
        result = engine.get('savings_rate')
    """

    def __init__(self, sheet: Sheet | None = None) -> None:
        self.sheet: Sheet | None = None
        self._dirty: set[str] = set()
        self._listener_log: list[tuple[str, dict[str, Any]]] = []
        self._last_seen: dict[str, Any] = {}
        if sheet is not None:
            self.load(sheet)

    def load(self, sheet: Sheet) -> None:
        """Load a sheet into the engine."""
        self.sheet = sheet
        self._dirty = set()
        self._listener_log = []
        # Initialize _last_seen with the current values so the first
        # evaluate() doesn't fire listeners for unchanged state
        self._last_seen = {}
        for cell in sheet.cells:
            if isinstance(cell, ListenerCell):
                listened_cell = sheet.find(cell.listens)
                if listened_cell is not None:
                    self._last_seen[cell.path] = getattr(listened_cell, "value", None)

    def get(self, path: str) -> Any:
        """Get the current value of a cell.

        If the cell is a formula, compute it on demand.
        """
        if self.sheet is None:
            raise RuntimeError("No sheet loaded")
        cell = self.sheet.find(path)
        if cell is None:
            raise KeyError(f"Cell '{path}' not found")
        if isinstance(cell, FormulaCell):
            return self._evaluate_formula(cell)
        if isinstance(cell, ValueCell):
            return cell.value
        if isinstance(cell, (APICell, AICell)):
            return cell.value
        return getattr(cell, "value", None)

    def set(self, path: str, value: Any) -> None:
        """Set the value of a value cell. Triggers reactive re-evaluation.

        This is the entry point of reactivity. When you call set(), the
        engine marks the cell as dirty, finds all dependents, and
        re-evaluates them in dependency order.
        """
        if self.sheet is None:
            raise RuntimeError("No sheet loaded")
        old_value = self.get(path)
        self.sheet.set(path, value)
        if old_value != value:
            self._dirty.add(path)
            self._cascade(path)

    def _cascade(self, path: str) -> None:
        """Mark all cells that depend on `path` as dirty."""
        if self.sheet is None:
            return
        queue = deque(self.sheet.dependents(path))
        while queue:
            dep_path = queue.popleft()
            self._dirty.add(dep_path)
            queue.extend(self.sheet.dependents(dep_path))

    def _evaluate_formula(self, cell: FormulaCell) -> Any:
        """Evaluate a formula cell against the current sheet context."""
        if self.sheet is None:
            raise RuntimeError("No sheet loaded")
        ctx = {dep: self.get(dep) for dep in cell.depends_on}
        return cell.compute(ctx)

    def evaluate(self) -> dict[str, Any]:
        """Evaluate all dirty cells in dependency order. Fire listeners.

        Returns a snapshot of all cell values after evaluation.
        """
        if self.sheet is None:
            raise RuntimeError("No sheet loaded")

        # Get cells in topo order
        topo = self.sheet.topo_order()

        # First pass: evaluate formulas
        for path in topo:
            cell = self.sheet.find(path)
            if isinstance(cell, FormulaCell):
                self._evaluate_formula(cell)

        # Second pass: fire listeners
        for path in topo:
            cell = self.sheet.find(path)
            if isinstance(cell, ListenerCell):
                # Only fire if the listened-to value changed
                current = self.get(cell.listens)
                if self._last_seen.get(path) == current:
                    continue
                self._last_seen[path] = current
                ctx = {p: self.get(p) for p in self.sheet.topo_order()}
                self._listener_log.append((path, ctx))
                # Run the listener (async or sync)
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(cell.fire(ctx))
                except RuntimeError:
                    # No running loop, run synchronously
                    cell.fire_sync(ctx)

        # Clear dirty set
        self._dirty.clear()

        return {p: self.get(p) for p in topo}

    def snapshot(self) -> dict[str, Any]:
        """Take a snapshot of all cell values."""
        if self.sheet is None:
            return {}
        return {c.path: self.get(c.path) for c in self.sheet.cells}

    @property
    def listener_log(self) -> list[tuple[str, dict[str, Any]]]:
        """Log of all listener firings. Useful for debugging."""
        return list(self._listener_log)
