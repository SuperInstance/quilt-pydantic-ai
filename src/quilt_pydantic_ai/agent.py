"""
quilt_pydantic_ai.agent — Quilt as a Pydantic-AI agent.

This is the modern equivalent of PLATO's teacher-student relationship.
A Quilt agent is an LLM that has been given a typed sheet to reason over.
The agent can read the sheet, ask about cells, set values, and use the
sheet's reactive engine to compute its answers.

The connection to Tutor:
  - Tutor: a teacher writes a lesson; a student runs the lesson
  - Pydantic-AI: an engineer writes a typed agent; an LLM runs the agent
  - Tutor: the student can ask questions about lesson state
  - Pydantic-AI: the agent can ask about cell state
  - Tutor: the teacher can write reactive rules (arrows)
  - Pydantic-AI: the engineer can write formula cells

This is the original "agent-teaching-agent" pattern, but with
type safety, validation, and modern LLM integration.
"""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field

from quilt_pydantic_ai.cells import (
    AICell,
    Cell,
    CellKind,
    FormulaCell,
    ListenerCell,
    ValueCell,
)
from quilt_pydantic_ai.engine import ReactiveEngine
from quilt_pydantic_ai.sheet import Sheet


class AgentResponse(BaseModel):
    """A typed response from a Quilt agent.

    The agent returns both the answer and the cells it touched.
    This is the polyformalism insight: in Tutor, the lesson state is
    implicit. In Pydantic-AI, the touched cells are explicit.
    """

    answer: str
    touched_cells: list[str] = Field(default_factory=list)
    reasoning: str | None = None
    confidence: float = 1.0


class QuiltAgent:
    """A Quilt sheet wrapped as a Pydantic-AI agent.

    Usage:
        sheet = Sheet(name='budget', cells=[
            ValueCell(path='income', value=5000),
            FormulaCell(path='tax', depends_on=['income'],
                       fn=lambda ctx: ctx['income'] * 0.2),
        ])
        agent = QuiltAgent(sheet, system_prompt="You are a budget advisor.")
        response = await agent.ask("What's my tax?")
    """

    def __init__(
        self,
        sheet: Sheet,
        system_prompt: str | None = None,
        model: str = "gpt-4o",
    ) -> None:
        self.sheet = sheet
        self.engine = ReactiveEngine(sheet)
        self.system_prompt = system_prompt or (
            f"You are an agent that can read and modify a Quilt sheet "
            f"named '{sheet.name}'. The sheet has these cells: "
            f"{[c.path for c in sheet.cells]}. "
            f"You can use the tools get_cell, set_cell, and compute "
            f"to interact with the sheet."
        )
        self.model = model
        self._history: list[dict[str, Any]] = []

    def get(self, path: str) -> Any:
        """Get a cell value. Wraps engine.get()."""
        return self.engine.get(path)

    def set(self, path: str, value: Any) -> None:
        """Set a value cell. Triggers reactive re-eval."""
        self.engine.set(path, value)
        self._history.append({"action": "set", "path": path, "value": value})

    def add_cell(self, cell: Cell) -> None:
        """Add a new cell to the sheet."""
        self.sheet.cells.append(cell)
        self._history.append({"action": "add", "path": cell.path})

    async def ask(self, question: str) -> AgentResponse:
        """Ask the agent a question. The agent can use the sheet as context.

        This is the modern equivalent of a student asking a question
        in a PLATO lesson. The agent has access to the sheet's state
        and can compute answers using the reactive engine.
        """
        try:
            from pydantic_ai import Agent
            agent = Agent(
                model=self.model,
                result_type=AgentResponse,
                system_prompt=self.system_prompt,
            )
            snapshot = self.engine.snapshot()
            prompt = (
                f"Sheet state: {snapshot}\n\n"
                f"Question: {question}\n\n"
                f"Use the sheet's state to answer. If you need to "
                f"compute something, explain your reasoning."
            )
            result = await agent.run(prompt)
            return result.data
        except ImportError:
            # Fallback when pydantic-ai is not installed
            return AgentResponse(
                answer=f"[Pydantic-AI not installed. Would answer: {question}]",
                touched_cells=[],
                reasoning="Pydantic-AI is an optional dependency.",
            )

    @property
    def history(self) -> list[dict[str, Any]]:
        """The history of all cell modifications. Useful for audit."""
        return list(self._history)

    def explain(self) -> str:
        """Return a human-readable explanation of the sheet."""
        lines = [f"Quilt Sheet: {self.sheet.name}", "=" * 40]
        for cell in self.sheet.cells:
            if isinstance(cell, ValueCell):
                lines.append(f"  {cell.path} (value) = {cell.value!r}")
            elif isinstance(cell, FormulaCell):
                deps = ", ".join(cell.depends_on)
                lines.append(f"  {cell.path} (formula) = f({deps})")
            elif isinstance(cell, ListenerCell):
                lines.append(f"  {cell.path} (listener on {cell.listens})")
            elif isinstance(cell, AICell):
                lines.append(f"  {cell.path} (AI) prompt={cell.prompt[:50]!r}...")
        return "\n".join(lines)
