"""
Tests for the query module.
"""
import pytest
from quilt_pydantic_ai import (
    Sheet,
    ValueCell,
    FormulaCell,
    CellQuery,
    CellKind,
)


def test_where_by_kind():
    """where() filters by kind."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
        FormulaCell(path="c", depends_on=["a"],
                    fn=lambda ctx: ctx["a"] + 1),
    ])
    formulas = sheet.where(kind=CellKind.FORMULA)
    assert len(formulas) == 1
    assert formulas[0].path == "c"


def test_where_by_path():
    """where() filters by path."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="user.name", value="Alice"),
        ValueCell(path="user.age", value=30),
        ValueCell(path="product.name", value="Widget"),
    ])
    user_cells = sheet.where(path="user.name")
    assert len(user_cells) == 1
    assert user_cells[0].path == "user.name"


def test_where_in():
    """where() with __in operator."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1, tags=["x"]),
        ValueCell(path="b", value=2, tags=["y"]),
        ValueCell(path="c", value=3, tags=["x", "y"]),
    ])
    x_cells = sheet.where(tags__in=["x"])
    paths = [c.path for c in x_cells]
    assert set(paths) == {"a", "c"}


def test_where_contains():
    """where() with __contains operator."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1, tags=["critical", "production"]),
        ValueCell(path="b", value=2, tags=["test"]),
    ])
    critical = sheet.where(tags__contains="critical")
    assert len(critical) == 1
    assert critical[0].path == "a"


def test_where_predicate():
    """where() with custom predicate."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="user.b", value=2),
        ValueCell(path="user.c", value=3),
    ])
    user_paths = sheet.where(path=lambda p: p.startswith("user."))
    paths = [c.path for c in user_paths]
    assert set(paths) == {"user.b", "user.c"}


def test_select():
    """select() projects cells to a new form."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
    ])
    paths = sheet.query().select(lambda c: c.path)
    assert paths == ["a", "b"]


def test_kinds():
    """kinds() counts cells by kind."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
        FormulaCell(path="c", depends_on=["a"],
                    fn=lambda ctx: ctx["a"] + 1),
    ])
    kinds = sheet.query().kinds()
    assert kinds["value"] == 2
    assert kinds["formula"] == 1


def test_chained_where():
    """Multiple where() calls chain."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1, tags=["x"]),
        ValueCell(path="b", value=2, tags=["x"]),
        FormulaCell(path="c", depends_on=["a"],
                    fn=lambda ctx: ctx["a"] + 1, tags=["x"]),
        FormulaCell(path="d", depends_on=["b"],
                    fn=lambda ctx: ctx["b"] + 1, tags=["y"]),
    ])
    x_formulas = sheet.where(kind=CellKind.FORMULA).where(tags__contains="x")
    assert len(x_formulas) == 1
    assert x_formulas[0].path == "c"


def test_query_first():
    """first() returns the first cell or None."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
    ])
    assert sheet.query().first().path == "a"
    empty = CellQuery([])
    assert empty.first() is None


def test_query_any_all():
    """any() and all() check for non-empty."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
    ])
    assert sheet.query().any()
    assert CellQuery([]).any() is False


def test_query_iteration():
    """CellQuery is iterable."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        ValueCell(path="b", value=2),
    ])
    paths = [c.path for c in sheet.query()]
    assert paths == ["a", "b"]
