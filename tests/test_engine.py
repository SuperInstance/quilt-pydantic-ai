"""
Tests for the reactive engine.
"""
import pytest
from quilt_pydantic_ai import (
    Sheet,
    ValueCell,
    FormulaCell,
    ListenerCell,
    ReactiveEngine,
)


def test_simple_value():
    """A value cell holds a value."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="x", value=42),
    ])
    engine = ReactiveEngine(sheet)
    assert engine.get("x") == 42


def test_formula_evaluates():
    """A formula cell computes from dependencies."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=2),
        ValueCell(path="b", value=3),
        FormulaCell(path="sum", depends_on=["a", "b"],
                    fn=lambda ctx: ctx["a"] + ctx["b"]),
    ])
    engine = ReactiveEngine(sheet)
    assert engine.get("sum") == 5


def test_set_triggers_re_evaluation():
    """Changing a value re-evaluates the formula."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=2),
        ValueCell(path="b", value=3),
        FormulaCell(path="sum", depends_on=["a", "b"],
                    fn=lambda ctx: ctx["a"] + ctx["b"]),
    ])
    engine = ReactiveEngine(sheet)
    assert engine.get("sum") == 5
    engine.set("a", 10)
    assert engine.get("sum") == 13


def test_listener_fires_on_change():
    """A listener fires when its watched cell changes."""
    fired = []

    def listener_fn(ctx):
        fired.append(ctx["x"])

    sheet = Sheet(name="t", cells=[
        ValueCell(path="x", value=1),
        ListenerCell(path="on_x", listens="x", fn=listener_fn),
    ])
    engine = ReactiveEngine(sheet)
    engine.set("x", 2)
    engine.evaluate()
    assert 2 in fired


def test_listener_does_not_fire_when_unchanged():
    """A listener does not fire if the value didn't change."""
    fired = []

    def listener_fn(ctx):
        fired.append(ctx["x"])

    sheet = Sheet(name="t", cells=[
        ValueCell(path="x", value=1),
        ListenerCell(path="on_x", listens="x", fn=listener_fn),
    ])
    engine = ReactiveEngine(sheet)
    engine.set("x", 1)  # same value
    engine.evaluate()
    assert fired == []


def test_chain_of_formulas():
    """Formula cells can depend on other formula cells."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
        FormulaCell(path="c", depends_on=["a", "b"],
                    fn=lambda ctx: ctx["a"] + ctx["b"]),
        FormulaCell(path="d", depends_on=["c"],
                    fn=lambda ctx: ctx["c"] * 2),
    ])
    engine = ReactiveEngine(sheet)
    assert engine.get("d") == 6
    engine.set("a", 10)
    assert engine.get("d") == 24


def test_dependents():
    """dependents() returns all cells that depend on a path."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="x", value=1),
        FormulaCell(path="y", depends_on=["x"],
                    fn=lambda ctx: ctx["x"] + 1),
        FormulaCell(path="z", depends_on=["x"],
                    fn=lambda ctx: ctx["x"] * 2),
    ])
    assert sheet.dependents("x") == ["y", "z"]


def test_topo_order():
    """topo_order() returns cells in dependency order."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
        FormulaCell(path="sum", depends_on=["a", "b"],
                    fn=lambda ctx: ctx["a"] + ctx["b"]),
    ])
    order = sheet.topo_order()
    assert order.index("a") < order.index("sum")
    assert order.index("b") < order.index("sum")


def test_duplicate_paths_rejected():
    """Sheets reject cells with duplicate paths."""
    with pytest.raises(ValueError, match="Duplicate cell paths"):
        Sheet(name="t", cells=[
            ValueCell(path="x", value=1),
            ValueCell(path="x", value=2),
        ])


def test_missing_dependency_rejected():
    """Sheets reject cells with dependencies that don't exist."""
    with pytest.raises(ValueError, match="depends on 'y' which doesn't exist"):
        Sheet(name="t", cells=[
            ValueCell(path="x", value=1),
            FormulaCell(path="f", depends_on=["y"],
                        fn=lambda ctx: ctx["y"] + 1),
        ])


def test_snapshot():
    """snapshot() returns all current cell values."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
        FormulaCell(path="c", depends_on=["a", "b"],
                    fn=lambda ctx: ctx["a"] + ctx["b"]),
    ])
    engine = ReactiveEngine(sheet)
    snap = engine.snapshot()
    assert snap == {"a": 1, "b": 2, "c": 3}


def test_formula_must_have_dependency():
    """A formula cell with no dependencies is invalid."""
    with pytest.raises(ValueError, match="must depend on at least one"):
        FormulaCell(path="x", depends_on=[], fn=lambda ctx: 42)


def test_evaluate_returns_snapshot():
    """evaluate() returns a snapshot of all values."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        FormulaCell(path="b", depends_on=["a"],
                    fn=lambda ctx: ctx["a"] * 2),
    ])
    engine = ReactiveEngine(sheet)
    engine.set("a", 5)
    result = engine.evaluate()
    assert result["a"] == 5
    assert result["b"] == 10
