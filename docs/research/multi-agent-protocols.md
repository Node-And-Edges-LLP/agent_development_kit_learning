# Research note: Agent-to-agent protocols and multi-agent concepts

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M12** (extension) · Closes gap 13

## A2A (Agent2Agent)
- Started by Google (April 2025), now governed under the **Linux Foundation**. **v1.0.0** was released 2026-03-12 and **v1.0.1** 2026-05-28
  ([GitHub releases](https://github.com/a2aproject/A2A/releases), checked 2026-12-17). Spec: [a2a-protocol.org](https://a2a-protocol.org/latest/specification/). Python SDK: `a2a-sdk` (1.4.1 on PyPI, checked 2026-12-17).
- Core ideas: an **Agent Card** (a JSON manifest: identity, skills, endpoint, auth) published so clients can discover the agent; **Tasks** with a lifecycle
  (e.g. submitted → working → input-required → completed / failed / canceled); **Messages** made of **Parts**; outputs returned as **Artifacts**.
  Bindings: JSON-RPC 2.0, gRPC and HTTP+JSON. ⚠️ The exact state names and counts come from secondary sources and the v0.3 spec. Check against the live spec before relying on them.
- **MCP vs A2A:** MCP connects an agent to *tools and data*. A2A connects an agent to *other (opaque) agents*.

## Handoffs
One agent transfers control of the conversation to another, instead of calling it as a tool (as in the OpenAI Agents SDK and Swarm-style patterns).
Agent-as-tool: the caller keeps control and gets a result back. Handoff: the callee takes over the user conversation.

## Research concepts (concept-level only)
- **Internet of Agents** (Chen et al. 2024, [arXiv:2407.07061](https://arxiv.org/abs/2407.07061)): agent registry, team formation and conversation flow across heterogeneous agents.
- **Theory of Mind**: modelling other agents' beliefs and intentions. This matters for negotiation and collaboration. Evidence that LLMs have robust ToM is mixed: treat it as an open question.
- **ETO** (Song et al. 2024, [arXiv:2403.02502](https://arxiv.org/abs/2403.02502)): learn from failed trajectories by contrasting failed and successful pairs (DPO-style) to improve agents.
