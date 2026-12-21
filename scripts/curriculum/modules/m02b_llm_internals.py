"""M02b · Inside the LLM. Research: docs/research/llm-internals.md (verified 2026-12-17; facts re-checked 2026-12-21).

Run:  uv run python scripts/curriculum/modules/m02b_llm_internals.py [--force]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, hints, md, takeaways, task_card, write_notebook  # noqa: E402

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

    ### Why an agent builder should care
    | You see this in your agent… | …because of this internal | Section |
    |---|---|---|
    | "context window exceeded", surprising bills | text is billed and limited in **tokens**, not words | 1 |
    | the model "forgets" the middle of a long history, long prompts are slow | **attention** compares every token with every earlier one | 2 |
    | tool-call JSON is valid on Monday and broken on Tuesday | the **sampler** draws randomly unless you tell it not to | 3 |
    | a "26B" model runs about as fast as a 4B one but needs a big GPU | **Mixture of Experts** uses only a few experts per token | 4 |

    **Analogy for the whole pipeline:** a very well-read autocomplete. It chops your text into familiar chunks (tokens), lets each chunk
    "look back" at the chunks before it (attention), scores every possible next chunk (logits), and then rolls a weighted die (sampling).
    It repeats this once per output token.

    ### How this notebook works
    The next cell saves **seven exercises** into `tiny/internals.py`. Don't try to fill them all in at once. Each section below
    explains one idea, gives you a 🛠️ task card for one function, and then runs the ✅ checks for that function only.
    Fill in the function in the `tiny/internals.py` cell, re-run that cell, then run the section's check cell (autoreload picks up the change).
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
    # ------------------------------------------------------------------ 1. BPE
    md("""
    ### 1 · Tokenization (BPE)

    Byte-Pair Encoding (Sennrich et al. 2015) learns a vocabulary by **merging the most frequent adjacent pair**, over and over.
    Frequent words become one token; rare words split into pieces. Real tokenizers start from *bytes* rather than characters and run
    ~100k merges. Your character version is the same algorithm.

    **Why it matters:** context limits, prices and rate limits are all counted in tokens. A word the tokenizer has never seen
    (a product code, a Tamil place name, a long number) costs several tokens, and the model "sees" it only as pieces.
    That's also why models are bad at counting the letters of a word: they never see the letters, only the chunks.

    **Analogy:** a court stenographer who invents shorthand. Every time two symbols keep appearing side by side, she gives the pair
    its own symbol. After a while the most common words take one stroke each, and rare words are still spelled out in pieces.

    ```
    training (learn merges)                         encoding (apply merges, in the same order)
    ─────────────────────────                       ───────────────────────────────────────────
    text ─► characters ─► count adjacent pairs      new text ─► characters
              ▲                  │                                 │
              │        most frequent pair (a, b)          for each learned merge (a, b), in order:
              │                  │                          replace every "a" "b" with "ab"
              └── replace every  │                                 │
                  "a" "b" by "ab"◄┘                                ▼
                  (record the merge)                         list of tokens
    ```

    #### Worked example: training on `"abababcab"` (stop when no pair occurs twice)
    | Round | Tokens | Pair counts (overlaps counted) | Winner → merge |
    |---|---|---|---|
    | 1 | `a b a b a b c a b` | `(a,b)`: 4 · `(b,a)`: 2 · `(b,c)`: 1 · `(c,a)`: 1 | `(a,b)` → `ab` |
    | 2 | `ab ab ab c ab` | `(ab,ab)`: **2** (positions 0–1 and 1–2 overlap) · `(ab,c)`: 1 · `(c,ab)`: 1 | `(ab,ab)` → `abab` |
    | 3 | `abab ab c ab` | every pair occurs once | stop |

    Result: merges `[("a","b"), ("ab","ab")]`. Notice the asymmetry in round 2: you **count** overlapping pairs (`ab ab ab` has two
    `(ab,ab)` pairs), but when you **merge** you walk left to right and skip over the token you just used, so `ab ab ab` becomes `abab ab`, not `ababab`.
    Encoding `"abab cab"` with those merges gives `["abab", " ", "c", "ab"]`.

    #### Common misconceptions
    - **"One token is one word."** English averages roughly ¾ of a word per token, other languages and code often far less. Always count tokens with the model's own tokenizer.
    - **"All models share a tokenizer."** No. Each model family trains its own (Gemma 4's vocabulary has about 262k entries), so the same text has different token counts on different models.
    - **"Merges are applied by frequency at encode time."** No. Encoding replays the merges in the **order they were learned**. That order *is* the tokenizer.

    > 📚 Sources: Sennrich et al. 2015, [arXiv:1508.07909](https://arxiv.org/abs/1508.07909); Gemma 4 vocabulary size from the
    > [Gemma 4 model card](https://gemma.ai/models/gemma-4/model-card/), checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: adjacent pairs and counting
    These are the stdlib building blocks for BPE. Run the cell and read the output. It counts pairs, but it does not merge anything.
    Watch how `Counter` keeps the order in which keys were *first seen*: that will matter for breaking ties.
    """),
    code('''
    from collections import Counter

    tokens = list("hello")
    print(tokens)
    print(list(zip(tokens, tokens[1:])))         # every adjacent pair, overlaps included
    counts = Counter(zip(tokens, tokens[1:]))
    print(counts)                                # ('l', 'l') appears once here
    print(counts.most_common(2))                 # equal counts come back in first-seen order
    print("l" + "l", ("he" + "l", "lo"))         # merging two tokens is just string concatenation
    '''),
    task_card(
        "2b.1", "train a BPE tokenizer (`train_bpe`)",
        "Learn up to `num_merges` merges from a text, starting from single characters.",
        [("train_bpe('abababcab', 5)", "[('a', 'b'), ('ab', 'ab')]  (stops early)"),
         ("train_bpe('aaabdaaabac', 3)", "three merges: see the check below"),
         ("train_bpe('abc', 5)", "[]")],
        [
            "Turn the text into a list of one-character tokens.",
            "Repeat up to `num_merges` times: count every adjacent pair, overlaps included.",
            "If the best count is below 2, stop: nothing repeats.",
            "Pick the most frequent pair. On a tie, pick the pair that first appears earliest in the token list.",
            "Merge it: walk left to right and replace each occurrence with one joined token, skipping past the pair you just merged.",
            "Record the pair and go round again. Return the list of recorded pairs.",
        ],
        [
            "`'aaa'` contains two overlapping `('a','a')` pairs when **counting**, but merges into `['aa', 'a']`",
            "ties are broken by first occurrence, not alphabetically",
            "a text where every pair is unique gives `[]`",
        ],
        ["train_bpe learns the frequent pairs", "train_bpe stops when nothing repeats"],
        concepts="`list(text)`, `zip(xs, xs[1:])`, `collections.Counter`, a `while` loop with an index",
    ),
    hints(
        """
        Split the job in two: **choose** the pair (counting) and **apply** the pair (merging). Write the merge step as its own helper
        `merge(tokens, pair)`: you'll need exactly the same helper in exercise 2b.2. Counting looks at every position; merging must not
        reuse a token that already joined a pair.
        """,
        """
        - `Counter(zip(tokens, tokens[1:]))` counts pairs. Because `Counter` remembers first-seen order and `max` returns the *first* maximum,
          `max(counts, key=counts.get)` already breaks ties by earliest first occurrence.
        - For merging, a `while i < len(tokens)` loop with a manual index works better than `for`: you need to jump by 2 after a merge.
        """,
        """
        ```
        function merge(tokens, pair):
            out ← empty list;  i ← 0
            while i < length(tokens):
                if i + 1 < length(tokens) and (tokens[i], tokens[i+1]) == pair:
                    append tokens[i] + tokens[i+1] to out;  i ← i + 2
                else:
                    append tokens[i] to out;  i ← i + 1
            return out

        function train_bpe(text, num_merges):
            tokens ← characters of text;  merges ← empty list
            repeat num_merges times:
                counts ← count of each adjacent pair in tokens
                if counts is empty or the highest count < 2: stop
                best ← the pair with the highest count (earliest first occurrence on a tie)
                tokens ← merge(tokens, best);  append best to merges
            return merges
        ```
        """,
    ),
    code('''
    from tiny.internals import train_bpe, bpe_encode

    check("train_bpe learns the frequent pairs",
          lambda: expect(train_bpe("aaabdaaabac", 3), [("a", "a"), ("aa", "a"), ("aaa", "b")], 'train_bpe("aaabdaaabac", 3)'),
          hint="Round 2 is a tie between ('aa','a') and ('a','b'): pick the pair that first occurs earliest. And merge 'aaa' as ['aa','a'], not ['a','aa'].")
    check("train_bpe stops when nothing repeats", lambda: expect(train_bpe("abc", 5), [], 'train_bpe("abc", 5)'),
          hint="Stop as soon as the most frequent pair occurs fewer than 2 times.")
    '''),
    task_card(
        "2b.2", "encode new text with learned merges (`bpe_encode`)",
        "Tokenize any string by replaying the learned merges in training order.",
        [("bpe_encode('abab cab', [('a','b'), ('ab','ab')])", "['abab', ' ', 'c', 'ab']"),
         ("bpe_encode('ab', [('a','a')])", "['a', 'b']")],
        [
            "Start from the characters of the text.",
            "For each merge, in the order it was learned, apply it to the whole token list (left to right, non-overlapping).",
            "Return the tokens.",
        ],
        [
            "merges that never match leave the text as single characters",
            "the order of merges matters: `('aa','a')` can only match after `('a','a')` created `'aa'`",
        ],
        ["bpe_encode applies merges in order", "unseen words split into pieces"],
        concepts="the `merge` helper from 2b.1",
    ),
    hints(
        """
        Encoding is training without the counting: the merge list already tells you which pair to join at each step.
        """,
        """
        Reuse your `merge(tokens, pair)` helper from 2b.1. A plain `for pair in merges:` loop is all you need.
        """,
        """
        ```
        function bpe_encode(text, merges):
            tokens ← characters of text
            for each pair in merges (in order):
                tokens ← merge(tokens, pair)
            return tokens
        ```
        """,
    ),
    code('''
    check("bpe_encode applies merges in order",
          lambda: expect(bpe_encode("aaab aaa", [("a", "a"), ("aa", "a"), ("aaa", "b")]), ["aaab", " ", "aaa"], 'bpe_encode("aaab aaa", ...)'),
          hint="Apply the merges one after another to the whole list, in the order given.")
    check("unseen words split into pieces", lambda: expect(bpe_encode("ab", [("a", "a")]), ["a", "b"], 'bpe_encode("ab", [("a", "a")])'))
    '''),
    # ------------------------------------------------------------------ 2. Attention
    md("""
    ### 2 · Attention

    Each token's **query** is compared with every earlier token's **key**. The softmax of those scores says how much of each
    **value** to mix in. Dividing by √d keeps the softmax from saturating. The causal mask stops a token from seeing the future.

    **Why it matters:** attention is how the model uses your prompt, your tool results and the conversation history. Every new token
    attends to *every* earlier token, so cost grows with context length, and the server keeps a **KV-cache** (the keys and values of
    all earlier tokens) in GPU memory. Long agent histories are expensive for exactly this reason.

    **Analogy:** a library. Your **query** is the question in your head. Each book has a **key** (the label on its spine) and a
    **value** (its contents). You compare your question with every label, decide how relevant each book is (the softmax weights), and
    read a weighted mix of the contents. The causal mask means you may only use books that are already on the shelf.

    ```
    token i's query ─┐
                     ├─► score_j = (Q[i] · K[j]) / √d  for every j ≤ i   (j > i → −∞ when causal)
    keys K[0..n] ────┘                    │
                                          ▼
                              weights = softmax(scores)       (they add up to 1)
                                          │
    values V[0..n] ──────────────────────►├─► output_i = Σ_j weights_j · V[j]
    ```

    #### Worked example 1: softmax with numbers
    `softmax([2, 1, 0])`: e² = 7.389, e¹ = 2.718, e⁰ = 1, sum = 11.107 → **[0.665, 0.245, 0.090]**.
    Subtracting the maximum first (`[0, −1, −2]`) gives exactly the same result, but never overflows: `math.exp(1000)` crashes, `math.exp(0)` doesn't.
    And e^(−∞) = 0, which is how the mask removes a position completely.

    #### Worked example 2: one attention row (d = 2, causal)
    Q[1] = [1, 1]; K = [[1, 0], [0, 1], [1, 1]]; V = [[1, 0], [0, 1], [2, 2]].
    1. Scores: Q[1]·K[0] / √2 = 0.707, Q[1]·K[1] / √2 = 0.707, and position 2 is in the future → −∞.
    2. Weights: softmax([0.707, 0.707, −∞]) = [0.5, 0.5, 0].
    3. Output: 0.5·[1, 0] + 0.5·[0, 1] + 0·[2, 2] = **[0.5, 0.5]**. Without the mask, token 2 (score 1.414) would have dominated.

    | Variant | Idea | Why |
    |---|---|---|
    | **MHA** | many heads, each with its own K/V | the original (Vaswani 2017) |
    | **MQA** | all query heads share *one* K/V head | tiny KV-cache, faster decoding |
    | **GQA** | groups of query heads share K/V | most of MHA's quality at nearly MQA's cost: common in open models |
    | **MLA** | K/V compressed into a low-rank latent (DeepSeek-V2) | even smaller cache |
    | **Sliding window / hybrid** | some layers only see the last *w* tokens | long context, cheaply (Gemma 4 mixes local and global layers) |
    | **RoPE** | rotate Q and K by position | relative position shows up in the dot product |

    #### Common misconceptions
    - **"Attention weights explain why the model answered."** They show where information flowed in one layer and head, not the reason. Treat them as a hint, not an explanation.
    - **"A 128k context window means the model uses all 128k tokens equally well."** Quality often drops for information buried in the middle of very long contexts. Put the important parts near the start or the end (Liu et al. 2023, *Lost in the Middle*, [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)).
    - **"Sliding-window attention can't see old tokens."** In hybrid models such as Gemma 4, local layers (a 512- or 1024-token window) are interleaved with global layers that see everything.

    > 📚 Sources: Vaswani et al. 2017, [arXiv:1706.03762](https://arxiv.org/abs/1706.03762); MQA [arXiv:1911.02150](https://arxiv.org/abs/1911.02150);
    > GQA [arXiv:2305.13245](https://arxiv.org/abs/2305.13245); MLA (DeepSeek-V2) [arXiv:2405.04434](https://arxiv.org/abs/2405.04434);
    > RoPE [arXiv:2104.09864](https://arxiv.org/abs/2104.09864); Gemma 4 window sizes from the [model card](https://gemma.ai/models/gemma-4/model-card/), checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: exponentials, infinity and dot products
    Run this to see why softmax must subtract the maximum, and how `-inf` behaves. No exercise is solved here.
    """),
    code('''
    import math

    try:
        math.exp(1000)
    except OverflowError as e:
        print("math.exp(1000) →", type(e).__name__, e)
    print("math.exp(1000 - 1000) =", math.exp(1000 - 1000))
    print("math.exp(-math.inf)   =", math.exp(-math.inf))
    print("max([3.0, -math.inf]) =", max([3.0, -math.inf]))
    print("-math.inf - 5         =", -math.inf - 5)

    a, b = [1.0, 2.0, 3.0], [4.0, 5.0, 6.0]
    print("dot(a, b) =", sum(x * y for x, y in zip(a, b)))        # 1*4 + 2*5 + 3*6 = 32
    print("0.5*[1,0] + 0.5*[0,1] =", [0.5 * x + 0.5 * y for x, y in zip([1.0, 0.0], [0.0, 1.0])])
    '''),
    task_card(
        "2b.3", "a numerically stable `softmax`",
        "Turn a list of scores into probabilities that add up to 1, without overflowing.",
        [("softmax([2.0, 1.0, 0.0])", "[0.665, 0.245, 0.090] (rounded)"),
         ("softmax([1000.0, 1000.0])", "[0.5, 0.5]"),
         ("softmax([0.0, -inf])", "[1.0, 0.0]")],
        [
            "Find the largest score.",
            "Subtract it from every score, then take `math.exp` of each.",
            "Divide each by the sum of all of them.",
        ],
        [
            "huge equal scores (1000, 1000) must not overflow",
            "a `-inf` entry gets probability exactly 0",
        ],
        ["softmax sums to 1 and is stable"],
        concepts="`max`, `math.exp`, list comprehensions",
    ),
    hints(
        """
        Softmax doesn't change if you add or subtract the same number from every input (it cancels when you divide).
        So pick the number that keeps every exponent at most 0: the maximum.
        """,
        """
        Two list comprehensions are enough: one for the exponentials, one for the division. `math.exp(-math.inf)` is already `0.0`,
        so `-inf` needs no special case as long as the maximum itself is finite.
        """,
        """
        ```
        function softmax(xs):
            m    ← maximum of xs
            exps ← [ e^(x − m) for each x in xs ]
            total ← sum of exps
            return [ v / total for each v in exps ]
        ```
        """,
    ),
    code('''
    import math
    from tiny.internals import softmax, attention

    close = lambda a, b: all(abs(x - y) < 1e-6 for x, y in zip(a, b))
    check("softmax sums to 1 and is stable", lambda: close(softmax([1000.0, 1000.0]), [0.5, 0.5]) and close(softmax([0.0, -math.inf]), [1.0, 0.0]),
          hint="OverflowError means you forgot to subtract max(xs) before math.exp.")
    '''),
    task_card(
        "2b.4", "scaled dot-product `attention` with a causal mask",
        "For every query row, mix the value rows using softmax-weighted, scaled dot products with the keys.",
        [("worked example 2 above, row 1", "[0.5, 0.5]"),
         ("Q = K = identity (2×2), V = [[10,0],[0,10]], causal", "row 0 = [10.0, 0.0] (it can only see itself)")],
        [
            "Let d be the length of a query row.",
            "For each query row i: compute a score for every key row j: dot product divided by √d.",
            "If causal, set the score of every j greater than i to minus infinity.",
            "Turn the scores into weights with your `softmax`.",
            "The output row is the weighted sum of the value rows, one column at a time.",
            "Return the list of output rows (same number of rows as Q).",
        ],
        [
            "with `causal=True`, row 0 must equal `V[0]` exactly",
            "the **last** row is the same with or without the mask (it may see everything)",
            "`causal=False` lets row 0 attend to later rows too",
        ],
        ["attention with causal mask"],
        concepts="nested loops or comprehensions, `zip`, `math.sqrt`, `-math.inf`, your `softmax`",
    ),
    hints(
        """
        Think one row at a time: attention is "for each token, compute weights over the tokens it may see, then average their values".
        The mask is just "this score is −∞", and your softmax already turns −∞ into weight 0.
        """,
        """
        - A dot product is `sum(q * k for q, k in zip(row_q, row_k))`.
        - Mix the value rows column by column: for column c, add up `weights[j] * V[j][c]` over every j.
        - Build the output with an outer loop over `i`; `range(len(V[0]))` gives you the columns.
        """,
        """
        ```
        function attention(Q, K, V, causal):
            d ← length of Q[0];  output ← empty list
            for i, q in enumerate(Q):
                scores ← [ dot(q, K[j]) / sqrt(d) for each j ]
                if causal: scores[j] ← −∞ for every j > i
                weights ← softmax(scores)
                row ← [ Σ_j weights[j] · V[j][c]  for each column c ]
                append row to output
            return output
        ```
        """,
    ),
    code('''
    def _attn():
        Q = [[1.0, 0.0], [0.0, 1.0]]
        K = [[1.0, 0.0], [0.0, 1.0]]
        V = [[10.0, 0.0], [0.0, 10.0]]
        causal = attention(Q, K, V)                 # row 0 can only see itself
        full = attention(Q, K, V, causal=False)
        w = softmax([1 / math.sqrt(2), 0.0])
        return close(causal[0], [10.0, 0.0]) and close(full[0], [10 * w[0], 10 * w[1]]) and close(causal[1], full[1])
    check("attention with causal mask", _attn,
          hint="Divide by sqrt(d) with d = len(Q[i]) (here 2), and mask only positions j > i (the diagonal stays visible).")
    '''),
    # ------------------------------------------------------------------ 3. Sampling
    md("""
    ### 3 · Sampling: what `temperature` and `top_p` really do

    The model outputs a **logit** per vocabulary token. The sampler:
    1. divides by **temperature** (< 1 sharpens, > 1 flattens; 0 = greedy argmax),
    2. applies softmax,
    3. **top-p (nucleus)** keeps the smallest set of tokens whose probabilities add up to ≥ p (Holtzman et al. 2019), renormalises, and samples.

    **Why it matters:** the `temperature` and `top_p` you pass in every API call (M00) control *this* code. For an agent that must emit
    valid tool-call JSON, you want a sharp distribution. For brainstorming, a flatter one.

    **Analogy:** a radio DJ choosing the next song. The logits are listener votes. Temperature is the DJ's mood: low means "always play
    the top request", high means "give the odd ones a chance". Top-p is a rule: "only consider the requests that together make up 90% of the votes",
    so the one person asking for a xylophone solo never gets played.

    ```
    logits ──÷ T──► softmax ──► sort desc ──► keep prefix until cumulative ≥ p ──► renormalise ──► weighted random draw
    {cat:2, dog:1, …}                          (the "nucleus")                                       (sample)
    ```

    #### Worked example: logits {A: 3, B: 2, C: 1, D: 0}
    | Step | A | B | C | D |
    |---|---|---|---|---|
    | softmax at T = 1 | 0.644 | 0.237 | 0.087 | 0.032 |
    | cumulative (sorted) | 0.644 | **0.881** | 0.968 | 1.000 |
    | top_p = 0.8: keep until cumulative ≥ 0.8 | ✔ | ✔ | ✘ | ✘ |
    | renormalised (÷ 0.881) | **0.731** | **0.269** | 0 | 0 |

    Temperature changes the first row: `softmax([2, 1, 0])` is [0.665, 0.245, 0.090] at T = 1, but at T = 0.5 the logits become [4, 2, 0]
    and the result is [0.867, 0.117, 0.016]. The favourite gets *more* likely. T = 0 is the limit: all probability on the argmax (greedy).

    #### Common misconceptions
    - **"temperature 0 is fully deterministic."** It's greedy, but real servers batch requests and use floating-point kernels whose results can vary, so outputs can still differ.
    - **"top_p = 0.9 keeps the top 90% of tokens."** It keeps the top tokens *by probability mass*: often just two or three tokens.
    - **"Change temperature and top_p together for more control."** The two interact. OpenAI's API reference recommends changing one or the other, not both.

    > 📚 Sources: Holtzman et al. 2019, *The Curious Case of Neural Text Degeneration*, [arXiv:1904.09751](https://arxiv.org/abs/1904.09751);
    > the "one or the other" advice from the [OpenAI Chat Completions reference](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create). Checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: sorting a dict, running totals and weighted draws
    These are the stdlib tools for the sampler. Run the cell: it uses made-up scores, not logits, and doesn't compute any distribution.
    """),
    code('''
    import random
    from itertools import accumulate

    votes = {"rock": 5, "jazz": 12, "pop": 8}
    ranked = sorted(votes.items(), key=lambda kv: kv[1], reverse=True)
    print(ranked)                                   # highest first
    print(list(accumulate(v for _, v in ranked)))   # running totals: 12, 20, 25
    print(max(votes, key=votes.get))                # the key with the biggest value

    rng = random.Random(0)                          # seeded → reproducible
    draws = rng.choices(list(votes), weights=list(votes.values()), k=10)
    print(draws)                                    # one call, k draws; rng.choices(..., k=1)[0] gives one item
    '''),
    task_card(
        "2b.5", "temperature and top-p (`next_token_distribution`)",
        "Turn a dict of logits into the probability distribution the sampler actually draws from.",
        [("{'A':3,'B':2,'C':1,'D':0}, temperature=1, top_p=0.8", "{'A': 0.731, 'B': 0.269} (rounded)"),
         ("L (the check's logits), temperature=0", "{'cat': 1.0}")],
        [
            "If temperature is 0, return the single highest-logit token with probability 1.0.",
            "Otherwise divide every logit by the temperature and apply softmax.",
            "Sort the tokens by probability, highest first.",
            "Walk down the sorted list, keeping tokens and adding up their probabilities; stop right after the total reaches top_p.",
            "Divide each kept probability by the kept total, and return them as a dict.",
        ],
        [
            "temperature 0 must not divide by zero",
            "lower temperature → the top token's probability goes **up**; higher → down",
            "the result always sums to 1 (after renormalising)",
            "top_p=0.9 on the check's logits keeps exactly `cat` and `dog`",
        ],
        ["temperature 0 is greedy", "temperature sharpens / flattens", "top-p keeps the nucleus and renormalises"],
        concepts="your `softmax`, `sorted(..., reverse=True)`, a running total, dict comprehensions",
    ),
    hints(
        """
        Three stages, in order: **reshape** (temperature), **normalise** (softmax), **truncate** (top-p) and normalise again.
        Keep token names and numbers together all the way through so you can rebuild a dict at the end.
        """,
        """
        - Your `softmax` takes a list, so keep the keys in a parallel list: `keys = list(logits)`.
        - The "add, then check" order matters in the top-p loop: add the token first, then stop if the running total is ≥ top_p.
          That way the top token is always kept, even with a tiny top_p.
        """,
        """
        ```
        function next_token_distribution(logits, temperature, top_p):
            if temperature == 0:
                return { the key with the largest logit: 1.0 }
            keys  ← list of tokens
            probs ← softmax([ logits[k] / temperature for k in keys ])
            ranked ← pairs (key, prob) sorted by prob, highest first
            kept ← empty list;  total ← 0
            for (key, prob) in ranked:
                append (key, prob) to kept;  total ← total + prob
                if total ≥ top_p: stop
            return { key: prob / total  for (key, prob) in kept }
        ```
        """,
    ),
    code('''
    import random
    from tiny.internals import next_token_distribution, sample

    L = {"cat": 2.0, "dog": 1.0, "car": 0.0, "xylophone": -3.0}
    check("temperature 0 is greedy", lambda: expect(next_token_distribution(L, temperature=0), {"cat": 1.0}, "next_token_distribution(L, temperature=0)"),
          hint="Handle temperature == 0 before dividing by it.")

    def _temp():
        cold, hot = next_token_distribution(L, 0.5), next_token_distribution(L, 2.0)
        return cold["cat"] > next_token_distribution(L, 1.0)["cat"] > hot["cat"] and abs(sum(hot.values()) - 1) < 1e-9
    check("temperature sharpens / flattens", _temp, hint="Divide the logits by the temperature (don't multiply), then softmax.")

    def _top_p():
        d = next_token_distribution(L, 1.0, top_p=0.9)
        return expect(set(d), {"cat", "dog"}, "tokens kept by top_p=0.9") and abs(sum(d.values()) - 1) < 1e-9
    check("top-p keeps the nucleus and renormalises", _top_p,
          hint="cat≈0.66, cat+dog≈0.91: stop as soon as the running total reaches top_p, then divide by the kept total.")
    '''),
    task_card(
        "2b.6", "draw a token (`sample`)",
        "Pick one token at random, using the probabilities from `next_token_distribution`.",
        [("L, temperature=1, top_p=0.9, rng=random.Random(0), 300 times", "only 'cat' and 'dog', with 'cat' more often")],
        [
            "If no `rng` was given, create one (`random.Random()`).",
            "Get the distribution from `next_token_distribution`.",
            "Draw one token with `rng.choices`, using the probabilities as weights, and return it.",
        ],
        [
            "tokens outside the nucleus are never drawn",
            "the draw must use the `rng` you were given, so a seeded run is reproducible",
        ],
        ["sample draws from the distribution"],
        concepts="`random.Random`, `rng.choices(population, weights=..., k=1)`",
    ),
    hints(
        """
        All the maths already lives in `next_token_distribution`. `sample` is just the weighted die roll on top of it.
        """,
        """
        `rng.choices(...)` returns a **list**, even for one draw. Take its first element. Pass keys and weights as two lists in the same order.
        """,
        """
        ```
        function sample(logits, temperature, top_p, rng):
            rng  ← rng, or a new random generator if none was given
            dist ← next_token_distribution(logits, temperature, top_p)
            return one key drawn from dist, weighted by its probability
        ```
        """,
    ),
    code('''
    def _sample():
        rng = random.Random(0)
        draws = [sample(L, 1.0, top_p=0.9, rng=rng) for _ in range(300)]
        return expect(set(draws), {"cat", "dog"}, "set of tokens drawn") and draws.count("cat") > draws.count("dog")
    check("sample draws from the distribution", _sample, hint="rng.choices returns a list: return its first element, not the list.")
    '''),
    # ------------------------------------------------------------------ 4. MoE
    md("""
    ### 4 · Mixture of Experts

    The FFN layer is replaced by **N experts** plus a **router**: each token goes to only its top-k experts.
    The model *has* many parameters but *uses* few per token. Example: Gemma 4 26B A4B has 128 experts, 8 active plus 1 shared, about 3.8B active parameters (25.2B in total).
    The catch: **all** experts must still fit in memory, and the router has to be trained to balance load across experts.

    **Why it matters:** when you pick a local model for your agent, "26B A4B" tells you two different things: *speed* is roughly that of a
    4B model, but *memory* is that of a 26B model.

    **Analogy:** a hospital triage nurse. Every patient (token) is seen by only the two most relevant specialists, not by all 128 doctors.
    The nurse also decides how much each specialist's opinion counts.

    ```
    token ─► router (gate logits, one per expert) ─► top-k experts ─► softmax over those k ─► Σ weight_e · expert_e(token)
             [1.0, 3.0, 0.5, 2.0]                     experts 1 and 3     [0.731, 0.269]
    ```

    #### Worked example
    Gate logits `[1.0, 3.0, 0.5, 2.0]`, k = 2. The two largest are expert 1 (3.0) and expert 3 (2.0).
    Softmax over **only those two**: e³ / (e³ + e²) = 0.731 and 0.269. Result: `[(1, 0.731), (3, 0.269)]`.
    If you took the softmax over all four logits first, the two weights would add up to less than 1: that's the most common mistake.

    #### Common misconceptions
    - **"An MoE model with 4B active parameters needs only 4B parameters' worth of memory."** No: every expert must be loaded, because any token may pick any expert.
    - **"Each expert is a topic specialist (one for maths, one for French…)."** Routing is learned per token and per layer; experts rarely map onto human topics cleanly.

    > 📚 Sources: Shazeer et al. 2017, [arXiv:1701.06538](https://arxiv.org/abs/1701.06538); Switch Transformer [arXiv:2101.03961](https://arxiv.org/abs/2101.03961);
    > Mixtral [arXiv:2401.04088](https://arxiv.org/abs/2401.04088); Gemma 4 expert counts from the [model card](https://gemma.ai/models/gemma-4/model-card/), checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: ranking positions in a list
    The router needs the *positions* of the largest values, not the values themselves. Run this on a list of exam scores.
    """),
    code('''
    scores = [72, 95, 60, 88]
    print(list(enumerate(scores)))                                  # (position, value) pairs
    print(sorted(enumerate(scores), key=lambda p: p[1], reverse=True))
    print(sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:2])   # positions of the top 2
    '''),
    task_card(
        "2b.7", "route a token to its experts (`moe_route`)",
        "Pick the top-k experts by gate logit and weight them with a softmax over just those k.",
        [("moe_route([1.0, 3.0, 0.5, 2.0], k=2)", "[(1, 0.731), (3, 0.269)] (rounded)")],
        [
            "Find the positions of the k largest gate logits.",
            "Apply softmax to only those k logits.",
            "Pair each position with its weight.",
            "Return the pairs sorted by weight, highest first.",
        ],
        [
            "weights are renormalised over the chosen k only, so they add up to 1",
            "the result lists expert **indices**, not logits",
        ],
        ["moe_route picks top-k and renormalises"],
        concepts="`sorted(range(n), key=...)`, slicing, your `softmax`",
    ),
    hints(
        """
        Select first, normalise second. The experts that weren't chosen take no part in the softmax at all.
        """,
        """
        Sort the indices by their logit (descending) and slice off the first k. Because softmax keeps the order of its inputs,
        the pairs come out already sorted by weight.
        """,
        """
        ```
        function moe_route(gate_logits, k):
            top ← the k indices with the largest gate_logits, largest first
            weights ← softmax([ gate_logits[i] for i in top ])
            return list of (top[n], weights[n]) for each n, highest weight first
        ```
        """,
    ),
    code('''
    from tiny.internals import moe_route

    def _moe():
        r = moe_route([0.1, 2.0, -1.0, 2.0 + math.log(3)], k=2)
        return expect([i for i, _ in r], [3, 1], "expert indices, highest weight first") and close([w for _, w in r], [0.75, 0.25])
    check("moe_route picks top-k and renormalises", _moe, hint="Softmax over only the k chosen logits, not over all of them.")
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

    ```
    raw text ─► pre-training ─► base model ─► SFT ─► instruct model ─► RLHF / DPO ─► chat model ─► RLVR / GRPO ─► reasoning model
                (next token)                 (examples)               (preferences)               (verifiable rewards)
    ```

    **Open vs closed weights.** Open-weight (Gemma, Llama, Qwen, Mistral, DeepSeek…) means you can run it locally, fine-tune it and inspect it. Closed (GPT, Claude, Gemini) means API only.
    *Open-weight ≠ open-source*: read the licence. Some restrict use or scale, and terms change between releases.

    **Prompting vs RAG vs fine-tuning.** Try them in that order. Fine-tune to change **behaviour or format** (tone, a JSON schema, tool-calling style). For **knowledge**, use RAG (M05): it's updatable and citable.

    > 📚 Sources: InstructGPT [arXiv:2203.02155](https://arxiv.org/abs/2203.02155); DPO [arXiv:2305.18290](https://arxiv.org/abs/2305.18290);
    > DeepSeekMath/GRPO [arXiv:2402.03300](https://arxiv.org/abs/2402.03300); DeepSeek-R1 [arXiv:2501.12948](https://arxiv.org/abs/2501.12948);
    > PRM [arXiv:2305.20050](https://arxiv.org/abs/2305.20050); TTRL [arXiv:2504.16084](https://arxiv.org/abs/2504.16084); LoRA [arXiv:2106.09685](https://arxiv.org/abs/2106.09685). Links checked 2026-12-21.
    """),
    md("""
    ## 🔬 Explore (live): look at a real model's probabilities

    This asks your model for the **top-5 log-probabilities** of its first output token, then feeds them through *your* sampler at three temperatures.
    **What to look for:** at T = 0.5 the top token should take almost all the probability; at T = 1.5 the others catch up.
    Is the model's top choice "blue"? How confident is it? (Not every server returns log-probs: the cell tells you if yours doesn't.)
    """),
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
    md("""
    **Offline experiment: your tokenizer on real text.** This trains 200 merges on the first 20,000 characters of the M00 notebook.
    **What to look for:** which pieces merged? Indentation (a run of four spaces) becomes one token and common fragments such as `ent` or `re` merge,
    while a rare word such as `Chennai` stays mostly as single letters. That's exactly why rare words cost more tokens.
    With only 200 merges even `return` is still split; real tokenizers run around 100k merges, so it would be one token there.
    """),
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
    takeaways(
        [
            "Models read and write **tokens**, learned by BPE merges. Token counts drive price, latency and context limits, and differ between models.",
            "**Attention** mixes the values of earlier tokens, weighted by softmax(Q·K/√d). Its cost and the KV-cache grow with context length.",
            "The **sampler** is ordinary code: temperature reshapes the distribution, top-p truncates it, and then a weighted die is rolled.",
            "**MoE** models use few parameters per token but must hold all of them in memory.",
            "For agents: low temperature for tool calls and JSON, RAG for knowledge, fine-tuning for behaviour and format.",
        ],
        {
            "Token": "a chunk of text from the tokenizer's vocabulary; the unit of billing and context",
            "BPE": "Byte-Pair Encoding: learn a vocabulary by repeatedly merging the most frequent adjacent pair",
            "Logit": "the model's raw, unnormalised score for one vocabulary token",
            "Softmax": "turns scores into probabilities: exponentiate, then divide by the sum",
            "Causal mask": "sets scores for future positions to −∞ so a token can't see ahead",
            "KV-cache": "the stored keys and values of earlier tokens, reused for each new token",
            "Temperature": "divides logits before softmax; < 1 sharpens, > 1 flattens, 0 = greedy",
            "Top-p (nucleus)": "keep the smallest set of top tokens whose probabilities sum to ≥ p",
            "MoE": "Mixture of Experts: a router sends each token to its top-k expert networks",
        },
        [
            "Train a BPE tokenizer and explain why encoding replays merges in order",
            "Compute an attention row by hand, with and without a causal mask",
            "Explain what `temperature` and `top_p` do to the next-token distribution, with numbers",
            "Read a model name like \"26B A4B\" and predict its speed and memory needs",
            "Choose between prompting, RAG and fine-tuning for a given agent problem",
        ],
    ),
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
