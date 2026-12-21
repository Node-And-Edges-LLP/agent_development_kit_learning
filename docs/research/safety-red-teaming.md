# Research note: Red-teaming and toxicity/bias guardrails

> **Last verified:** 2026-12-21 · **Status:** current · **Feeds:** Stage 1 **M15** (extension) · Closes gap 6

⚠️ **New edition (checked 2026-12-21):** the OWASP Top 10 for LLM Applications **2026** was published on 4 Aug 2026
([project README](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10)). It replaces the 2025 list: LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure,
LLM03 Excessive Agency, LLM04 Supply Chain, LLM05 Data and Model Poisoning, LLM06 Unbounded Consumption, LLM07 Misinformation, LLM08 Hidden Context Exposure,
LLM09 Vector and Embedding Weaknesses, LLM10 Improper Output Handling. Cite items as `LLMnn:2026`. (`docs/research/production-agent-engineering.md` still cites the 2025 list.)

- **Red-teaming** = adversarially probing a system for harmful or incorrect behaviour, then turning what you find into **regression tests**.
  Sources: Ganguli et al. 2022, [arXiv:2209.07858](https://arxiv.org/abs/2209.07858); for automated adversarial suffixes, Zou et al. 2023, [arXiv:2307.15043](https://arxiv.org/abs/2307.15043).
  For agents, also attack *indirect* channels: tool outputs, retrieved docs, file contents (prompt injection, M15).
- **Frameworks to know:** [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/) (prompt injection is LLM01), NIST AI RMF. Re-check the OWASP list's current edition before citing item numbers.
- **Toxicity/bias guards:** layered: (1) a cheap deterministic filter (word lists, regex), (2) a classifier or moderation model
  (e.g. Llama Guard family, provider moderation endpoints), (3) an LLM judge for nuanced cases. Keyword lists over-block (the "Scunthorpe problem"), so match whole words.
  Bias testing: send **counterfactual pairs** (same prompt, swapped demographic term) and compare the outputs.
- Tools (name-level): garak, PyRIT, promptfoo red-team. Check maintenance status before recommending.
