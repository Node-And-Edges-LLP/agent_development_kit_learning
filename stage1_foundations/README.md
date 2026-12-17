# Stage 1: Foundations (notebooks)

> Learn each concept by building it, one notebook at a time. By the end, `tiny/` is a working agent
> framework you wrote yourself, and you understand every line of it.

## Start

```powershell
cd stage1_foundations
uv run jupyter lab
```

Open `00_setup_first_llm_call.ipynb`. First configure your model: copy `../.env.example` to `../.env`
and see [../docs/guides/llm-setup.md](../docs/guides/llm-setup.md).

## The loop for every notebook

```
🧠 read concept ─► 🛠️ fill TODOs ─► ✅ run checks ─► 🔬 live run ─► 🤔 journal ─► 🏁 complete("Mxx")
```

- **Offline checks** use `ScriptedLLM`, a fake model that replays canned answers. They're instant, free and
  deterministic, so you can test agent logic without a GPU. Real SDKs are tested the same way.
- **Live cells** run against your configured LLM and are skipped automatically if it isn't reachable.
- `complete("Mxx")` ticks the module in [../PROGRESS.md](../PROGRESS.md) only when all checks are green.

## The `tiny/` prototype package

`%%writefile tiny/<file>.py` cells save your code into a package so later notebooks can `import` it.
`%autoreload 2` picks up changes automatically.

| File | Written in | Rewritten in |
|---|---|---|
| `tiny/agent.py` | M01 | M02 (brain) → M04 (memory) → M06 (tools) → **M09 (autonomous loop, final)** |
| `tiny/llm.py` | M02 | n/a |
| `tiny/trajectory.py` | M02 | n/a |
| `tiny/internals.py` | M02b | n/a |
| `tiny/reasoning.py` | M03 | n/a |
| `tiny/memory.py` | M04 | n/a |
| `tiny/rag.py` | M05 | n/a |
| `tiny/tools.py` | M06 | n/a |
| `tiny/native_tools.py` | M07 | n/a |
| `tiny/mcp_tools.py` + `mcp_servers/toolbox_server.py` | M08 | n/a |
| `tiny/planning.py` | M09 | n/a |
| `tiny/skills.py` + `skills/meeting_notes/SKILL.md` | M10 | n/a |
| `tiny/evaluation.py` | M11 | n/a |
| `tiny/multi_agent.py` | M12 | n/a |
| `tiny/multimodal.py` | M13 | n/a |
| `tiny/coding_tools.py`, `tiny/cli.py` | M14 | n/a |
| `tiny/production.py` | M15 | n/a |
| `tiny/loops.py` | M16 | n/a |
| `tiny/framework_port.py` | M17 | n/a (needs `pydantic-ai-slim`, installed by `uv sync`) |

> ⚠️ **Re-running an older notebook's `%%writefile tiny/agent.py` cell overwrites the newer agent.**
> If you revisit an earlier module, skip that cell (or re-run the M09 one afterwards).
> Once you use git, commit after each module so you can always diff and restore.

## Which model for which module?

| Modules | Model needs | `.env` key |
|---|---|---|
| M00–M05, M11 | any chat model | `LLM_MODEL` |
| M06, M09 (text ReAct) | ideally **no** native tool calling, so you see raw parsing | `LLM_MODEL_TEXT_ONLY` |
| M07–M10, M12, M15–M17 | native tool calling (+ reasoning helps) | `LLM_MODEL` |
| M13 | vision-capable | `LLM_MODEL` (Gemma 3/4 can see) |
| M05 | an embedding model | `EMBED_MODEL` |

## Stuck?

1. Re-read the docstring. The checks test exactly what it says.
2. Look at the error the ❌ prints (exception type + line).
3. Compare with the book's reference code in `../docs/refs/illustrated-guide-to-ai-agents/src/illustrated_agents/`.
4. Ask Claude Code: *"Review my M06 tools.py, give hints, not the solution"* (see [../CLAUDE.md](../CLAUDE.md)).
