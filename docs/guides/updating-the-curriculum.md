# Updating the curriculum

AI agents move fast: new loop patterns, protocols, SDK features and papers appear every month. This repo is meant to
**stay current**. This guide explains how to add a topic, or refresh one, without breaking the learning flow or a learner's work in progress.

> Whoever does the update (you, or an AI assistant like Claude Code) follows the same rules. See the
> *Keep the material current* section in [CLAUDE.md](../../CLAUDE.md).

## 1. The workflow at a glance

```
 capture ─► verify ─► place ─► build ─► check ─► register ─► log
 (idea)    (sources)  (where)  (content) (solvable) (indexes) (CHANGELOG)
```

## 2. Capture: write a research note

Every new topic starts as a note in [`docs/research/`](../research/), e.g. `docs/research/agentic-loops.md`.

A research note must have:
- a header: `Last verified: YYYY-MM-DD`, `Status: current | needs-review | outdated`, `Feeds: <modules>`
- **primary sources** (papers on arXiv/venues, official docs, specs, release notes). Blogs are fine for discovery, but every factual claim must trace back to a primary source
- corrections marked ⚠️ where the original source got something wrong
- an *Open questions to re-check* list for the next review

## 3. Verify: facts before teaching

| Check | How |
|---|---|
| Paper exists, right authors/year/venue | open the arXiv / venue page |
| Claimed numbers (e.g. "5× fewer tokens") | quote them from the abstract or paper, not from a blog |
| Product features (CLI commands, SDK APIs) | the vendor's official docs/changelog, with version |
| Unpublished details | say so explicitly (e.g. "OpenAI hasn't published o1 training details") |
| Still true? | search for newer results / deprecations before publishing |

Never present something as current without a date and a source.

## 4. Place: decide where it goes

| The new topic is… | Put it in |
|---|---|
| a small addition to an existing concept | extend that module: a new section + exercise, or a 🚀 stretch block |
| a new concept with its own code | a **new Stage 1 module** `Mnn` (next free number), or `Mnnb` when it belongs *between* existing modules (e.g. `M02b`) |
| something the SDK should support | a **new Stage 2 milestone** `S2-Mnn` (stub + spec tests + marker) |
| an application idea | a **new Stage 3 brief** `S3-nn` |
| background-only (no code) | a 🧠 *Concepts to know* block in the closest module + the research note |

Rules:
- **Never renumber** existing modules or IDs. Learners' PROGRESS.md and journals reference them. Always append.
- **Never overwrite a learner's notebook.** Existing notebooks may contain their solutions. Make additions *additive*
  (new notebook, or new cells added by hand), and mention them in the CHANGELOG so the learner can pull them in.

## 5. Build

### New Stage 1 notebook
Notebooks are authored as Python scripts using the house-style helpers in [`scripts/curriculum/nbtools.py`](../../scripts/curriculum/nbtools.py):

```powershell
Copy-Item scripts/curriculum/modules/m16_agentic_loops.py scripts/curriculum/modules/m17_<topic>.py
```

```powershell
uv run python scripts/curriculum/modules/m17_<topic>.py
```

`write_notebook()` refuses to overwrite an existing notebook unless you pass `--force`. Only use that on an untouched notebook.

Every module keeps the standard shape:
`header()` (objectives, reads, roadmap topics) → 🧠 concept → 🛠️ `%%writefile tiny/<file>.py` with `TODO` + `raise NotImplementedError`
→ ✅ offline `check()` cells using `ScriptedLLM` → 🔬 `live()` cell → `footer()` (reflection questions, *Toward Stage 2*, `complete("Mnn")`).

### Module format (since 2026-12-21)
Every exercise gets `task_card(...)` → the stub cell → `hints(concept, approach, pseudo_code)` → a check cell using
`expect(actual, expected, what)` and `check(..., hint=...)`. Concept sections cover why it matters, an analogy, a diagram, a worked example,
misconceptions and dated sources. Add a "🧪 Try it first" cell before unfamiliar APIs, and end with `takeaways(...)` before `footer(...)`.
Hints stop at pseudo-code: never a full solution in a notebook. M00 and M01 are the reference examples.

### Extending an existing notebook
All modules' sources live in `scripts/curriculum/modules/` (`core_m00_m05.py`, `core_m06_m10.py`, `core_m11_m15.py`, plus one file per later module).
Edit the source, mark new sections with 🆕, then:
- **learner hasn't started that module** (no solutions in its `%%writefile` cells, not ticked): regenerate it, e.g.
  `uv run python scripts/curriculum/modules/core_m00_m05.py 03_reasoning --force`
- **learner has started it:** don't regenerate. Tell the learner which cells to copy in (or regenerate to a different filename for them to diff), and note it in the CHANGELOG.

Escaping gotcha: module sources wrap cell code in `'''…'''` strings, so a `\n` you want *inside a string in the notebook* must be written `\\n` in the source.
`write_notebook` validates every Python cell with `ast` and fails on mistakes like this. Also run the generator with `python -W error` to catch invalid escapes.

### New Stage 2 milestone
1. A stub module in `stage2_sdk/src/agentkit/` (signatures + docstrings = spec, bodies `raise NotImplementedError`).
2. `stage2_sdk/tests/test_mNN_<topic>.py` with `pytestmark = pytest.mark.mNN`.
3. Register the marker in `pyproject.toml` → `[tool.pytest.ini_options] markers`.
4. Build fixtures that need earlier milestones inside fixtures, not at import time, so earlier milestones still collect.

### New Stage 3 brief
Copy an existing brief's structure (goal, teaches, stories, tools, features, phases, acceptance criteria, layout).

## 6. Check: prove it's solvable

Before publishing, a **reference solution must pass every check/test**. Keep the solution outside the repo, so the learner doesn't see it.
- Notebook: solve the TODOs in a scratch copy and execute it (nbclient/nbconvert) → all ✅ and `complete()` prints 🎉.
- SDK: implement in a scratch copy and run the **whole** suite (`m1…mNN`), twice for flakiness.
- Fix ambiguous docstrings rather than tests that "work only one way".

## 7. Register: update the indexes

- [ ] `ROADMAP.md`: the stage table (+ book / roadmap.sh topic columns)
- [ ] `PROGRESS.md`: a new line `- [ ] **Mnn**: Title <!-- id:Mnn -->` in the right section
- [ ] `docs/README.md`: the source → module mapping
- [ ] stage README (`stage1_foundations/README.md` tiny/ file table, `stage2_sdk/README.md` milestone table, `stage3_agents/README.md`)
- [ ] `stage2_sdk/DESIGN.md`: module map / decision log, if the SDK changed
- [ ] `docs/CHANGELOG.md`: a dated entry (see below)

## 8. Log: CHANGELOG + review cadence

Add an entry to [`docs/CHANGELOG.md`](../CHANGELOG.md): date, what was added or changed, why, sources, and **what a learner already in progress should do**.

**Review cadence:**
- **Monthly:** skim new agent papers / SDK release notes. Open a research note for anything significant.
- **Quarterly:** re-verify every research note whose `Last verified` date is more than 3 months old. Mark it `needs-review` or update it.
- **When starting a module:** check that the module's research note and sources are still current (CLAUDE.md asks the assistant to do this).
