"""
Tests for the QuiltAgent.
"""
import pytest
from quilt_pydantic_ai import (
    Sheet,
    ValueCell,
    FormulaCell,
    QuiltAgent,
)


def test_agent_basic():
    """An agent can be created from a sheet."""
    sheet = Sheet(name="budget", cells=[
        ValueCell(path="income", value=5000),
        ValueCell(path="expenses", value=3000),
        FormulaCell(path="savings", depends_on=["income", "expenses"],
                    fn=lambda ctx: ctx["income"] - ctx["expenses"]),
    ])
    agent = QuiltAgent(sheet)
    assert agent.get("income") == 5000
    assert agent.get("savings") == 2000


def test_agent_set_updates_sheet():
    """Setting a value updates the sheet and triggers re-eval."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
        FormulaCell(path="b", depends_on=["a"],
                    fn=lambda ctx: ctx["a"] * 10),
    ])
    agent = QuiltAgent(sheet)
    assert agent.get("b") == 10
    agent.set("a", 5)
    assert agent.get("b") == 50


def test_agent_history():
    """The agent tracks its modification history."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
    ])
    agent = QuiltAgent(sheet)
    agent.set("a", 5)
    agent.set("a", 10)
    assert len(agent.history) == 2
    assert agent.history[0]["value"] == 5
    assert agent.history[1]["value"] == 10


def test_agent_explain():
    """The explain() method returns a human-readable description."""
    sheet = Sheet(name="budget", cells=[
        ValueCell(path="income", value=5000),
        ValueCell(path="expenses", value=3000),
        FormulaCell(path="savings", depends_on=["income", "expenses"],
                    fn=lambda ctx: ctx["income"] - ctx["expenses"]),
    ])
    agent = QuiltAgent(sheet)
    explanation = agent.explain()
    assert "Quilt Sheet: budget" in explanation
    assert "income (value) = 5000" in explanation
    assert "savings (formula) = f(income, expenses)" in explanation


def test_agent_add_cell():
    """An agent can add new cells."""
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
    ])
    agent = QuiltAgent(sheet)
    agent.add_cell(ValueCell(path="b", value=2))
    assert agent.get("b") == 2


def test_agent_ask_fallback(monkeypatch):
    """ask() returns a fallback when pydantic-ai is not installed."""
    import sys
    monkeypatch.setitem(sys.modules, "pydantic_ai", None)  # makes the import fail
    sheet = Sheet(name="t", cells=[
        ValueCell(path="a", value=1),
    ])
    agent = QuiltAgent(sheet)
    import asyncio
    response = asyncio.run(agent.ask("What is a?"))
    assert "Pydantic-AI" in response.answer or "answer" in response.answer.lower()


def test_agent_ask_through_pydantic_ai():
    """ask() works against the installed pydantic-ai, with a stand-in model."""
    import asyncio
    from pydantic_ai.models.test import TestModel

    sheet = Sheet(name="t", cells=[ValueCell(path="a", value=1)])
    agent = QuiltAgent(sheet, model=TestModel(custom_output_args={"answer": "a is 1"}))
    assert asyncio.run(agent.ask("What is a?")).answer == "a is 1"


def test_sheet_json_schema():
    """The README promises a JSON schema for a sheet."""
    sheet = Sheet(name="t", cells=[ValueCell(path="a", value=1)])
    assert "properties" in sheet.model_json_schema()
