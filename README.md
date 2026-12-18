# 🧰 Agent Development Kit: learn agents by building an SDK from scratch

A hands-on learning repository. We follow
[*An Illustrated Guide to AI Agents*](https://github.com/HandsOnLLM/An-Illustrated-Guide-To-AI-Agents)
(Grootendorst & Alammar) and its `TinyAgent`, fill the gaps with the
[roadmap.sh AI Agents roadmap](docs/refs/ai-agents.pdf), and end up with our **own agentic SDK** plus real agents built on it.

```
 STAGE 1 · FOUNDATIONS     STAGE 2 · THE SDK         STAGE 3 · REAL AGENTS       STAGE 4 · PRODUCTION
 19 notebooks         ──▶  `agentkit` package   ──▶  8 agents on agentkit   ──▶  `prodkit`: 11 modules + capstone
 learn by building tiny/   spec-driven tests         single · multi · special.   durable · secure · observable · served
```

📍 **Where am I?** → [PROGRESS.md](PROGRESS.md) · **What's the plan?** → [ROADMAP.md](ROADMAP.md)

## Quick start

```powershell
uv sync
```

```powershell
Copy-Item .env.example .env
```

Then install a local model ([docs/guides/llm-setup.md](docs/guides/llm-setup.md)) and start Stage 1:

```powershell
cd stage1_foundations; uv run jupyter lab
```

Check your progress at any time:

```powershell
uv run python scripts/progress.py
```

## Repository map

```
agent_development_kit/
├── ROADMAP.md                 the 4-stage learning plan, mapped to book chapters + roadmap.sh topics
├── PROGRESS.md                checklist ticked by notebooks / scripts (your progress)
├── CLAUDE.md                  makes Claude Code act as your tutor in this repo
├── scripts/progress.py        status · next · done · verify (runs Stage 2 milestone tests)
├── scripts/curriculum/        notebook authoring helpers + one script per added module
├── docs/
│   ├── refs/                  book repo clone (reference) + roadmap.sh PDF
│   ├── guides/                LLM setup · how to update the curriculum
│   ├── research/              verified research notes (dated, primary sources)
│   ├── CHANGELOG.md           curriculum changes over time
│   └── notes/                 your learning journal (one file per module)
├── stage1_foundations/        19 notebooks: concepts → TODO exercises → ✅ checks → tiny/ prototype
├── stage2_sdk/                agentkit: DESIGN.md, stubs in src/agentkit, spec tests per milestone
│   ├── src/agentkit/
│   ├── tests/                 pytest -m m1 … m12
│   └── examples/
├── stage3_agents/             8 project briefs (docs Q&A, research team, coding agent, …)
└── stage4_production/         prodkit: DESIGN.md, guides/, stubs in src/prodkit, spec tests (pytest -m p1 … p11)
```

## How progress works

| Stage | You finish a unit by… | Tracked by |
|---|---|---|
| 1 | all ✅ checks green in a notebook → `complete("M03")` | ticks `PROGRESS.md` automatically |
| 2 | `uv run python scripts/progress.py verify S2-M3` | runs `pytest -m m3`, ticks when green |
| 3 | meeting the brief's acceptance criteria → `progress.py done S3-01` | manual tick |
| 4 | `uv run python scripts/progress.py verify S4-P01` (P12 capstone: `done S4-P12`) | runs `pytest -m p1`, ticks when green |

## Principles

- **Build, don't import.** Pure Python + an OpenAI-compatible HTTP endpoint. No agent frameworks.
- **Test without a model.** `ScriptedLLM` makes agent logic deterministic and free to test.
- **Understand, then engineer.** Stage 1 is scrappy on purpose; Stage 2 is where the design work happens.
- **Write it down.** A journal entry per module in [docs/notes/](docs/notes/).
- **Stay current.** The field moves fast: topics are added via [docs/guides/updating-the-curriculum.md](docs/guides/updating-the-curriculum.md), logged in [docs/CHANGELOG.md](docs/CHANGELOG.md).

## Credits

Concepts and the `TinyAgent` design come from *An Illustrated Guide to AI Agents* by Maarten Grootendorst and Jay Alammar
(O'Reilly, 2026; code MIT-licensed). Topic coverage is cross-checked against [roadmap.sh/ai-agents](https://roadmap.sh/ai-agents).
The notebooks, SDK design, tests and projects here are our own learning material.
