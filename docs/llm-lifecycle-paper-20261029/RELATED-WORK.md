# RELATED WORK — external literature

**Channel status, 2026-10-29:**
- `wigolo` MCP: **failed to connect** (`CONNECT_TIMEOUT` after 30 s). Not used.
- `WebFetch`: **blocked on every domain tried, not just arXiv.** Retested 2026-10-29 late: `ar5iv.labs.arxiv.org`, `icml.cc` and `example.com` all return the same "Unable to verify if domain X is safe to fetch". ⇒ the channel is unusable in this session, so **no paper's full text was read**, and the earlier phrasing that named only arXiv was too narrow. Nothing below was upgraded from `检索条目` by fetching.
- `WebSearch`: **works**. Entries in group B are therefore taken from *search result titles and URLs*, not from the papers' full text.

**Reading-depth legend** applied to every entry:
- `全文` — I read the paper text.
- `检索条目` — I saw the title + URL in a search result listing only. Claims attributed to it must be re-checked before submission.
- `内部转引` — an internal artifact quotes it verbatim; I did not see the original in this session.

⛔ No entry below was written from memory. Where a paper is well known but I did not retrieve it in this session, it is **not** listed.

---

## A. Papers already fetched into the repository on 2026-10-26 (verbatim quote blocks exist on disk)

Source: `docs/audit-20261023/RESEARCH-20261026-item7-literature-and-second-thought.md:23-82`, which states each was fetched from the original page. **I could not re-verify any of them** (arXiv fetch blocked). All four arXiv IDs are quoted from that file.

| # | Title | URL (as recorded) | Date first read | My depth | Why it matters here |
|---|---|---|---|---|---|
| A1 | Capacity-Dependent Effects of Data Selection for Reasoning (COLM 2026; Dang / Hoang / Jia) | `arXiv:2608.13721` (URL not recorded in the source file) | 2026-10-26 | 内部转引 | Students 1.5B–8B, stronger teachers — same direction as this programme. Reports small models fail to absorb low-likelihood supervision. |
| A2 | The Quality-Utility Paradox (ICML 2026; Qian et al.) | `arXiv:2606.16152` (URL not recorded) | 2026-10-26 | 内部转引 | Oracle-refined data underperforms student-generated + rejection-sampled traces — directly against this programme's rat arm. |
| A3 | Weak-to-Strong Generalization via Direct-OPD (v2; Feng et al.) | `arXiv:2607.05394` (URL not recorded) | 2026-10-26 | 内部转引 | Needs the teacher's own pre/post-RL checkpoints; unavailable for an API teacher. Cited as a *non-transferable* method. |
| A4 | Scaling Properties of Same-Family On-Policy Distillation (Bao et al.) | `arXiv:2609.32722` (URL not recorded) | 2026-10-26 | 内部转引 | Scopes "student exceeds teacher" to weak-to-strong only. The repo records the scope caveat explicitly. |
| A5 | The Signal is in the Steps (LALP) | `PMLR 306:55125-55155` (URL not recorded) | 2026-10-26 | 内部转引 | "Perplexity deception" — lower training loss, worse downstream. Supports per-step over per-trajectory scoring. |

⚠ **Before submission**: A1–A5 must be re-fetched and their URLs recorded. `arXiv:2609.32722` is dated September 2026, which is plausible against a 2026-10-26 retrieval but was not checked today.

---

## B. Retrieved by WebSearch on 2026-10-29 (title + URL seen; full text not read)

