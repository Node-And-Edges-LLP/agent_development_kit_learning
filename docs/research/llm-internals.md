# Research note: Inside the LLM

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M02b** · Closes audit gaps 1–3, 8–10

## Tokens → vectors → attention → probabilities → sampling
| Step | Key idea | Primary source |
|---|---|---|
| Tokenization (BPE) | repeatedly merge the most frequent adjacent pair; the vocabulary = base symbols + merges | Sennrich et al. 2015, [arXiv:1508.07909](https://arxiv.org/abs/1508.07909) |
| Scaled dot-product attention | `softmax(QKᵀ/√d)·V`, causal mask for decoders | Vaswani et al. 2017, [arXiv:1706.03762](https://arxiv.org/abs/1706.03762) |
| Positions: RoPE | rotate Q/K by position-dependent angles, so relative position appears in the dot product | Su et al. 2021, [arXiv:2104.09864](https://arxiv.org/abs/2104.09864) |
| Sampling | logits / temperature → softmax → optional top-k / **top-p (nucleus)** filter → draw | Holtzman et al. 2019, [arXiv:1904.09751](https://arxiv.org/abs/1904.09751) |

## Attention variants (they mostly trade KV-cache memory against quality)
| Variant | K/V heads | Source |
|---|---|---|
| MHA | one per query head | Vaswani 2017 |
| MQA | one shared | Shazeer 2019, [arXiv:1911.02150](https://arxiv.org/abs/1911.02150) |
| GQA | groups of query heads share one | Ainslie et al. 2023, [arXiv:2305.13245](https://arxiv.org/abs/2305.13245) |
| MLA | K/V compressed into a low-rank latent | DeepSeek-V2 2024, [arXiv:2405.04434](https://arxiv.org/abs/2405.04434) |
| Sliding-window / hybrid local-global | some layers only see a recent window | e.g. Gemma 4 (window of 512 or 1024 tokens), [model card](https://ai.google.dev/gemma/docs/core/model_card_4) |

## Mixture of Experts
A router sends each token to the top-k of N expert FFNs: you get many parameters, but only a few are active per token.
Sources: Shazeer et al. 2017, [arXiv:1701.06538](https://arxiv.org/abs/1701.06538); Switch Transformer, [arXiv:2101.03961](https://arxiv.org/abs/2101.03961); Mixtral, [arXiv:2401.04088](https://arxiv.org/abs/2401.04088).
A current example: Gemma 4 26B A4B has 128 experts, 8 active plus 1 shared, about 3.8B active parameters. Every parameter still has to fit in memory ([model card](https://ai.google.dev/gemma/docs/core/model_card_4), checked 2026-12-17).

## Training pipeline
pre-training (next token) → **SFT** (instruction data) → preference tuning: **RLHF** (InstructGPT, [arXiv:2203.02155](https://arxiv.org/abs/2203.02155)) or **DPO** ([arXiv:2305.18290](https://arxiv.org/abs/2305.18290))
→ reasoning RL: **RLVR / GRPO** (DeepSeekMath, [arXiv:2402.03300](https://arxiv.org/abs/2402.03300); DeepSeek-R1, [arXiv:2501.12948](https://arxiv.org/abs/2501.12948)).
Reward models: **ORM** (scores the outcome) vs **PRM** (scores each step: Lightman et al., [arXiv:2305.20050](https://arxiv.org/abs/2305.20050)). **TTRL**: RL at test time on unlabeled data using majority-vote rewards ([arXiv:2504.16084](https://arxiv.org/abs/2504.16084)).
Cheap adaptation: **LoRA** ([arXiv:2106.09685](https://arxiv.org/abs/2106.09685)).

## Open vs closed weights · fine-tuning vs prompting
- *Open-weight* ≠ *open-source*: check the licence (Apache-2.0, Llama/Gemma community licences carry use restrictions). Re-check per model; licences change between releases.
- Order to try: **prompting → RAG → fine-tuning (LoRA)**. Fine-tune for *behaviour and format*. For *knowledge*, use RAG.

## Open questions to re-check
- Do new frontier open models use MLA, GQA or something newer? Has hybrid local/global attention become the default?
