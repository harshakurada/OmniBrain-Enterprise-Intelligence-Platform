# OmniBrain: Mathematical Foundations and Mechanisms

This document gives the mathematics behind each stage of OmniBrain: document chunking, embedding, vector retrieval, multi-agent routing, answer generation, guardrails, confidence scoring and observability. Each section first says what the code does, with a pointer to the file, then derives the theory behind it.

**Where the numbers come from.** The empirical figures were measured on the local OmniBrain installation: 20 uploaded documents, 272 stored chunks and a FAISS index of 267 vectors. Only aggregate statistics are reported, never document content. The script [`reproduce_results.py`](reproduce_results.py) recomputes them from any OmniBrain database and index, without calling the OpenAI API. Settings are quoted from `backend/app/config/settings.py`.

---

## Contents

1. [System overview and notation](#1-system-overview-and-notation)
2. [Recursive chunking with overlap](#2-recursive-chunking-with-overlap)
3. [Embeddings and the geometry of meaning](#3-embeddings-and-the-geometry-of-meaning)
4. [Vector retrieval: cosine similarity and exact k-NN](#4-vector-retrieval-cosine-similarity-and-exact-k-nn)
5. [Anisotropy: why similarity scores are relative](#5-anisotropy-why-similarity-scores-are-relative)
6. [Multi-agent routing as a decision function](#6-multi-agent-routing-as-a-decision-function)
7. [Orchestration graph and latency](#7-orchestration-graph-and-latency)
8. [Retrieval-augmented generation](#8-retrieval-augmented-generation)
9. [Input guardrails](#9-input-guardrails)
10. [Output guardrail: the confidence score](#10-output-guardrail-the-confidence-score)
11. [Text-to-SQL safety](#11-text-to-sql-safety)
12. [Reliability: exponential backoff](#12-reliability-exponential-backoff)
13. [Observability statistics](#13-observability-statistics)
14. [Measuring search-time reduction](#14-measuring-search-time-reduction)
15. [Threats to validity](#15-threats-to-validity)
16. [References](#16-references)

---

## 1. System overview and notation

```mermaid
flowchart LR
    A[PDF] --> B[Parse pages, tables, images]
    B --> C[Recursive chunking]
    C --> D["Embedding e(x) ∈ ℝ¹⁵³⁶"]
    D --> E[(Vector index)]
    Q[User question] --> G1[Input guardrail]
    G1 --> S[Supervisor routing]
    S --> R[Retrieval / Vision / SQL agents]
    E --> R
    R --> Y[Synthesizer LLM]
    Y --> G2[Output guardrail + confidence]
```

| Symbol | Meaning |
|---|---|
| $s$ | chunk size in characters ($s = 500$) |
| $o$ | chunk overlap in characters ($o = 50$) |
| $d$ | embedding dimension ($d = 1536$, `text-embedding-3-small`) |
| $N$ | number of vectors in the index |
| $\mathbf{x}_i \in \mathbb{R}^d$ | embedding of chunk $i$ |
| $\mathbf{q} \in \mathbb{R}^d$ | embedding of the user query |
| $k$ | number of results retrieved ($k = 5$ by default) |
| $\cos(\mathbf{a},\mathbf{b})$ | cosine similarity |
| $\bar s$ | mean similarity of the cited chunks |
| $n_c$ | number of citations |

---

## 2. Recursive chunking with overlap

*Code:* `backend/app/services/chunking_service.py`.

### 2.1 The algorithm

Chunking works in two tiers:

1. **Hard boundaries.** Text is split on blank lines (`\n\n`), and on heading-style lines matching `^[^a-z\n]{2,40}$`. Sections are never merged across these boundaries.
2. **Soft recursion.** A section longer than $s$ is split recursively over an ordered list of separators, from coarse to fine: newline, `|`, `•`, sentence end, space, and finally single characters. The pieces are then merged greedily back up to $s$ characters, carrying $o$ characters of overlap from one chunk into the next.

The recursion is defined by

```math
\text{split}(t, [\sigma_1,\dots,\sigma_m]) =
\begin{cases}
[t] & |t| \le s\\
\text{slice}_s(t) & m = 0\\
\bigcup_{p \in t/\sigma_1} \Big( [p] \text{ if } |p|\le s \text{ else } \text{split}(p, [\sigma_2,\dots,\sigma_m]) \Big) & \text{otherwise}
\end{cases}
```

The base case slices the text into fixed windows of $s$ characters, which bounds the recursion depth by the number of separators. The algorithm therefore always terminates, and every piece it returns has length at most $s$.

### 2.2 How many chunks?

Consider a long section of length $n > s$, merged as a sliding window with stride $s - o$. The number of chunks is

```math
C(n) = \left\lceil \frac{n - o}{s - o} \right\rceil = \left\lceil \frac{n - 50}{450} \right\rceil .
```

The storage overhead from overlap is the ratio of characters stored to characters in the source:

```math
\frac{\text{stored characters}}{n} \;\to\; \frac{s}{s-o} = \frac{500}{450} \approx 1.11 \quad (n \to \infty).
```

So overlap costs about 11% extra embeddings and storage.

### 2.3 Why overlap: a containment guarantee

**Claim.** With a stride of $s - o$, every contiguous span of at most $o$ characters lies entirely inside at least one chunk.

**Proof.** Chunk $j$ covers the interval $[\,j(s-o),\; j(s-o)+s\,)$. Take a span $[a, a+\ell)$ with $\ell \le o$, and let $j = \lfloor a/(s-o) \rfloor$. Then $a \ge j(s-o)$, and

```math
a + \ell < (j+1)(s-o) + o = j(s-o) + s .
```

The span is therefore inside chunk $j$. $\blacksquare$

In words: any fact up to 50 characters long, such as a name, a date or a figure, is never cut in half by a chunk boundary. (The code drops a leading partial word from each overlap, so in practice the guarantee holds for whole words up to slightly fewer than 50 characters.)

### 2.4 Measured chunk statistics

| Statistic | Value |
|---|---|
| chunks stored | 272 (251 text, 13 image captions, 8 tables) |
| mean / median length | 270.5 / 234 characters |
| share with length ≤ 500 | 98.2% |
| maximum length | 1811 characters |

The median of 234 characters is well below $s = 500$. This shows that the hard section boundaries, not the size limit, decide most chunk lengths. The 5 chunks longer than 500 characters are all tables. These come from the Vision agent's table extraction and are not size-limited by the chunker.

---

## 3. Embeddings and the geometry of meaning

*Code:* `backend/app/services/embedding_service.py`.

Each chunk $t_i$ is mapped by a learned function $e: \text{text} \to \mathbb{R}^{1536}$, here OpenAI's `text-embedding-3-small`. The model is trained contrastively, so that texts with related meaning point in similar directions. A standard contrastive objective (InfoNCE) for a matching pair $(a, b^+)$ with negatives $b^-_j$ is

```math
\mathcal{L} = -\log \frac{\exp(\cos(e(a), e(b^+))/\tau)}{\exp(\cos(e(a), e(b^+))/\tau) + \sum_j \exp(\cos(e(a), e(b^-_j))/\tau)} .
```

Minimising this loss raises the similarity of matching pairs and lowers it for non-matching ones. This is why cosine similarity can serve as a measure of relevance.

All 267 stored vectors have norm exactly 1.000, so the provider already returns unit-normalised embeddings.

Embedding calls are sent in batches of $B = 64$ texts. A document with $n$ chunks therefore needs $\lceil n/64 \rceil$ API calls.

---

## 4. Vector retrieval: cosine similarity and exact k-NN

*Code:* `backend/app/services/vector_store_service.py`, `search_service.py`.

### 4.1 Cosine similarity equals inner product on unit vectors

```math
\cos(\mathbf{q}, \mathbf{x}) = \frac{\mathbf{q}^\top \mathbf{x}}{\lVert\mathbf{q}\rVert\,\lVert\mathbf{x}\rVert} .
```

The FAISS backend normalises each vector, $\hat{\mathbf{x}} = \mathbf{x}/\lVert\mathbf{x}\rVert$, and then uses an inner-product index (`IndexFlatIP`). Since $\lVert\hat{\mathbf{q}}\rVert = \lVert\hat{\mathbf{x}}\rVert = 1$:

```math
\hat{\mathbf{q}}^\top \hat{\mathbf{x}} = \cos(\mathbf{q}, \mathbf{x}) .
```

The Qdrant backend uses `Distance.COSINE` directly. **The two backends therefore return identical rankings.** This is why the system can fall back from Qdrant to FAISS without changing behaviour.

### 4.2 Equivalence with Euclidean nearest neighbours

For unit vectors,

```math
\lVert \hat{\mathbf{q}} - \hat{\mathbf{x}} \rVert^2 = \lVert\hat{\mathbf{q}}\rVert^2 + \lVert\hat{\mathbf{x}}\rVert^2 - 2\,\hat{\mathbf{q}}^\top\hat{\mathbf{x}} = 2 - 2\cos(\mathbf{q},\mathbf{x}) .
```

Euclidean distance is a strictly decreasing function of cosine similarity. Maximum cosine similarity and minimum Euclidean distance therefore select the same neighbours.

### 4.3 Top-k retrieval

```math
\text{TopK}(\mathbf{q}) = \underset{S \subseteq \{1..N\},\ |S| = k}{\arg\max} \sum_{i \in S} \cos(\mathbf{q}, \mathbf{x}_i) .
```

`IndexFlatIP` is **exact** (brute-force) search. It computes all $N$ inner products, which costs $O(Nd)$ time; for $N = 267$ and $d = 1536$ that is about $4.1 \times 10^5$ multiply-adds per query. Memory is $4Nd$ bytes, i.e. 6 KB per vector (1.64 MB on disk for 267 vectors). Exact search has recall 1 with respect to the similarity function, so no approximation error enters at this stage.

**Filtering.** FAISS has no metadata filter. When a document ID or chunk type is given, the code fetches all $N$ candidates and filters them afterwards, so the result is still the exact filtered top-$k$, at a cost of $O(Nd + N\log N)$.

### 4.4 Deduplication

*Code:* `synthesizer_agent.py::_deduplicate`. Results from different agents are merged, and duplicates are removed by the key $(\text{document\_id}, \text{page}, \text{chunk\_index})$. A hash set is used, so this runs in $O(n)$ time and keeps the first (highest-ranked) occurrence of each chunk.

---

## 5. Anisotropy: why similarity scores are relative

If embeddings pointed in uniformly random directions in $\mathbb{R}^{1536}$, the cosine between two of them would have mean 0 and standard deviation $1/\sqrt{d} \approx 0.026$. The measured values are very different.

### 5.1 An exact identity

Let $\boldsymbol\mu = \frac1N\sum_i \hat{\mathbf{x}}_i$ be the mean unit vector. Then

```math
\lVert\boldsymbol\mu\rVert^2 = \frac{1}{N^2}\sum_{i}\sum_{j}\hat{\mathbf{x}}_i^\top\hat{\mathbf{x}}_j = \frac{1}{N^2}\Big(N + \sum_{i\ne j}\cos_{ij}\Big)
```

```math
\Longrightarrow\quad \overline{\cos}_{\,i\neq j} = \frac{N\lVert\boldsymbol\mu\rVert^2 - 1}{N-1} .
```

**Check against the data.** The measured $\lVert\boldsymbol\mu\rVert = 0.546$ with $N = 267$ predicts $(267 \times 0.2981 - 1)/266 = 0.2955$. The directly measured mean pairwise cosine is **0.2955**, an exact match.

### 5.2 What this means

| Measured on 267 stored vectors | Value |
|---|---|
| mean pairwise cosine | 0.296 (σ = 0.149) |
| 5th / 50th / 95th percentile | 0.094 / 0.276 / 0.561 |
| minimum pairwise cosine | −0.012 |
| mean nearest-neighbour cosine | 0.842 |
| principal components for 90% of variance | 82 of 1536 |

The embeddings occupy a narrow cone, known as **anisotropy** (Ethayarajh, 2019). Even unrelated chunks score about 0.3. Two consequences follow:

1. A raw score such as 0.45 has no fixed meaning. It must be read relative to this baseline: a score is informative only to the extent it rises above about 0.30.
2. Any confidence formula that uses raw scores (§10) is compressed into the upper part of its range.

Mean-centring the vectors ($\mathbf{x}_i - \boldsymbol\mu$) before indexing would remove the shared component. It is a possible improvement, not something the system currently does.

**Duplicates.** 81 of the 267 vectors have a near-identical twin (cosine > 0.999), caused by repeated uploads of the same files and by repeated text such as headers. Duplicates use up top-$k$ slots without adding information. Deduplication by key (§4.4) does not catch them, because their document IDs differ.

---

## 6. Multi-agent routing as a decision function

*Code:* `backend/app/agents/supervisor_agent.py`.

The Supervisor maps a query $q$ to a set of agents, $A(q) \subseteq \{\text{retrieval}, \text{vision}, \text{sql}\}$.

**Primary path.** An LLM classifier returns a structured `RouteDecision` (intent, agents, reasoning).

**Fallback path.** A deterministic keyword classifier is used if the LLM is unavailable. Let $W(q)$ be the set of words in $q$, matched on word boundaries, and let $K_{\text{sql}}$ and $K_{\text{vis}}$ be the keyword sets. Then

```math
A(q) = \{\text{retrieval}\} \;\cup\; \{\text{sql} : W(q)\cap K_{\text{sql}} \neq \varnothing\} \;\cup\; \{\text{vision} : W(q)\cap K_{\text{vis}} \neq \varnothing\}.
```

| Property | Statement |
|---|---|
| Codomain size | $\lvert\{A(q)\}\rvert = 4$: retrieval is always included, and sql and vision are each optional |
| Monotone | adding words to $q$ never removes an agent: $q \subseteq q' \Rightarrow A(q) \subseteq A(q')$ |
| Total | every query, including an empty one, gets at least retrieval, so there is always an answer path |
| Cost | $O(\lvert q\rvert \cdot (\lvert K_{\text{sql}}\rvert + \lvert K_{\text{vis}}\rvert))$ for regex scanning, with no network calls |

The intent label is `combined` if $\lvert A(q)\rvert > 1$, and `retrieval` otherwise.

---

## 7. Orchestration graph and latency

*Code:* `backend/app/agents/graph.py`.

The LangGraph workflow is a **directed acyclic graph** (DAG) of nodes:

```math
\text{guard}_{in} \to \text{supervisor} \to \{\text{retrieval} \parallel \text{vision} \parallel \text{sql}\} \to \text{synthesizer} \to \text{guard}_{out}
```

A blocked input skips directly from $\text{guard}_{in}$ to $\text{guard}_{out}$. Because the graph is acyclic, a run visits each node at most once, so every run terminates in at most 7 node executions.

### 7.1 End-to-end latency: the critical path

The selected agents run **in parallel** (fan-out), and the synthesizer waits for all of them (fan-in). The wall-clock latency is the length of the longest path through the DAG:

```math
T_{\text{wall}} = T_{g_{in}} + T_{\text{sup}} + \max_{a \in A(q)} T_a + T_{\text{syn}} + T_{g_{out}} .
```

The parallelism saves

```math
\Delta T = \sum_{a\in A(q)} T_a - \max_{a\in A(q)} T_a \;\ge\; 0,
```

and this saving is zero only when a single agent is selected.

**Note on the reported total.** `EvaluationService` sets `total_duration_ms` $= \sum_{\text{nodes}} T$, the *sum* of all node durations. For a multi-agent run, this overstates the wall-clock time by exactly $\Delta T$. For a paper, report $T_{\text{wall}}$ (from the request trace) and $\sum T$ (compute cost) separately.

### 7.2 Fault tolerance

Each node catches its own errors and writes them to `errors` and `execution_trace`. Every path through the DAG reaches the END node, so every request returns a response, in the worst case a degraded one. Formally, the system's *answer-returned* probability is 1. Its *answer-correct* probability depends on which nodes succeeded.

---

## 8. Retrieval-augmented generation

*Code:* `backend/app/agents/synthesizer_agent.py`.

### 8.1 The RAG formulation

Retrieval-augmented generation (Lewis et al., 2020) models an answer $y$ given a query $q$ by marginalising over retrieved passages $z$:

```math
p(y \mid q) \approx \sum_{z \in \text{TopK}(q)} p_\eta(z \mid q)\; p_\theta(y \mid q, z).
```

OmniBrain uses the common **concatenation** variant instead. All $k$ passages are put into one prompt, each labelled with `[filename p.N]`, and the model conditions on all of them at once:

```math
y \sim p_\theta\big(y \mid q,\, z_1 \oplus z_2 \oplus \dots \oplus z_k\big).
```

The page labels are what allow the model to cite its sources.

### 8.2 Decoding temperature

The language model produces scores (logits) $\ell_v$ for each possible next token $v$, and samples from the softmax with temperature $T$:

```math
p(v) = \frac{\exp(\ell_v / T)}{\sum_{u}\exp(\ell_u / T)} .
```

As $T \to 0$ this concentrates on the single most likely token (greedy decoding). The synthesizer uses $T = 0.2$, which divides every logit gap by 0.2. A token that is 1 logit behind the best one becomes $e^{5} \approx 148$ times less likely, instead of $e \approx 2.7$ times. The result is near-deterministic, factual output suited to grounded answering.

### 8.3 Extractive fallback

If generation fails, the system returns the top-ranked chunk verbatim, $z_{(1)} = \arg\max_i \cos(\mathbf{q}, \mathbf{x}_i)$. That answer is grounded by construction.

---

## 9. Input guardrails

*Code:* `backend/app/guardrails/input_guardrail.py`.

Each rule is a regular expression, so it defines a **regular language** $\mathcal{L}_r$, and matching is done with a finite automaton. The input check is a pure function of the query $q$:

```math
F(q) = \{ (c, r) : r \in R_c,\; q \in \Sigma^*\mathcal{L}_r\Sigma^* \} \;\cup\; \{(\text{too\_long}) : |q| > 4000\},
```

where $R_c$ is the set of rules in category $c \in \{\text{injection}, \text{jailbreak}, \text{unsafe}\}$. The decision is

```math
\text{passed}(q) = \neg\,\exists (c, r) \in F(q) : c \in H, \qquad H = \{\text{injection}, \text{jailbreak}, \text{unsafe}\},
```

```math
\text{risk}(q) = \begin{cases}\text{high} & \exists\, c \in H \\ \text{medium} & F(q) \ne \varnothing \text{ (length only)}\\ \text{none} & F(q) = \varnothing\end{cases}
```

The check is deterministic and runs in about $O(|R|\cdot|q|)$ time, with no network calls. Because it runs *before* any LLM call, a blocked query costs nothing in API usage.

**Error trade-off.** Pattern rules have high precision for known attack phrasings, but limited recall: paraphrases outside $\bigcup_r \mathcal{L}_r$ get through. In detection terms they trade false negatives for zero false positives on ordinary questions. That precision and recall have not yet been measured (§15).

---

## 10. Output guardrail: the confidence score

*Code:* `backend/app/guardrails/output_guardrail.py`.

### 10.1 Definition

Given the answer text and the citations behind it, with mean similarity $\bar s$ over $n_c$ citations:

```math
c = \begin{cases}
1.0 & \text{answer is a recognised refusal ("couldn't find grounded information" ...)}\\
0.0 & \text{answer is empty}\\
0.2 & n_c = 0 \text{ (possible hallucination)}\\
\min\!\Big(1,\; 0.4\cdot\min\!\big(1, \tfrac{n_c}{3}\big) + 0.6\cdot\max(0, \bar s)\Big) & \text{otherwise}
\end{cases}
```

### 10.2 Properties

- **Convex combination.** The weights sum to 1 ($0.4 + 0.6$) and both factors lie in $[0,1]$, so $c \in [0,1]$. The outer $\min$ only matters for SQL citations, which carry $s = 1.0$.
- **Monotone.** $\partial c/\partial \bar s = 0.6 > 0$, and $c$ is non-decreasing in $n_c$.
- **Saturation.** The citation-count term is at its maximum for $n_c \ge 3$. With the default $k = 5$, the count term is always 0.4, and $c = 0.4 + 0.6\,\bar s$ depends only on similarity.
- **Refusal handling.** A correct refusal scores 1.0. This rewards the system for declining to answer rather than inventing an answer.

### 10.3 Effect of anisotropy

Because of the similarity floor of about 0.30 (§5), $\bar s$ rarely falls below 0.3. For $n_c \ge 3$ this gives

```math
c \;\ge\; 0.4 + 0.6 \times 0.30 = 0.58 \quad\text{even for weakly related citations}.
```

Using each stored chunk as a query against the rest of the index, with exact duplicates excluded, the mean top-5 similarity is 0.685. The implied confidence ranges from 0.55 to 0.97, with mean 0.81. Real user queries are shorter than chunks and will score lower, so treat this only as an upper reference.

A calibrated alternative would rescale similarity against the baseline before blending:

```math
\tilde s = \frac{\bar s - \overline{\cos}}{1 - \overline{\cos}}, \qquad \overline{\cos} \approx 0.30 .
```

### 10.4 Citation coverage

`citation_coverage` $= \mathbb{1}[n_c > 0 \lor \text{grounded}]$, a binary indicator. Averaged over runs, it estimates the share of answers that are either cited or correct refusals.

---

## 11. Text-to-SQL safety

*Code:* `backend/app/services/sql_database_service.py::validate_readonly_sql`.

A generated statement $\sigma$ is executed only if all of these hold:

```math
\text{exec}(\sigma) \iff \underbrace{|\text{stmts}(\sigma)| = 1}_{\text{single statement}} \;\land\; \underbrace{\text{first}(\sigma) \in \{\texttt{SELECT}, \texttt{WITH}\}}_{\text{read-only form}} \;\land\; \underbrace{\text{tokens}(\sigma) \cap K_{\text{forbidden}} = \varnothing}_{\text{no write keywords}}
```

Here $\text{first}(\sigma)$ is the first keyword of the statement. If the statement has no `LIMIT`, a `LIMIT 200` clause is appended, so in that case $|\text{rows}| \le 200$.

The checks are conjunctive, so an attacker must satisfy every one of them at once. Combined with the single-statement rule, this blocks stacked-query injection such as `SELECT 1; DROP TABLE ...`. A second, independent layer sits underneath: the database connection itself is opened with `PRAGMA query_only`. A write therefore has to get past both layers, so the probability of an unsafe write is at most the product of the two layers' individual failure probabilities.

**Gap in the row cap.** The cap applies only when the generated SQL has no `LIMIT` of its own. A statement ending in `LIMIT 100000` passes unchanged, and all of its rows are fetched. The bound $|\text{rows}| \le 200$ therefore holds only for statements without a `LIMIT`. To make it hold always, cap the fetch instead: `fetchmany(200)`, or wrap the statement as `SELECT * FROM (σ) LIMIT 200`.

---

## 12. Reliability: exponential backoff

*Code:* `embedding_service.py`, using `tenacity` with `wait_exponential(multiplier=1, min=1, max=10)` and `stop_after_attempt(3)`.

After failed attempt $a$, the wait before retrying is

```math
w_a = \min\!\big(10,\; \max(1,\; 2^{\,a-1})\big)\ \text{seconds} \;\Rightarrow\; w_1 = 1\text{ s},\; w_2 = 2\text{ s}.
```

The worst-case added delay is $\sum w = 3$ s before the call finally fails. If each attempt fails independently with probability $p$ (for example because of a transient rate limit), the probability that a call ultimately fails is $p^3$. For $p = 0.1$ that is 0.001. Only transient errors are retried (rate limits, timeouts, connection errors). Permanent errors fail immediately, because retrying them cannot succeed.

---

## 13. Observability statistics

*Code:* `backend/app/observability/metrics_service.py`. Records are kept in fixed-size ring buffers (`deque(maxlen=H)`): memory is $O(H)$ and the oldest record is dropped first.

| Metric | Formula |
|---|---|
| Mean latency | $\bar T = \frac1n\sum_i T_i$ |
| p95 latency | $T_{(m)}$ with $m = \max(0, \lfloor 0.95\,n \rfloor - 1)$ in 0-based sorted order |
| Error rate | $\frac{1}{n}\sum_i \mathbb{1}[\text{status}_i \ge 400]$ |
| Agent success rate | $\frac{\#\text{successes}}{\#\text{invocations}}$ per agent |

**Note on the p95 formula.** The standard nearest-rank 95th percentile is the value at 0-based index $\lceil 0.95\,n\rceil - 1$. The implementation's $\lfloor 0.95\,n\rfloor - 1$ agrees when $0.95n$ is an integer (e.g. $n = 20$). Otherwise it picks one rank lower: for $n = 10$ it returns the 9th value instead of the 10th, which slightly underestimates tail latency on small samples.

---

## 14. Measuring search-time reduction

*Script:* `scripts/benchmark_search.py` (in progress; **not yet run**, so no result is claimed here).

For questions $j = 1..m$, with manual search time $t^{\text{man}}_j$ and OmniBrain response time $t^{\text{auto}}_j$:

```math
R_j = 1 - \frac{t^{\text{auto}}_j}{t^{\text{man}}_j}, \qquad
\bar R = \frac1m\sum_j R_j, \qquad
R_{\text{agg}} = 1 - \frac{\sum_j t^{\text{auto}}_j}{\sum_j t^{\text{man}}_j}.
```

$\bar R$ weights each question equally. $R_{\text{agg}}$ weights questions by how long they took to search manually, and it is the more robust figure to report. With $m$ questions, report a confidence interval, e.g. $\bar R \pm t_{0.975,\,m-1}\, s_R/\sqrt{m}$.

---

## 15. Threats to validity

1. **No retrieval accuracy benchmark yet.** Recall@k and MRR have not been measured on a labelled question set. The similarity statistics in §5 describe the geometry of the index, not answer correctness.
2. **Heuristic confidence.** The weights 0.4 and 0.6 and the saturation point $n_c = 3$ are design choices, not fitted to data, and the score is not calibrated (§10.3).
3. **Anisotropic scores** make absolute similarity values hard to interpret (§5).
4. **Duplicate vectors.** 30% of the indexed vectors have a near-identical twin (§5.2), which wastes top-$k$ slots.
5. **Guardrail recall.** Pattern-based detection misses paraphrased attacks. Precision and recall should be measured on a public prompt-injection dataset.
6. **Summed duration.** The evaluation's total duration is the sum of node times, not wall-clock time (§7.1).
7. **Row cap.** The SQL row cap can be bypassed by an explicit `LIMIT` in the generated query (§11).
8. **Small corpus.** The measurements come from 20 uploaded documents (77 pages, 13 of them in the vector index), and may not carry over to large enterprise corpora.

---

## 16. References

1. Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *NeurIPS 33*.
2. Karpukhin, V., Oğuz, B., Min, S., et al. (2020). Dense passage retrieval for open-domain question answering. *EMNLP*.
3. Oord, A. van den, Li, Y., & Vinyals, O. (2018). Representation learning with contrastive predictive coding. *arXiv:1807.03748*.
4. Johnson, J., Douze, M., & Jégou, H. (2019). Billion-scale similarity search with GPUs. *IEEE Trans. Big Data* (FAISS).
5. Ethayarajh, K. (2019). How contextual are contextualized word representations? *EMNLP*.
6. Mu, J., & Viswanath, P. (2018). All-but-the-top: Simple and effective postprocessing for word representations. *ICLR*.
7. Hinton, G., Vinyals, O., & Dean, J. (2015). Distilling the knowledge in a neural network. *arXiv:1503.02531* (softmax temperature).
8. Greshake, K., Abdelnabi, S., Mishra, S., et al. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. *AISec*.
9. Hopcroft, J. E., Motwani, R., & Ullman, J. D. (2006). *Introduction to Automata Theory, Languages, and Computation* (3rd ed.). Pearson.
10. Manning, C. D., Raghavan, P., & Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University Press.