| # | Title | URL | Date read | Depth | Maps to |
|---|---|---|---|---|---|
| B1 | Benchmark Inflation: Revealing LLM Performance Gaps Using Retro-Holdouts (ICML 2024) | https://icml.cc/virtual/2024/36410 | 2026-10-29 | 检索条目 | Closest prior art to §3.1 (held-out validity) and to the corpus-face negative result. Their unit is the test set; ours is the criterion. |
| B2 | Measuring what Matters: Construct Validity in Large Language Model Benchmarks | https://arxiv-org.ezproxy.obspm.fr/html/2511.04703v1 (canonical appears to be arXiv:2511.04703) | 2026-10-29 | 检索条目 | Frames benchmark scores as construct-validity claims — the same move as "conclusion strength vs evidence strength". |
| B3 | Position: Embracing Negative Results in Machine Learning | https://ar5iv.labs.arxiv.org/html/2406.03980 | 2026-10-29 | 检索条目 | Direct support for §4.2 (reporting closed faces as results). |
| B4 | Pre-registration for Predictive Modeling | https://ar5iv.labs.arxiv.org/html/2311.18807 | 2026-10-29 | 检索条目 | Support for rule T-a (calibre frozen before the run). |
| B5 | A Two-Sided Discussion of Preregistration of NLP Research | https://ar5iv.labs.arxiv.org/html/2302.10086 | 2026-10-29 | 检索条目 | The counter-argument: preregistration can become flag-planting. Needs a paragraph in §5. |
| B6 | NeurIPS 2021 Preregistration Workshop (PMLR v181, Albanie et al.) | https://proceedings.mlr.press/v181/albanie22a/albanie22a.pdf | 2026-10-29 | 检索条目 | Precedent for a *review protocol* over experiment proposals. |
| B7 | Dataset Distillation for Memorized Data: Soft Labels can Leak Held-Out Teacher Knowledge | https://ar5iv.labs.arxiv.org/html/2506.14457v1 (arXiv:2506.14457) | 2026-10-29 | 检索条目 | Direct support for rule T-b (the ruler must itself pass T). |
| B8 | Reproducibility: The New Frontier in AI Governance (Mason-Williams, 2025) | https://www.semanticscholar.org/paper/Reproducibility%3A-The-New-Frontier-in-AI-Governance-Mason-Williams-Mason-Williams/1c750c3e3c4ee5cede9ba1b28b5a189f9df74ca1 | 2026-10-29 | 检索条目 | Frames negative-result publication as governance infrastructure. |
| B9 | awesome-data-contamination (curated paper list) | https://github.com/lyy1994/awesome-data-contamination | 2026-10-29 | 检索条目 | Index for the contamination/leakage section; not itself a citable result. |

---

## C. Where this work sits (argument, not citation)

Three circles, and the paper sits at their intersection:

1. **Construct validity for LLM benchmarks** (B1, B2). These ask *is the benchmark measuring what it claims*. This paper asks a prior question: *is the instrument able to distinguish the claim from its negation*. B1's retro-holdout is the closest method; the difference is that we apply hold-out logic to the **criterion** (does the judge exist, is the producer on an automatic path, can the criterion go red) rather than to the test set.

2. **Preregistration and negative results in ML** (B3, B4, B5, B6, B8). B4/B5 are the two sides of the standard debate; this paper does not add to it. It *uses* T-a and reports what happened when it was violated in-house (C23). B3 is the closest statement of the reporting norm this paper follows.

3. **Distillation and held-out knowledge** (A1–A5, B7). B7 is the sharpest: soft labels leak held-out teacher knowledge, so a high student score can be the ruler remembering. That is exactly rule T-b, and it is why §3.1 treats the ruler as an object to be validated rather than a given.

**What is genuinely new here, stated conservatively**: the five-state reachability taxonomy (§3.4), in particular `COLINEAR` — an entry point that exists but is confounded with other variables, so no effect is attributable. I have not found prior art for this in the retrieved set. ⚠ That is *not* the same as "it does not exist"; B2's construct-validity codebook may cover an equivalent notion under another name, and I have not read it.

---

## E. Three distillation references supplied on 2026-10-30 — checked, one corrected, one rejected

Channel re-test on 2026-10-30: `WebSearch` works; `WebFetch` still refuses **every** domain tried,
including `arxiv.org` itself ("Unable to verify if domain arxiv.org is safe to fetch"). So nothing
below was read in full text. Depth = `检索条目` throughout: title, authors, venue and abstract
summary seen in search results, not the paper.

**Depth raised on 2026-10-31, without raising it to "read".** The local `wigolo` MCP client fetched
the pages directly — no domain refusal, `http_status 200` on every fetch below — so the evidence is
now the papers' **own abstract pages and publisher landing pages**, not third-party search snippets:

| What was fetched | What it printed | Effect on the entry |
|---|---|---|
| `https://aclanthology.org/2024.emnlp-main.349/` | Title "Investigating Mysteries of CoT-Augmented Distillation"; Somin Wadhwa, Silvio Amir, Byron C. Wallace; "Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing. 2024"; DOI link `10.18653/v1/2024.emnlp-main.349` | E1's venue is now confirmed at the publisher, not inferred from a search result |
| `https://arxiv.org/abs/2406.14511` | Same title and authors; abstract states (1) placing CoT after labels is consistently better, (2) gains survive rationale permutation | E1's abstract-level claims confirmed at source |
| `https://aclanthology.org/2024.emnlp-main.875/` | Title "Improve Student's Reasoning Generalizability through Cascading Decomposed CoTs Distillation"; Chengwei Dai, Kun Li, Wei Zhou, Songlin Hu; EMNLP 2024; DOI `10.18653/v1/2024.emnlp-main.875`; abstract: "decomposing the traditional single-step learning process into two cascaded learning steps … removing the answer from outputs and concatenating the question with the rationale as input" | **E3's venue was UNVERIFIED before this fetch** (Semantic Scholar HTTP 429, DBLP Anubis bot wall, an OpenAlex locations filter returning `count: 0`). It is now confirmed by two independent routes: the ACL Anthology landing page and `api.openalex.org/works/doi:10.48550/arxiv.2405.19842` (`type: conference-paper`, `publication_year: 2024`, source "Conference on Empirical Methods in Natural Language Processing"). Ledger row `C138` |
| `https://arxiv.org/abs/2502.00330` | "From Few to Many: Self-Improving Many-Shot Reasoners Through Iterative Optimization and Generation" (BRIDGE) | **re-confirms E2's identifier conflict**: the supplied id is a different paper. The rejected reference stays rejected |

