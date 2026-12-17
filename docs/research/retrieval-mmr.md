# Research note: Maximal Marginal Relevance (MMR)

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M05** (extension) · Closes gap 12

MMR greedily picks the next document maximising `λ·sim(q, d) − (1−λ)·max_{s∈selected} sim(d, s)`.
λ = 1 gives pure relevance; a lower λ gives more diversity. It stops RAG from filling the context with near-duplicate chunks.

- Source: Carbonell & Goldstein, *The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries*, SIGIR 1998, [doi:10.1145/290941.291025](https://doi.org/10.1145/290941.291025).
- Still standard: vector stores and frameworks expose an MMR search option (e.g. LangChain's `max_marginal_relevance_search`). Re-check names per framework version.
