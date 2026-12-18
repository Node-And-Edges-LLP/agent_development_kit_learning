# S4-P04 · Durable Execution & State Management

**Implement:** `src/prodkit/durable.py` · **Tests:** `uv run pytest -m p4` · **Deepens:** M16, S2-M12 (graph checkpoints)
**Concepts:** durable execution (#4): checkpointing, pause/resume, crash recovery, replay · state management (#6): persistent sessions, versioning, event sourcing, concurrency control · persistent approvals (#14)

## 🎯 Objectives
- Store state as an **append-only event log** with optimistic concurrency, and rebuild state by folding events.
- Build a **journaling workflow engine**: completed steps never run twice after a crash, and code that changes under a running workflow is detected.
- Pause a run for days waiting for a human approval, then resume it in a different process.
- Migrate old state snapshots to new schemas.

## 🧠 Theory
- S2-M12 checkpoints **state between graph nodes**. Durable execution journals **every side effect**, so a crash at any point resumes exactly where it stopped.
  [Temporal](https://docs.temporal.io/workflows): the Event History is "the source of truth". On recovery the workflow code is **replayed** from the start, and recorded
  results are returned instead of re-executed. That's why workflow code must be **deterministic** (no wall clock, random numbers or direct I/O); side effects live in steps/activities.
- [LangGraph durability modes](https://reference.langchain.com/python/langgraph/types/Durability): `sync` / `async` / `exit` trade write latency against how much you lose on a crash.
- **At-least-once.** A crash *during* a step means it runs again, so steps with side effects must be idempotent (P05). Exactly-once is idempotency plus at-least-once.
- **Event sourcing** ([Fowler 2005](https://martinfowler.com/eaaDev/EventSourcing.html); [Azure pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing)):
  "capture all changes … as a sequence of events". `append(expected_version)` rejects concurrent writers (**optimistic concurrency**); snapshots plus versioned events
  handle schema change; you never edit history, you append compensating events instead.
- **Human-in-the-loop that survives restarts:** an approval is a *signal* the workflow waits on. Nothing should hold a thread open for a person.

## 🛠️ Build
`EventStore.append / read / version` (sqlite; constructor provided), `fold`, `upgrade`, `WorkflowContext.step / now / wait_for`, `Workflows.run / signal`.
Read the module docstring on signal streams, `StepError` and the non-determinism rules before you start.

## 🔌 Production integration
1. Wrap your P01 harness so each model call and each tool call is a `ctx.step(...)` (key them by step number + tool call id). Kill the process mid-run and resume.
2. Replace S3-05's in-memory escalation with `ctx.wait_for("approval")`. A CLI command `approve <run_id>` calls `signal`.
3. Store conversation sessions as event streams (`session:<id>`) and rebuild `messages` with `fold`.

## 💥 Failure drill
Use `CrashAfter` to crash S3-03 (data analyst) after its 2nd tool call. Restart with a fresh `Workflows` on the same file. Prove from the journal and the tool
counters that steps 1–2 weren't re-executed. Then edit the workflow (swap two steps), resume an old run, and journal what `NonDeterminismError` saved you from.

## 🔍 Compare with
Temporal, Restate, DBOS (durable workflows in Postgres), AWS Step Functions, LangGraph checkpointers (`SqliteSaver`, `PostgresSaver`), EventStoreDB.

## 🤔 Reflect
1. Why must workflow code be deterministic while step code need not be? Why does `ctx.now()` exist?
2. A step charged a card, then the process crashed before the result was journaled. What happens on replay, and what stops a double charge?
3. Versioning a running workflow: what are your options when you must change the code while runs are in flight?