⚠ What did **not** change: no full text of any of the three was read, so none of their *results*
(quantities, table values, experimental settings beyond the abstract) is used anywhere in the paper.
The paper cites E1 and E3 only for what their abstracts state, and `C94` / `C138` keep
`verified = false` for exactly that reason. The one claim that moved is a **venue label**, and a venue
label is checkable at the publisher's own page — which is what was done.

| # | Reference as supplied | What the search returned | Status | Tied to which number of ours |
|---|---|---|---|---|
| E1 | Wadhwa et al., EMNLP 2024, arXiv:2406.14511 — CoT distillation transfers surface form / keywords, limited reasoning transfer | **Confirmed.** "Investigating Mysteries of CoT-Augmented Distillation", Wadhwa, Amir & Wallace, EMNLP 2024 main (ACL Anthology 2024.emnlp-main.349), arXiv:2406.14511. Abstract-level findings: label-first ordering (rationale *after* the answer) works better; rationales need not be coherent (gains survive token permutation); a few key tokens suffice | **accepted, cited** | `ratfmt_v3` = **216/240**, exactly equal to `L0` (216/240), b+c = 6, exact McNemar **p = 1.00** — adding the rationale moves nothing once format is held fixed. It also explains why our format face is not evidence of reasoning transfer |
| E2 | "Reasoning Scaffolding", ICLR 2026, arXiv:2502.00330 — skeleton with **erroneous** chains still +30.1%, gain from scaffold not correctness | **Identifier conflict.** arXiv:2502.00330 is a *different* paper: "From Few to Many: Self-Improving Many-Shot Reasoners…" (BRIDGE). A paper titled "Reasoning Scaffolding: Distilling the Flow of Thought from LLMs" does exist, ICLR 2026, OpenReview **FcuJY1dK7s** (Wen et al.), but its method is semantic-signal scaffolding, and **the +30.1% erroneous-chain figure was not located anywhere** | ⛔ **not cited** — the ID is wrong and the number is unverified. Would need a full-text read before use | none — no number of ours is currently tied to it. If the erroneous-chain result holds, it would bear on §4.6's format face (a scaffold that helps without correct content), which is why we record the gap rather than drop it |
| E3 | CasCoD, arXiv:2405.19842 — **causal** distillation | **Name corrected.** CasCoD = "**Cascading Decomposed CoTs Distillation**" (Dai, Li, Zhou & Hu), EMNLP 2024 main (2024.emnlp-main.875), arXiv:2405.19842. It splits q→CoT into q→r (rationale, answer removed) and (q,r)→a. Not "causal" | **accepted with correction, cited** | our distillation face has **no** such decomposition and no soft-label/KL object at all (0 hits; `teacher_reference` read by no trainer) — so it is cited as *the object we did not instantiate*, not as support |

⛔ What this section does **not** claim: that the three papers were read. Two are cited at
abstract level and the third is refused. The paper's §9 must keep that distinction, and
`CLAIMS-EVIDENCE.csv` C94/C95/C138 carry `verified = false` for exactly this reason — `verified`
here means "the claim was checked against the source's own text", and an abstract is not the text.

---

## D. Not found / not retrieved

- No paper located that formalises "a criterion must be fed a known-bad sample before it is granted authority" as a methodological requirement. The practice is standard in software testing; I did not find it stated as an experimental-reporting norm for ML.
- Search for `weak-to-strong distillation evaluation held-out cluster validity` returned **no direct match** for the combination; the nearest items were about clustering validity in unrelated domains and about weak-to-strong theory. Recorded as a negative search result, not as evidence of absence.
- Search for MDE/preregistration returned mostly grey literature (Zenodo preregistration documents, GitHub templates) rather than peer-reviewed methods papers. Not cited.
