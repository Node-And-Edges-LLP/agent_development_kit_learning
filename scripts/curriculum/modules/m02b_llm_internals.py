"""M02b · Inside the LLM. Research: docs/research/llm-internals.md (verified 2026-12-17).

Run:  uv run python scripts/curriculum/modules/m02b_llm_internals.py [--force]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, md, write_notebook  # noqa: E402

cells = header(
    "M02b", "Inside the LLM: tokens, attention, sampling", "Ch2 · LLMs (theory) · bonus: Gemma 4", 90,
    [
        "Build a tiny **BPE tokenizer** and see why token counts aren't word counts",
        "Compute **scaled dot-product attention** with a causal mask by hand (pure Python, no numpy)",
        "Build the **sampler** that turns logits into a token: temperature, top-p (nucleus), greedy",
        "Route tokens through a toy **Mixture-of-Experts** gate",
        "Know the attention variants (MHA/MQA/GQA/MLA, sliding window), the training pipeline (pre-training → SFT → RLHF/DPO → RLVR/GRPO), "
        "open- vs closed-weight models, and when to fine-tune instead of prompting",
    ],
    [
        "[docs/research/llm-internals.md](../docs/research/llm-internals.md): verified summary with links to every paper",
        f"Book bonus: [{REF}/bonus/gemma-4.md]({REF}/bonus/gemma-4.md) (a modern architecture, visually)",
    ],
    "Transformer models and LLMs · Tokenization · Context windows · Temperature / Top-p · Open vs closed models · Fine-tuning vs prompt engineering",
) + [
    md("""
    ## 🧠 The pipeline in one picture

    ```
    "Hello agent" ─► tokenizer ─► [9906, 8479] ─► embeddings ─► N × (attention + FFN/MoE) ─► logits over vocab ─► sampler ─► next token
                                                                       ▲                                              │
                                                                       └──────────── append, repeat (autoregressive) ◄┘
    ```
    The agent loops you built in M01 sit on top of an **inner loop**: one forward pass per generated token.
    That's why output tokens are slower and pricier than input tokens, and why the KV-cache (and attention variants that shrink it) matters.

    Everything below is pure Python on toy sizes. Real models do exactly the same maths with matrices of thousands of dimensions.
    """),
    code('''
    %%writefile tiny/internals.py
    """Toy LLM internals (M02b): pure Python, no numpy."""
    import math
    import random
    from collections import Counter


    # ----------------------------------------------------------------- 1. BPE tokenizer
    def train_bpe(text: str, num_merges: int) -> list[tuple[str, str]]:
        """Start from single characters. Repeat num_merges times:
        count adjacent token pairs (every position, overlaps included); pick the most frequent (ties → the pair whose first occurrence comes earliest);
        merge every non-overlapping occurrence left-to-right; record the pair. Stop early if no pair occurs twice.
        Return the merges in order."""
        # TODO (hint: a helper merge(tokens, pair) is useful for encode too)
        raise NotImplementedError


    def bpe_encode(text: str, merges: list[tuple[str, str]]) -> list[str]:
        """Characters, then apply each merge in training order (left-to-right, non-overlapping)."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 2. Attention
    def softmax(xs: list[float]) -> list[float]:
        """Numerically stable: subtract max(xs) before exp. -inf entries get probability 0."""
        # TODO
        raise NotImplementedError


    def attention(Q: list[list[float]], K: list[list[float]], V: list[list[float]], causal: bool = True) -> list[list[float]]:
        """For each query row i: scores_j = (Q[i]·K[j]) / sqrt(d) (d = len(Q[i])); if causal, positions j > i get -inf;
        weights = softmax(scores); output row = Σ_j weights_j · V[j]."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 3. Sampling
    def next_token_distribution(logits: dict[str, float], temperature: float = 1.0, top_p: float = 1.0) -> dict[str, float]:
        """Probabilities after temperature and nucleus filtering.
        temperature == 0 → {argmax: 1.0}. Otherwise softmax(logit / temperature); sort by probability (desc);
        keep the smallest prefix whose cumulative probability >= top_p; renormalise the kept ones."""
        # TODO
        raise NotImplementedError


    def sample(logits: dict[str, float], temperature: float = 1.0, top_p: float = 1.0, rng: random.Random | None = None) -> str:
        """Draw one token from next_token_distribution (use rng.choices with weights)."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 4. Mixture of Experts router
    def moe_route(gate_logits: list[float], k: int = 2) -> list[tuple[int, float]]:
        """Pick the top-k experts by gate logit; weights = softmax over ONLY those k logits.
        Return [(expert_index, weight), ...] sorted by weight descending."""
        # TODO
        raise NotImplementedError
    '''),
    md("""
    ### 1 · Tokenization (BPE)

    Byte-Pair Encoding (Sennrich et al. 2015) learns a vocabulary by **merging the most frequent adjacent pair**, over and over.
    Frequent words become one token; rare words split into pieces. Real tokenizers start from *bytes* rather than characters and run
    ~100k merges. Your character version is the same algorithm.
    """),
    code('''
    from tiny.internals import train_bpe, bpe_encode

    check("train_bpe learns the frequent pairs", lambda: train_bpe("aaabdaaabac", 3) == [("a", "a"), ("aa", "a"), ("aaa", "b")])
    check("train_bpe stops when nothing repeats", lambda: train_bpe("abc", 5) == [])
    check("bpe_encode applies merges in order", lambda: bpe_encode("aaab aaa", [("a", "a"), ("aa", "a"), ("aaa", "b")]) == ["aaab", " ", "aaa"])
    check("unseen words split into pieces", lambda: bpe_encode("ab", [("a", "a")]) == ["a", "b"])
    '''),
    md("""
    ### 2 · Attention

    Each token's **query** is compared with every earlier token's **key**. The softmax of those scores says how much of each
    **value** to mix in. Dividing by √d keeps the softmax from saturating. The causal mask stops a token from seeing the future.

    | Variant | Idea | Why |
    |---|---|---|
    | **MHA** | many heads, each with its own K/V | the original (Vaswani 2017) |
    | **MQA** | all query heads share *one* K/V head | tiny KV-cache, faster decoding |
    | **GQA** | groups of query heads share K/V | most of MHA's quality at nearly MQA's cost: common in open models |
    | **MLA** | K/V compressed into a low-rank latent (DeepSeek-V2) | even smaller cache |
    | **Sliding window / hybrid** | some layers only see the last *w* tokens | long context, cheaply (Gemma 4 mixes local and global layers) |
    | **RoPE** | rotate Q and K by position | relative position shows up in the dot product |
    """),
    code('''
    import math
    from tiny.internals import softmax, attention

    close = lambda a, b: all(abs(x - y) < 1e-6 for x, y in zip(a, b))
    check("softmax sums to 1 and is stable", lambda: close(softmax([1000.0, 1000.0]), [0.5, 0.5]) and close(softmax([0.0, -math.inf]), [1.0, 0.0]))

    def _attn():
        Q = [[1.0, 0.0], [0.0, 1.0]]
        K = [[1.0, 0.0], [0.0, 1.0]]
        V = [[10.0, 0.0], [0.0, 10.0]]
        causal = attention(Q, K, V)                 # row 0 can only see itself
        full = attention(Q, K, V, causal=False)
        w = softmax([1 / math.sqrt(2), 0.0])
        return close(causal[0], [10.0, 0.0]) and close(full[0], [10 * w[0], 10 * w[1]]) and close(causal[1], full[1])
    check("attention with causal mask", _attn)
    '''),
    md("""
    ### 3 · Sampling: what `temperature` and `top_p` really do

    The model outputs a **logit** per vocabulary token. The sampler:
    1. divides by **temperature** (< 1 sharpens, > 1 flattens; 0 = greedy argmax),
    2. applies softmax,
    3. **top-p (nucleus)** keeps the smallest set of tokens whose probabilities add up to ≥ p (Holtzman et al. 2019), renormalises, and samples.
    """),
    code('''
    import random
    from tiny.internals import next_token_distribution, sample

    L = {"cat": 2.0, "dog": 1.0, "car": 0.0, "xylophone": -3.0}
    check("temperature 0 is greedy", lambda: next_token_distribution(L, temperature=0) == {"cat": 1.0})

    def _temp():
        cold, hot = next_token_distribution(L, 0.5), next_token_distribution(L, 2.0)
        return cold["cat"] > next_token_distribution(L, 1.0)["cat"] > hot["cat"] and abs(sum(hot.values()) - 1) < 1e-9
    check("temperature sharpens / flattens", _temp)

    def _top_p():
        d = next_token_distribution(L, 1.0, top_p=0.9)
        return set(d) == {"cat", "dog"} and abs(sum(d.values()) - 1) < 1e-9
    check("top-p keeps the nucleus and renormalises", _top_p)

    def _sample():
        rng = random.Random(0)
        draws = [sample(L, 1.0, top_p=0.9, rng=rng) for _ in range(300)]
        return set(draws) == {"cat", "dog"} and draws.count("cat") > draws.count("dog")
    check("sample draws from the distribution", _sample)
    '''),
    md("""
    ### 4 · Mixture of Experts

    The FFN layer is replaced by **N experts** plus a **router**: each token goes to only its top-k experts.
    The model *has* many parameters but *uses* few per token. Example: Gemma 4 26B A4B has 128 experts, 8 active plus 1 shared, about 3.8B active parameters.
    The catch: **all** experts must still fit in memory, and the router has to be trained to balance load across experts.
    """),
    code('''
    from tiny.internals import moe_route

    def _moe():
        r = moe_route([0.1, 2.0, -1.0, 2.0 + math.log(3)], k=2)
        return [i for i, _ in r] == [3, 1] and close([w for _, w in r], [0.75, 0.25])
    check("moe_route picks top-k and renormalises", _moe)
    '''),
    md("""
    ## 🧠 Concepts to know (no code)

    **How a model is trained**
    1. **Pre-training:** next-token prediction on trillions of tokens → a *base* model (good at continuing text, not at following instructions).
    2. **SFT (supervised fine-tuning):** instruction → response pairs → an *instruct* model.
    3. **Preference tuning:** **RLHF** (train a reward model on human preferences, then optimise with RL, as in InstructGPT) or **DPO** (optimise directly on preference pairs, no reward model).
    4. **Reasoning RL (RLVR):** reward *verifiable* outcomes (a correct maths answer, passing tests). **GRPO** (DeepSeekMath / DeepSeek-R1) compares a group of samples instead of training a critic.
       Reward models: **ORM** scores the final outcome, **PRM** scores each step (you'll use one in M03). **TTRL** even does RL at test time, using majority votes as the reward.
    5. **LoRA:** fine-tune small low-rank adapter matrices instead of all the weights. This is how you'd adapt an open model on one GPU.

    **Open vs closed weights.** Open-weight (Gemma, Llama, Qwen, Mistral, DeepSeek…) means you can run it locally, fine-tune it and inspect it. Closed (GPT, Claude, Gemini) means API only.
    *Open-weight ≠ open-source*: read the licence. Some restrict use or scale, and terms change between releases.

    **Prompting vs RAG vs fine-tuning.** Try them in that order. Fine-tune to change **behaviour or format** (tone, a JSON schema, tool-calling style). For **knowledge**, use RAG (M05): it's updatable and citable.
    """),
    md("## 🔬 Explore (live): look at a real model's probabilities"),
    code('''
    import json, urllib.request

    def _live():
        cfg = llm_config()
        body = {"model": cfg["model"], "messages": [{"role": "user", "content": "Complete with one word: The sky is"}],
                "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": 5}
        req = urllib.request.Request(cfg["base_url"] + "/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {cfg['api_key']}"})
        data = json.load(urllib.request.urlopen(req, timeout=120))
        lp = (data["choices"][0].get("logprobs") or {}).get("content")
        if not lp:
            print("This server didn't return logprobs (support varies by server and version). Try a recent Ollama or llama.cpp server.")
            return
        logits = {t["token"]: t["logprob"] for t in lp[0]["top_logprobs"]}   # log-probs work as logits for softmax
        for T in (0.5, 1.0, 1.5):
            print(f"T={T}:", {k: round(v, 3) for k, v in next_token_distribution(logits, T).items()})

    live(_live)
    '''),
    code('''
    def _tokens():
        from tiny.internals import train_bpe, bpe_encode
        corpus = open("00_setup_first_llm_call.ipynb", encoding="utf-8").read()[:20000]
        merges = train_bpe(corpus, 200)
        for s in ["agent", "agentic", "Chennai", "    return"]:
            print(f"{s!r:14} → {bpe_encode(s, merges)}")
    try:
        _tokens()   # offline: which strings become single tokens after 200 merges on a notebook's text?
    except NotImplementedError:
        print("Implement train_bpe / bpe_encode first.")
    '''),
] + footer(
    "M02b",
    [
        "Why is the per-token price of output higher than of input? Connect your answer to the autoregressive loop.",
        "Your agent needs reproducible tool-call JSON. Which sampler settings do you pick, and why doesn't temperature 0 guarantee determinism on real servers?",
        "GQA vs MHA: what gets cheaper, and why does that matter for an agent with a 100k-token history?",
        "A 26B MoE model with 4B active parameters: is it as fast as a 4B dense model? As cheap in memory?",
        "You want the agent to always answer in your company's JSON format and know your product docs. Which parts do you solve with fine-tuning, and which with RAG?",
    ],
    "`agentkit` stays model-agnostic, but these internals explain its design choices: `temperature`/`top_p` pass-through in `OpenAICompatLLM` (S2-M1), "
    "token-budget memory (S2-M2), and why the `Usage` dataclass tracks input and output tokens separately.",
)

if __name__ == "__main__":
    write_notebook("02b_llm_internals", cells)
