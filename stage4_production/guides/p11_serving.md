# S4-P11 · Deployment, Scaling & Reliability

**Implement:** `src/prodkit/serving.py`, `sre.py` · **Tests:** `uv run pytest -m p11` · **Deepens:** everything (new territory)
**Concepts:** deployment & serving (#19): REST APIs, SSE, background jobs, scaling · multi-tenancy (#18): quotas, session isolation · reliability engineering (#21): SLOs, SLIs, load testing, chaos testing, incidents

## 🎯 Objectives
- Serve an agent over HTTP: authenticated, per-tenant rate-limited, with background runs and streamed progress over Server-Sent Events.
- Expose health and readiness probes, and drain gracefully on deploy.
- Define SLOs, compute error budgets and burn rates, page on multiwindow burn alerts, and validate everything with load and chaos tests.

## 🧠 Theory
- **API shape for long work.** `POST /v1/runs` returns **202** plus a run ID immediately; the run executes in the background (P03/P10); clients poll `GET /v1/runs/{id}`
  or stream `GET /v1/runs/{id}/events`.
- **[Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html)** (WHATWG §9.2): `text/event-stream` with `event:` / `data:` / `id:` lines and a blank line between events.
  Multi-line data becomes several `data:` lines, and `:` comment lines work as keep-alives. SSE is the streaming format of most LLM APIs and of MCP Streamable HTTP.
- **Multi-tenancy.** Every lookup is scoped by tenant. Another tenant's resource returns **404, not 403**, so you don't leak that it exists. Every tenant gets a quota
  (token bucket → **429 + `Retry-After`**), so one noisy tenant can't starve the rest.
- **Probes and drain.** *Liveness* (`/healthz`) means "restart me if this fails". *Readiness* (`/readyz`) means "send me traffic". On deploy: readiness → 503, stop admitting work,
  finish in-flight runs, then exit. Horizontal scaling is safe when instances keep no local state (runs in a queue or DB, P04/P10).
- **SLOs** ([SRE book](https://sre.google/sre-book/service-level-objectives/), [workbook](https://sre.google/workbook/implementing-slos/)): SLIs (e.g. the fraction of runs that succeed within 60 s),
  an SLO target, and error budget = 1 − SLO (99.9% over 3M requests = 3,000 allowed failures). **Burn rate** = error rate / (1 − SLO).
  Page on a **multiwindow, multi-burn-rate** alert (e.g. 14.4× over both 1 h and 5 min), so you catch fast burns without paging on blips (SRE workbook, *Alerting on SLOs*).
- **Chaos engineering** ([principlesofchaos.org](https://principlesofchaos.org/)): define the steady state → form a hypothesis → inject real-world faults → try to disprove → keep the blast radius small.

## 🛠️ Build
`TokenBucket`, `format_sse` (reject newlines in `event`/`id`), `AgentServer` (endpoints, auth → draining → rate limit → body order, `start` / `stop(drain_timeout)`),
`percentile`, `SLO.error_budget / budget_remaining / burn_rate`, `should_page`, `load_test`, `Chaos`. Hint: on Windows, read the request body before replying, even on errors.

## 🔌 Production integration
1. Serve a Stage 3 agent with `AgentServer`, where `run_fn` drives your P01 harness and `emit` forwards harness events to SSE.
2. Replace the per-run thread with P10's `TaskQueue` + `WorkerPool`, so you can run 2+ server processes behind one queue.
3. Write `Dockerfile` + `compose.yaml` (server ×2, worker ×2, SQLite on a shared volume, or swap in Postgres). Wire `/readyz` to the container healthcheck.

## 💥 Failure drill (mini game day)
Define an SLO for your served agent. Run `load_test` at 3 concurrency levels with `Chaos(failure_rate=0.05)` on the model. Compute burn rates and decide, using
`should_page`, whether you'd page. Then restart the server mid-load with `stop(drain_timeout=…)`. Journal: SLO, measurements, which alerts fired, and a 5-line postmortem.

## 🔍 Compare with
FastAPI/Starlette + uvicorn (`StreamingResponse` for SSE), gunicorn, Kubernetes probes + HPA, Envoy rate limits, k6/Locust for load, Chaos Mesh / Gremlin, Prometheus + Alertmanager burn-rate rules.

## 🤔 Reflect
1. Why 404 instead of 403 for another tenant's run? When would 403 be right?
2. What is a good SLI for an *agent* (not only "HTTP 200")? How do you count a run that answered but was wrong (P08)?
3. Your load test passes, but production p99 is 4× worse. List three things the load test didn't model.
