# 分片报告：verify-arch-layer

> 队：session-36378bd5
> 描述：Verify the architectural anti-leakage layer
> 分身文件：`agent-averify-arch-layer-4ff8b086064b364f.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Done. Report at `C:/Users/<USER>\finagent\docs\_digest\verify-arch-layer.md` (read-only task; that file is the only thing I wrote).

## Verdicts

**① FinCAD — the headline surprise: the user did *not* distort this one.**
arXiv 2605.24564v2 (Li/Wang/Ma, Edinburgh; v1 2026-05-23, v2 2026-08-29). `parametric look-ahead bias` is verbatim; −67.1% is verbatim. And critically — FinCAD **does** propose the *method*, not just the diagnosis: *"an inference-time adaptation of Context-Aware Decoding that attenuates contributions from memorised historical outcomes without retraining."* I went in expecting a diagnosis-read-as-solution; it isn't.

Two caveats I did find:
- −67.1% is the **max over 5 models**, not a typical value (Qwen2.5-14B −45.4%, Phi-4-14B −19.1%, small-cap −0.9%).
- The project *already* has an over-read on file: `docs/_digest/learn-agent-architecture.md:99-106` renders −67.1% as "how much of the backtested alpha is memory" — the exact reading the paper disclaims (*"rather than … an exact estimate of contamination"*).

**② MinTRL — the sentence exists, but its subject is a different quantity.**
*"MinBTL should be considered a necessary, non-sufficient condition to avoid overfitting"* — **MinBTL**, not MinTRL. And the same paper, immediately before, separates them: *"MinTRL was developed to evaluate a strategy's track record (a single realized path, N=1). The question we are asking now is different…"* The MinTRL source paper never attaches necessary/sufficient to MinTRL at all.

**③ Alpha-R1 — talks about regime shifts, never tests one.** 20 `regime` / 13 `shift` hits, all motivation or assertion. No regime-labeled time axis, no per-regime table. Its only robustness tests are parameter heatmaps and **zero-shot CSI 300 → CSI 1000** — cross-sectional universe transfer, not a temporal regime switch.

**④ The layer I was asked to break — I could not break it, and I could not vindicate it. It is *undecidable*, not false.**
- Independent verification: **0** on every path (OpenAlex `cited_by_count=0`, `cites:` 0, the term is used nowhere else, GitHub 2★/0 fork/0 issue).
- **I killed my own strongest evidence**: Look-Ahead-Bench predates FinCAD by 4 months, so its silence is not non-replication.
- The real finding is that **the authors state the identification is impossible**: *"no counterfactual ground truth permits identifiable precision or recall for α(s,t), or an exact decomposition"* and *"Residual memorisation may persist … in pathways that the chosen probe does not detect."* The team lead's suspicion is written into the paper's own Limitations.
- The **evaluated configuration is undeliverable here**: σ_ref comes from *post-cutoff* confidence (authors call it transductive; the inductive variant is explicitly unevaluated) — so forward use needs the unevaluated variant, historical replay needs data outside the window, i.e. it *introduces* the very look-ahead the layer exists to prevent.
- It also can't be built: needs next-token logits, `grep logprob src/` = 0 hits, main model is a closed API, local model is 3B (below the paper's 7–14B floor).
- And the premise is missing: **the project has no record of `deepseek-v4-flash`'s cutoff**, so the knowledge window is unbounded on our side.

**⑤ Layer ③** — I **rejected the team lead's own hypothesis** (rule-based regime labels never touch the LLM, so it isn't knowledge-window circularity) and found two worse things. Numerically: recalced MinTRL, validated to the paper's own anchors (2.73/2.83/3.24 y), so 12–18 months per state needs a per-state Sharpe ≥ ~2; at a realistic ~1 it's **2–3× short**. Structurally: the fallback branch is **fail-open** — "≥2 switches" is silently replaced by "window is long enough", so a 24-month one-way bull market with **zero** switches passes, admitting exactly the sample the condition exists to exclude.

I gave two credits where due (①c is not a distortion; the fallback's motive is sound) and flagged one framing stretch ("架构性" — the paper says *inference-time*, and positions FinCAD as *parallel to*, not outside, statistical corrections). Four executable detection criteria are in §七, with a hard precondition on D2: the hardcoded `0.5` at `src/agent/orchestrator.py:1143/1145` must go first, or the probe is vacuously green.
