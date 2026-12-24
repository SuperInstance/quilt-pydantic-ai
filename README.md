# 🐍 quilt-pydantic-ai

> **Quilt as a type-safe Pydantic-AI agent.** The modern descendant of PLATO Tutor. Where Tutor was the authoring language for teachers in 1970, Pydantic-AI is the authoring framework for engineers in 2026. Both are designed for users who want to express structured knowledge — Tutor for human teachers, Pydantic-AI for AI engineers. The DNA is identical.

<p align="center">
  <img src="assets/splash.png" alt="quilt-pydantic-ai: type-safe agent authoring" width="800">
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> •
  <a href="#the-philosophy">Philosophy</a> •
  <a href="#concrete-proof">Concrete proof</a> •
  <a href="#tutor-vs-pydantic-ai">Tutor vs Pydantic-AI</a> •
  <a href="#real-world-scenarios">Scenarios</a> •
  <a href="#polyformalism">Polyformalism</a>
</p>

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](./LICENSE)
[![version](https://img.shields.io/badge/version-0.1.0-orange.svg)](./pyproject.toml)
[![python](https://img.shields.io/badge/python-%3E%3D3.11-blue.svg)](./pyproject.toml)
[![tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)](./tests)
[![pydantic](https://img.shields.io/badge/pydantic-v2-blue.svg)](https://docs.pydantic.dev/)
[![pydantic--ai](https://img.shields.io/badge/pydantic--ai-ready-purple.svg)](https://github.com/pydantic/pydantic-ai)

---

## ✦ Why this exists

PLATO Tutor was the original "agent-teaching-agent" framework. A teacher wrote a lesson. A student ran the lesson. The system enforced structure. The student learned. The teacher could see what the student did.

Pydantic-AI is the modern equivalent. An engineer writes a typed agent. An LLM runs the agent. The system enforces structure (via Pydantic models). The LLM learns from the schema. The engineer can see what the LLM did.

The DNA is the same:
- **Tutor:** units, lessons, arrows. **Pydantic-AI:** cells, sheets, formulas.
- **Tutor:** cross-lesson references via notes. **Pydantic-AI:** cross-sheet references via `quilt://` URIs.
- **Tutor:** Fortran backend. **Pydantic-AI:** Python + optional Pydantic-AI LLM calls.
- **Tutor:** teachers wrote lessons. **Pydantic-AI:** engineers write sheets.

This repo is the polyformalism port of Quilt to Pydantic-AI. The same model, expressed in the language of modern type-safe agent authoring.

## ✦ The philosophy

The Quilt model is language-independent. It's:
1. **A cell** — a typed unit of state
2. **A sheet** — a collection of cells with dependencies
3. **A reactive engine** — evaluates formulas, fires listeners

In TypeScript, the model is: a value, a function, a callback. In Tutor, the model is: a global variable, a Fortran subroutine, a polling unit. In Pydantic-AI, the model is: a Pydantic model, a typed function, an async callable.

The Pydantic-AI version emphasizes:
- **Type safety** — every cell is a Pydantic model. You can't put a string in an int cell. You can't have a formula without dependencies. The schema is the contract.
- **Validation** — invalid sheets fail at construction time, not at runtime.
- **Serialization** — sheets serialize to JSON for federation, persistence, and sharing.
- **Agent integration** — `QuiltAgent` puts a snapshot of the sheet into the prompt and returns a typed answer. Giving the model tools to read and set cells is not built yet.

The polyformalism insight: **Pydantic is to Pydantic-AI what Fortran was to Tutor.** Both are the "trusted" layer beneath a higher-level authoring system. Both provide type safety and validation. Both let the higher layer be declarative.

## ✦ Concrete proof

### 1. A simple sheet

```python
from quilt_pydantic_ai import Sheet, ValueCell, FormulaCell, ReactiveEngine

sheet = Sheet(name="budget", cells=[
    ValueCell(path="income", value=5000),
    ValueCell(path="expenses", value=3000),
    FormulaCell(
        path="savings",
        depends_on=["income", "expenses"],
        fn=lambda ctx: ctx["income"] - ctx["expenses"],
    ),
])

engine = ReactiveEngine(sheet)
print(engine.get("savings"))  # 2000
```

### 2. Reactive evaluation

```python
engine.set("income", 6000)  # triggers re-evaluation
print(engine.get("savings"))  # 3000
```

### 3. A listener

```python
from quilt_pydantic_ai import ListenerCell

def on_savings_change(ctx):
    print(f"Savings changed to: {ctx['savings']}")

sheet.cells.append(
    ListenerCell(path="on_savings", listens="savings", fn=on_savings_change)
)
engine.evaluate()
engine.set("income", 8000)
engine.evaluate()  # listener fires
```

### 4. An AI cell

```python
from quilt_pydantic_ai import AICell

sheet.cells.append(
    AICell(
        path="advice",
        prompt="Given income={income} and expenses={expenses}, what should I do?",
        system="You are a financial advisor.",
        model="gpt-4o",
    )
)

from quilt_pydantic_ai import QuiltAgent

agent = QuiltAgent(sheet)  # needs OPENAI_API_KEY
response = await agent.ask("Should I save more?")
print(response.answer)
```

### 5. A full agent

```python
agent = QuiltAgent(
    sheet,
    system_prompt="You are a budget advisor. Use the sheet to compute answers.",
    model="openai:gpt-4o",
)

response = await agent.ask(
    "If I increase my income by 10%, what would my savings rate be?"
)
# The model is shown a snapshot of the sheet; it cannot change cells
print(response.answer)
print(response.touched_cells)  # cells the model says it used
print(response.reasoning)      # the model's own explanation
```

### 6. Schema generation

```python
# Pydantic gives you JSON schema for free
print(sheet.model_dump_json(indent=2))
# {
#   "name": "budget",
#   "version": "0.1.0",
#   "cells": [
#     {"path": "income", "kind": "value", "value": 5000, ...},
#     ...
#   ]
# }

# And OpenAPI
import json
print(json.dumps(sheet.model_json_schema(), indent=2))
```

## ✦ Tutor vs Pydantic-AI

The deep connection between Tutor (1970) and Pydantic-AI (2026):

| Concern | Tutor (1970) | Pydantic-AI (2026) |
|---|---|---|
| **Author** | Teacher | Engineer |
| **Student** | Human | LLM |
| **Authoring language** | Tutor | Python + Pydantic |
| **Structured state** | Global variables ($income) | Typed Pydantic models |
| **Validation** | Type system (limited) | Pydantic validators (rich) |
| **Cross-references** | `note.foo` | `quilt://...` |
| **Computation backend** | Fortran | Python (or Rust via polyformalism) |
| **Reactive evaluation** | Polling units | Callback chain |
| **Multi-user** | Built into PLATO | Federation via `quilt-mesh` |
| **The interesting thing** | Agents teaching humans | Agents teaching agents |

Pydantic-AI is essentially Tutor for the LLM era. The same authoring pattern: a structured way to express knowledge for a non-code consumer. The consumer changed (human → LLM). The pattern didn't.

## ✦ Real-world scenarios

**🤖 LLM agent that uses a typed state** — An LLM agent needs to reason over a complex business state. You give it a Pydantic-typed Quilt sheet. The agent reads cells, computes formulas, fires listeners. The sheet enforces structure. The agent doesn't have to.

**📊 Type-safe data pipelines** — A data team builds a sheet of business metrics. The formulas are typed. The dependencies are explicit. The reactive engine computes everything in order. When a new data source arrives, only the dependents are recomputed. Memoization is built in.

**🔌 Federated agent systems** — One team owns the customer sheet. Another team owns the product sheet. The sheets are federated via `quilt://` URIs. An LLM agent can ask questions that span both sheets. The reactive engine handles the cross-sheet dependencies.

**🎓 Tutorial agents** — A team builds a tutoring agent. The sheet describes the curriculum. The formulas compute "what topic to teach next" based on the student's progress. The listeners notify the student when they complete a unit. This is PLATO's vision, restored for the LLM era.

**🛡️ Type-safe compliance** — A compliance agent reads a Quilt sheet of regulations. The sheet is type-checked. The agent can't hallucinate fields that don't exist. The reactive engine ensures the agent always sees current data.

## ✦ Polyformalism

This repo is part of the **Quilt polyformalism** — the same model expressed in 12 different languages. Each language reveals a different facet of the model.

| Language | What it reveals | What needs workarounds |
|---|---|---|
| TypeScript (canonical) | Reactive evaluation is natural | Hides the state machine structure |
| **Tutor (1970)** | Multi-user cells are the default | No closures, no async, no nested data |
| **Pydantic-AI (this)** | Type safety is the contract | Async overhead, no global state |
| Mojo | SIMD-friendly cell evaluation | Young ecosystem |
| Julia | Multiple dispatch = cell kinds | No first-class sheets |
| Chapel | Distributed cell evaluation | Verbose syntax |
| COBOL | Hierarchical cells map to divisions | No closures |
| C | The mathematical core | No reactivity, just procedure calls |
| C++ | Type-erased cell kinds | Templates explode |
| C# | The enterprise-friendly version | Heavy runtime |
| Metal | GPU-evaluated cells | Host-device split |
| Swift | Actors = cell isolation | Verbose for simple sheets |

The polyformalism methodology:
1. Express the same model in each language
2. Note what works crazy well
3. Note what needs crazy workarounds
4. Use the differences to learn what's essential vs accidental

## ✦ How it fits in the ecosystem

```
                    ┌────────────────────┐
                    │   Quilt core (TS)  │  ← canonical implementation
                    └──────────┬─────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
 ┌──────▼──────┐       ┌──────▼──────┐       ┌───────▼──────┐
 │ quilt-tutor │       │ quilt-pydan │       │ quilt-mojo   │
 │ (1970)      │       │ tic-ai (this)│       │ (2025)       │
 └──────┬──────┘       └──────┬──────┘       └───────┬──────┘
        │                      │                      │
        │   ┌──────────────────┼──────────────────┐   │
        │   │                  │                  │   │
        ▼   ▼                  ▼                  ▼   ▼
   quilt-c, quilt-cpp, quilt-chapel, quilt-julia, quilt-csharp,
   quilt-cobol, quilt-metal, quilt-swift
```

The Pydantic-AI version is the **production Python** path. It connects to the rest of the Quilt ecosystem:
- **@quilt/core** — the canonical engine
- **@quilt/mesh** — federation (use Pydantic-AI sheets across instances)
- **@quilt/agent** — agent substrate (Pydantic-AI sheets are first-class agents)
- **@quilt/rag** — use sheets as RAG context for LLMs
- **@quilt/elf** — invisible elves (Pydantic-AI sheets are ideal elf state)

## ✦ Why you should care

If you've ever wanted to give an LLM a typed state to reason over. If you've ever wanted validation to be the contract between you and the agent. If you've ever wanted the cell model to be Pydantic-native. If you've ever wanted to use the same authoring pattern that PLATO Tutor pioneered in 1970, but with modern tools.

This is for you.

## ✦ Try it right now

Not on PyPI yet, so install from a clone (Python 3.11 or newer):

```bash
git clone https://github.com/SuperInstance/quilt-pydantic-ai
cd quilt-pydantic-ai
pip install -e ".[dev]"
pytest tests/
```

Or read the [polyformalism page](https://superinstance.dev/polyformalism.html), which compares the languages.

## ✦ License

Apache 2.0. See [LICENSE](./LICENSE).

---

**Tutor taught humans. Pydantic-AI teaches AIs. The pattern is the same.**
