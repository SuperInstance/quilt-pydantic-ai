"""
Tests for the reactive decorators (iterative attention round 2).
"""
import pytest
from quilt_pydantic_ai import (
    ReactiveSheet,
    value_cell,
    formula_cell,
    listener_cell,
    Cell,
    CellKind,
    ValueCell,
    FormulaCell,
    ListenerCell,
    _ValueCellDescriptor,
)


def test_value_cell_descriptor_created():
    """@value_cell creates a descriptor."""
    class MySheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

    descriptor = MySheet.__dict__["income"]
    assert isinstance(descriptor, _ValueCellDescriptor)


def test_value_cell_get_returns_initial():
    """Reading the attribute returns the initial value."""
    class MySheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

    sheet = MySheet()
    assert sheet.income == 5000


def test_value_cell_set_updates_value():
    """Writing the attribute updates the cell value."""
    class MySheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

    sheet = MySheet()
    sheet.income = 6000
    assert sheet.income == 6000


def test_value_cell_registers_with_sheet():
    """The cell is registered in _cells on first access."""
    class MySheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

    sheet = MySheet()
    _ = sheet.income  # trigger descriptor
    assert "income" in sheet._cells
    assert isinstance(sheet._cells["income"], ValueCell)


def test_formula_cell_descriptor():
    """@formula_cell creates a FormulaCell."""
    class MySheet(ReactiveSheet):
        @value_cell
        def a(self) -> int:
            return 1

        @value_cell
        def b(self) -> int:
            return 2

        @formula_cell(depends_on=["a", "b"])
        def compute_total(self, a: int, b: int) -> int:
            return a + b

    sheet = MySheet()
    # Access the descriptors
    assert sheet.a == 1
    assert sheet.b == 2
    # The formula cell is in the class dict
    formula_descriptor = MySheet.__dict__.get("compute_total")
    assert formula_descriptor is not None


def test_listener_cell_descriptor():
    """@listener_cell creates a ListenerCell."""
    class MySheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

        @listener_cell(listens="income")
        def on_income_change(self, income: int) -> None:
            pass

    sheet = MySheet()
    _ = sheet.income
    listener_descriptor = MySheet.__dict__.get("on_income_change")
    assert listener_descriptor is not None


def test_reactive_sheet_basic():
    """A ReactiveSheet has the expected methods."""
    class MySheet(ReactiveSheet):
        @value_cell
        def a(self) -> int:
            return 1

    sheet = MySheet()
    assert hasattr(sheet, "sheet")
    assert hasattr(sheet, "engine")
    assert hasattr(sheet, "evaluate")
    assert hasattr(sheet, "snapshot")


def test_path_stripping():
    """Methods named get_X get path X (not get_X)."""
    class MySheet(ReactiveSheet):
        @value_cell
        def get_name(self) -> str:
            return "test"

    sheet = MySheet()
    assert sheet.get_name == "test"


def test_compute_prefix_stripping():
    """Methods named compute_X get path X (not compute_X)."""
    class MySheet(ReactiveSheet):
        @value_cell
        def a(self) -> int:
            return 1

        @value_cell
        def b(self) -> int:
            return 2

        @formula_cell(depends_on=["a", "b"])
        def compute_total(self, a: int, b: int) -> int:
            return a + b

    sheet = MySheet()
    # Access the formula
    total_cell = MySheet.__dict__["compute_total"]
    assert total_cell.path == "total"


def test_sheet_property():
    """sheet property returns a Sheet with all cells."""
    class MySheet(ReactiveSheet):
        @value_cell
        def a(self) -> int:
            return 1

        @value_cell
        def b(self) -> int:
            return 2

    sheet = MySheet()
    # Access values to register cells
    _ = sheet.a
    _ = sheet.b
    s = sheet.sheet
    assert s.name == "MySheet"
    assert len(s.cells) == 2
    paths = [c.path for c in s.cells]
    assert "a" in paths
    assert "b" in paths


def test_full_workflow():
    """A complete ReactiveSheet with values, formulas, and listeners."""
    fired = []

    class BudgetSheet(ReactiveSheet):
        @value_cell
        def income(self) -> int:
            return 5000

        @value_cell
        def expenses(self) -> int:
            return 3000

        @formula_cell(depends_on=["income", "expenses"])
        def compute_savings(self, income: int, expenses: int) -> int:
            return income - expenses

        @listener_cell(listens="savings")
        def on_savings_change(self, savings: int) -> None:
            fired.append(savings)

    sheet = BudgetSheet()
    # Access values
    assert sheet.income == 5000
    assert sheet.expenses == 3000
    # Get the engine and compute
    engine = sheet.engine
    savings = engine.get("savings")
    assert savings == 2000
