# S4-P10 · Distributed Agents, MCP & A2A

**Implement:** `src/prodkit/distributed.py`, `protocols.py` · **Tests:** `uv run pytest -m p10` · **Deepens:** M08, M12, S2-M6, S2-M9
**Concepts:** distributed orchestration (#16): task queues, worker pools, scheduling, coordination · production MCP & A2A (#17): authentication, capability discovery, remote communication, protocol security

## 🎯 Objectives
- Build a durable task queue with priorities, idempotent enqueue, **leases**, **fencing tokens**, retries and a dead-letter queue.
- Run a worker pool that survives worker crashes without double-completing work.
- Speak the wire protocols that production agents use: JSON-RPC 2.0, A2A Agent Cards and task states, and MCP authorization discovery.

## 🧠 Theory
- **Why queues?** HTTP requests time out, while agent runs take minutes. Put runs on a queue (P11 returns 202), and let workers scale horizontally and absorb bursts.
- **Leases + visibility timeout.** A worker claims a task for N seconds and heartbeats. If it dies, the lease expires and another worker takes the task: at-least-once delivery.
- **Fencing tokens** (Kleppmann, *How to do distributed locking*, 2016). A paused "zombie" worker may wake after its lease expired. Every claim gets a higher token,
  and `complete` with an old token is rejected. Clocks can't solve this; tokens can.
- **Poison messages.** A task that fails `max_attempts` times goes to a dead-letter queue for a human, instead of looping forever.
- **[A2A 1.0.0](https://a2a-protocol.org/latest/specification/):** an Agent Card at `/.well-known/agent-card.json` advertises skills and security schemes. Bindings are JSON-RPC,
  gRPC and HTTP+JSON. Task states: submitted, working, input-required, auth-required, completed, failed, canceled, rejected; the last four are terminal.
  Governed by the Linux Foundation and now joining the Agentic AI Foundation.
- **MCP in production** (spec **[2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)**, ⚠️ newer than what M08 taught):
  - The protocol is now **stateless**: no initialize handshake and no `Mcp-Session-Id`. Each request is a POST answered with JSON or a request-scoped SSE stream.
  - `server/discover` is required. Long-running *tasks* live in an extension.
  - Authorization is OAuth 2.1. A 401 carries `WWW-Authenticate` with `resource_metadata` (RFC 9728), and the client requests a token for the canonical **resource URI** (RFC 8707).
  - Servers must validate `Origin`.
- [JSON-RPC 2.0](https://www.jsonrpc.org/specification) error codes: -32700 parse, -32600 invalid request, -32601 method not found, -32602 invalid params, -32603 internal.

## 🛠️ Build
`TaskQueue.enqueue / claim / heartbeat / complete / fail / get / dead_letters / stats`, `WorkerPool.run_until_empty`, `make_request / make_result / make_error / parse_response`,
`TaskStateMachine.transition`, `normalize_state`, `agent_card_url`, `AgentCard.from_dict`, `select_agents`, `parse_www_authenticate`, `canonical_resource_uri`, `check_origin`.
Read the docstrings on idempotency-key conflicts and dead-lettering an expired lease.

## 🔌 Production integration
1. Put S3-04's research-team sub-tasks on a `TaskQueue` and run researchers as a `WorkerPool`. Propagate `traceparent` in the task payload (P09).
2. Make each worker task a P04 durable workflow, so a re-claimed task resumes instead of restarting.
3. Publish an Agent Card for one Stage 3 agent and have another agent discover it with `select_agents`.
4. On an MCP 401, parse `WWW-Authenticate` and request an audience-bound token for `canonical_resource_uri(server)` (P07 `TokenIssuer`).

## 💥 Failure drill
Run 3 workers on 30 tasks. Kill one worker mid-task (`SimulatedCrash`), and make one task always fail. Check that every task ends `done` or `dead` exactly once,
that the zombie's late `complete` raised `StaleLease`, and that `stats()` adds up. Journal it with a timeline.

## 🔍 Compare with
Celery, RQ, Dramatiq, Postgres `SELECT … FOR UPDATE SKIP LOCKED` queues, SQS (visibility timeout, DLQ), Kafka consumer groups, Temporal task queues, Ray.
Official MCP SDKs and A2A SDKs for the protocol side.

## 🤔 Reflect
1. Why is at-least-once + idempotency (P05) usually better than chasing exactly-once?
2. Which of your agents' capabilities belong in an Agent Card? What should never be advertised?
3. MCP dropped protocol sessions in 2026-07-28. What did that simplify for horizontal scaling, and where does the state go now?
