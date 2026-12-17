# Research note: More reasoning techniques

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M03** (extension) · Closes gaps 10–11

| Technique | Mechanism | Source |
|---|---|---|
| **Chain of Draft** | CoT with terse drafts (≈ ≤5 words per step). Reported to match CoT accuracy with as little as 7.6% of the tokens | Xu et al. 2025, [arXiv:2502.18600](https://arxiv.org/abs/2502.18600) |
| **Least-to-most** | stage 1: break the problem into simpler subquestions; stage 2: solve them in order, feeding earlier answers forward | Zhou et al. 2022, [arXiv:2205.10625](https://arxiv.org/abs/2205.10625) |
| **Tool-integrated reasoning (TIR)** | interleave natural-language reasoning with code the model runs (e.g. sympy), using the output to continue | ToRA, Gou et al., ICLR 2024, [arXiv:2309.17452](https://arxiv.org/abs/2309.17452) |
| **Process reward model (PRM)** | score every reasoning step; aggregate (e.g. min or product) to rank N solutions. Process supervision beat outcome supervision on MATH (78% on their subset) | Lightman et al. 2023, [arXiv:2305.20050](https://arxiv.org/abs/2305.20050) |
| **Multimodal CoT** | two stages: generate a rationale from text + image, then infer the answer | Zhang et al. 2023, [arXiv:2302.00923](https://arxiv.org/abs/2302.00923) |

Teaching notes: TIR is CodeAct's (M16) close relative, applied to a single question. A PRM is the *step-level* verifier for M03's best-of-N.
