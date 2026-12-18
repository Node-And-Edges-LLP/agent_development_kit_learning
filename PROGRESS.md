# 📈 Progress Tracker

> Ticked automatically by `complete("Mxx")` in the notebooks, or by `scripts/progress.py`.
> You can also tick boxes by hand. Keep the `<!-- id:... -->` markers; the scripts use them.
>
> ```powershell
> uv run python scripts/progress.py              # show status
> uv run python scripts/progress.py verify S2-M1 # run milestone tests, tick if green
> uv run python scripts/progress.py verify S4-P01 # same for Stage 4
> uv run python scripts/progress.py done S3-01   # tick manually
> ```

## Stage 1: Foundations (`stage1_foundations/`)

- [ ] **M00**: Setup & your first raw LLM call <!-- id:M00 -->
- [ ] **M01**: Anatomy of an agent <!-- id:M01 -->
- [ ] **M02**: The brain: LLM wrapper, generation controls, streaming <!-- id:M02 -->
- [ ] **M02b**: Inside the LLM (tokens, attention, sampling) <!-- id:M02b -->
- [ ] **M03**: Reasoning strategies <!-- id:M03 -->
- [ ] **M04**: Short-term memory <!-- id:M04 -->
- [ ] **M05**: Long-term memory & RAG <!-- id:M05 -->
- [ ] **M06**: Tools (prompt-based) <!-- id:M06 -->
- [ ] **M07**: Native function calling <!-- id:M07 -->
- [ ] **M08**: Model Context Protocol <!-- id:M08 -->
- [ ] **M09**: Planning & autonomy <!-- id:M09 -->
- [ ] **M10**: Skills <!-- id:M10 -->
- [ ] **M11**: Evaluation <!-- id:M11 -->
- [ ] **M12**: Multi-agent collaboration <!-- id:M12 -->
- [ ] **M13**: Multimodal understanding <!-- id:M13 -->
- [ ] **M14**: Coding agent & CLI <!-- id:M14 -->
- [ ] **M15**: Production concerns (beyond the book) <!-- id:M15 -->
- [ ] **M16**: Agentic loop patterns (production & research) <!-- id:M16 -->
- [ ] **M17**: Frameworks & harnesses <!-- id:M17 -->

## Stage 2: The `agentkit` SDK (`stage2_sdk/`)

- [ ] **S2-M1**: Core types & LLM client <!-- id:S2-M1 -->
- [ ] **S2-M2**: Memory <!-- id:S2-M2 -->
- [ ] **S2-M3**: Tools <!-- id:S2-M3 -->
- [ ] **S2-M4**: The Agent loop <!-- id:S2-M4 -->
- [ ] **S2-M5**: Planners <!-- id:S2-M5 -->
- [ ] **S2-M6**: Skills & MCP <!-- id:S2-M6 -->
- [ ] **S2-M7**: Tracing & trajectories <!-- id:S2-M7 -->
- [ ] **S2-M8**: Evaluation <!-- id:S2-M8 -->
- [ ] **S2-M9**: Multi-agent <!-- id:S2-M9 -->
- [ ] **S2-M10**: Guardrails & safety <!-- id:S2-M10 -->
- [ ] **S2-M11**: Packaging & DX <!-- id:S2-M11 -->
- [ ] **S2-M12**: Agentic loop patterns <!-- id:S2-M12 -->

## Stage 3: Real-world agents (`stage3_agents/`)

- [ ] **S3-01**: Docs Q&A assistant (single) <!-- id:S3-01 -->
- [ ] **S3-02**: Research assistant (single) <!-- id:S3-02 -->
- [ ] **S3-03**: Data analyst (single) <!-- id:S3-03 -->
- [ ] **S3-04**: Research team (multi) <!-- id:S3-04 -->
- [ ] **S3-05**: Support triage desk (multi) <!-- id:S3-05 -->
- [ ] **S3-06**: Coding agent CLI (specialized) <!-- id:S3-06 -->
- [ ] **S3-07**: Log & incident investigator (specialized) <!-- id:S3-07 -->
- [ ] **S3-08**: AgentOps eval harness (specialized) <!-- id:S3-08 -->

## Stage 4: Production agent engineering (`stage4_production/`)

- [ ] **S4-P01**: Production agent harness <!-- id:S4-P01 -->
- [ ] **S4-P02**: Advanced context & memory engineering <!-- id:S4-P02 -->
- [ ] **S4-P03**: Async runtime & concurrency <!-- id:S4-P03 -->
- [ ] **S4-P04**: Durable execution & state management <!-- id:S4-P04 -->
- [ ] **S4-P05**: Fault tolerance & reliable tool execution <!-- id:S4-P05 -->
- [ ] **S4-P06**: Model gateway & performance optimization <!-- id:S4-P06 -->
- [ ] **S4-P07**: Security, identity & governance <!-- id:S4-P07 -->
- [ ] **S4-P08**: Advanced evaluation & verification <!-- id:S4-P08 -->
- [ ] **S4-P09**: Observability & AgentOps <!-- id:S4-P09 -->
- [ ] **S4-P10**: Distributed agents, MCP & A2A <!-- id:S4-P10 -->
- [ ] **S4-P11**: Deployment, scaling & reliability <!-- id:S4-P11 -->
- [ ] **S4-P12**: Enterprise production capstone <!-- id:S4-P12 -->

## 📝 Log

<!-- Add a dated line whenever you finish something or get stuck. Example:
- 2026-12-20: M02 done. Streaming was tricky: SSE lines start with `data: `.
-->
