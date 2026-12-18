# S4-P09 · Observability & AgentOps

**Implement:** `src/prodkit/observability.py`, `agentops.py` · **Tests:** `uv run pytest -m p9` · **Deepens:** M15, S2-M7, S3-08
**Concepts:** agent observability (#11): distributed tracing, structured logging, metrics, debugging · AgentOps & lifecycle (#20): versioning, CI/CD, shadow testing, canary releases, rollback

## 🎯 Objectives
- Trace an agent run as nested spans, carry the trace across processes with W3C `traceparent`, and use GenAI semantic-convention attribute names.
- Emit structured JSON logs correlated to traces, with secrets redacted, and keep metrics you can read percentiles from.
- Release agent changes safely: a content-addressed version ID, a shadow run, a canary, and automatic rollback.

## 🧠 Theory
- **Three signals.** *Traces* answer "what happened in this run?", *metrics* answer "how is the fleet doing?", and *logs* fill in detail. S2-M7's JSONL events are a flat log.
  Spans add **causality** (parent/child) and **timing**, which is what you need to debug a 40-step multi-agent run.
- **[W3C Trace Context](https://www.w3.org/TR/trace-context/):** `traceparent: 00-<32-hex trace-id>-<16-hex parent-id>-<flags>`. Inject it into outgoing HTTP/queue messages
  and extract it on the other side, so one trace spans server → queue → worker (P10, P11). MCP 2026-07-28 carries `traceparent` in `_meta`.
- **GenAI semantic conventions.** Operations such as `invoke_agent`, `execute_tool` and `chat`, and attributes such as `gen_ai.usage.input_tokens`. ⚠️ They **moved** to
  [open-telemetry/semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai) and are still in **Development** status, so keep the names in constants, as we do.
- **AgentOps** (Google, *Startup guide to AI agents*, ch. 6) adapts DevOps/MLOps to agents. An agent "version" is **prompt + model + tools + params**, and changing any of them is a release.
  The Google Cloud guide recommends "staged rollouts from sandbox to canary to production".
- **Shadow** traffic runs the candidate on real inputs without affecting users. A **canary** is "a partial and time-limited deployment of a change", compared against a *control*
  group, not before vs after ([SRE workbook](https://sre.google/workbook/canarying-releases/)). Roll back automatically when the guard sees a breach.

## 🛠️ Build
`Tracer.span / inject / extract`, `current_span`, `JsonLogger.log` (redaction at any depth), `Metrics.inc / observe / count / percentile`, `summarize_trace`,
`AgentVersion.id`, `canary_bucket`, `ShadowRunner.run`, `Rollout.evaluate`.

## 🔌 Production integration
1. A P01 `TracingMiddleware`: an `invoke_agent` span per run, `chat` spans in `wrap_model` (model, tokens), and `execute_tool` spans in `wrap_tool` (tool name, error status).
2. Export finished spans as JSONL and summarise one run with `summarize_trace`. Compare it with S2-M7's `TrajectoryRecorder`.
3. Release flow for one Stage 3 agent: P08 `regression_gate` → `AgentVersion.id` tag → `ShadowRunner` for N requests → `Rollout` driven by P11 SLO metrics.

## 💥 Failure drill
Ship a "bad" prompt version of S3-01 (e.g. drop the citation instruction) behind `canary_bucket(…, 10)`. Feed `Rollout` metrics where the citation-grader pass rate
falls, and confirm it rolls back. Then find the failing runs **from traces alone** (by version ID) and journal how long it took.

## 🔍 Compare with
OpenTelemetry SDK + Collector, Langfuse, Arize Phoenix, LangSmith, Datadog LLM Observability; Argo Rollouts / Flagger for canaries; feature-flag services for bucketing.

## 🤔 Reflect
1. What belongs in a span attribute, what in a log line, and what must *never* be in either (prompts with PII)? How does that interact with P07 retention?
2. Why is the agent version a hash of prompt + model + tools + params, and not a semver you bump by hand?
3. A canary looks fine on latency and errors but worse on quality. Which metric should have caught it, and how fast can you measure it?
