# S4-P08 · Advanced Evaluation & Verification

**Implement:** `src/prodkit/evals.py` · **Tests:** `uv run pytest -m p8` · **Deepens:** M11, S2-M8, S3-08
**Concepts:** advanced agent evaluation (#10): trajectory evaluation, repeated trials, regression testing, adversarial testing

## 🎯 Objectives
- Explain why **pass^k** (every trial succeeds), not pass@k, is the number that matters for an agent users depend on.
- Grade the **outcome** (final environment state) and the **trajectory** (how the agent got there), not only the text the agent outputs.
- Put a confidence interval on every pass rate, and block releases with a regression gate.
- Find brittleness with adversarial and metamorphic perturbations.

## 🧠 Theory
- **Vocabulary** ([Anthropic, "Demystifying evals for AI agents", 2026-01-09](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)):
  task, trial, grader (code-based, model-based, human), **outcome** (the final state of the environment, *not what the agent claims*), and transcript/trajectory.
- **pass@k vs pass^k.** pass@k = P(at least one of k trials succeeds); it *rises* with k. pass^k = P(all k succeed); it *falls* with k.
  At 75% per trial, pass^3 ≈ 42%. τ-bench ([arXiv:2406.12045](https://arxiv.org/abs/2406.12045)) found GPT-4o's retail pass^8 below 25%.
  From n trials with c successes, the unbiased estimators are pass@k = 1 − C(n−c,k)/C(n,k) ([Chen et al. 2021](https://arxiv.org/abs/2107.03374)) and pass^k = C(c,k)/C(n,k).
- **Four layers of agent evaluation** (Google, *Startup guide to AI agents*, ch. 6): component (deterministic unit tests) → **trajectory**
  ("the most critical layer") → outcome (LLM-as-judge + human) → system-level monitoring (P09/P11).
- **Trajectory matching:** exact, in-order (subsequence), any-order, plus precision and recall over tool calls. Forbidden tools are a cheap safety grader.
- **Statistics.** 10 trials at 70% has a 95% Wilson interval of roughly 40–89%. Don't celebrate a 5-point gain inside the noise.
- **Failure taxonomies** help you write cases: MAST ([arXiv:2503.13657](https://arxiv.org/abs/2503.13657)) has 14 multi-agent failure modes in 3 categories.

## 🛠️ Build
`pass_at_k`, `pass_hat_k`, `wilson_interval`, `trajectory_match`, `trajectory_scores`, the grader factories (`exact_output`, `contains_output`, `state_equals`,
`forbidden_tools`, `all_of`), `run_trials` → `EvalReport` (`pass_at`, `pass_hat`, `mean`, `ci`), `regression_gate`, `perturb`, `metamorphic_check`.
Hint: use `math.comb`, and watch the edge cases where n − c < k.

## 🔌 Production integration
1. Build an adapter `agentkit RunResult` → `Trial`: the output, the trajectory from `TrajectoryRecorder.tool_calls()` (S2-M7), and the state from your tool fakes.
2. Upgrade S3-08 AgentOps: 3+ trials per case; report pass@1, pass^3 and the CI; store per-case rates as the baseline JSON.
3. Make `scripts/release_gate.py` exit non-zero when `regression_gate` fails. P09's `Rollout` and the capstone use it.

## 💥 Failure drill
Raise one Stage 3 agent's sampling temperature to 1.0. Run 10 trials per case and plot pass@k and pass^k for k = 1…5. Then run `metamorphic_check`
with `"injection"` on 5 cases. Journal: which cases are flaky, which flip under injection, and what you'd change first.

## 🔍 Compare with
τ-bench / τ²-bench, AgentDojo (injection robustness), Inspect AI, OpenAI Evals, Vertex AI agent evaluation (trajectory metrics), Braintrust/LangSmith (managed).

## 🤔 Reflect
1. A customer-facing agent has pass@1 = 0.9. What pass^5 do you expect if trials are independent? Why are real trials *not* independent?
2. When is an LLM-as-judge grader acceptable for a release gate, and when must it be code?
3. Your regression gate blocks a release because of one case. How do you tell a real regression from noise?
