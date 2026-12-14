# Research: Mathematical Foundations

This folder holds the theory and derivations behind OmniBrain, prepared as supporting material for a research paper.

| File | Contents |
|---|---|
| [`MATHEMATICAL_FOUNDATIONS.md`](MATHEMATICAL_FOUNDATIONS.md) | Derivations for every stage: recursive chunking with an overlap containment proof, embeddings and contrastive training, cosine and exact k-NN retrieval, the anisotropy identity, multi-agent routing, DAG latency, RAG and temperature decoding, guardrails, the confidence score, Text-to-SQL safety, backoff and observability statistics, plus threats to validity |
| [`reproduce_results.py`](reproduce_results.py) | Recomputes every empirical number from the local `omnibrain.db` and FAISS index. It makes no API calls and prints aggregates only |

Run from the repository root after uploading some documents:

```bash
python research/reproduce_results.py
```
