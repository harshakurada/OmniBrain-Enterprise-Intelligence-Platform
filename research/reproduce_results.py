"""
Recomputes the empirical numbers in research/MATHEMATICAL_FOUNDATIONS.md from
an OmniBrain installation's own data: the SQLite database (omnibrain.db) and
the local FAISS index (storage/faiss_index/). No OpenAI calls are made, and
only aggregate statistics are printed -- never document content.

Run from the repository root, after uploading documents:
    python research/reproduce_results.py

The FAISS file is read directly (IndexFlatIP = small header + raw float32
vectors), so the `faiss` package itself is not required.
"""

from __future__ import annotations

import pickle
import sqlite3
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "omnibrain.db"
INDEX_PATH = ROOT / "storage" / "faiss_index" / "index.faiss"
META_PATH = ROOT / "storage" / "faiss_index" / "metadata.pkl"
CHUNK_SIZE = 500


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def load_flat_index(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    if raw[:4] != b"IxFI":
        raise SystemExit(f"{path} is not a FAISS IndexFlatIP file")
    dim = struct.unpack("<i", raw[4:8])[0]
    ntotal = struct.unpack("<q", raw[8:16])[0]
    return np.frombuffer(raw[-ntotal * dim * 4:], dtype="<f4").reshape(ntotal, dim)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")

    # --- §2.4 chunk statistics ---
    section("§2.4 Chunks")
    con = sqlite3.connect(DB_PATH)
    rows = con.execute("SELECT chunk_type, length(content) FROM document_chunks").fetchall()
    lengths = np.array([r[1] or 0 for r in rows])
    print("chunks:", len(rows), dict(Counter(r[0] for r in rows)))
    print(f"length mean={lengths.mean():.1f} median={np.median(lengths):.0f} max={lengths.max()} "
          f"share<= {CHUNK_SIZE}: {(lengths <= CHUNK_SIZE).mean():.3f}")
    print("chunk types over size limit:", dict(Counter(r[0] for r in rows if (r[1] or 0) > CHUNK_SIZE)))
    print("documents by status:", con.execute("SELECT status, count(*) FROM documents GROUP BY status").fetchall())
    print("C(n) for n=2000:", int(np.ceil((2000 - 50) / 450)), " overlap overhead s/(s-o) =", round(500 / 450, 3))

    # --- §3-5 embedding geometry ---
    section("§3-5 Embeddings")
    X = load_flat_index(INDEX_PATH)
    payloads = pickle.load(open(META_PATH, "rb"))["payloads"]
    n, d = X.shape
    norms = np.linalg.norm(X, axis=1)
    print(f"N={n} d={d} norms in [{norms.min():.4f}, {norms.max():.4f}] "
          f"index size={INDEX_PATH.stat().st_size / 1e6:.2f} MB")
    print("indexed chunk types:", dict(Counter(p.get("chunk_type", "text") for p in payloads)),
          " distinct documents:", len({p.get("document_id") for p in payloads}))

    S = X @ X.T
    off = S[np.triu_indices(n, 1)]
    mu_norm = np.linalg.norm(X.mean(axis=0))
    predicted = (n * mu_norm ** 2 - 1) / (n - 1)
    print(f"mean pairwise cos={off.mean():.4f} (std {off.std():.3f}); "
          f"identity (N|mu|^2-1)/(N-1) = {predicted:.4f}  [|mu|={mu_norm:.3f}]")
    print("pairwise cos p5/p50/p95:", np.percentile(off, [5, 50, 95]).round(3), " min:", round(float(off.min()), 3))
    print(f"random-direction baseline std 1/sqrt(d) = {1 / np.sqrt(d):.3f}")

    np.fill_diagonal(S, -1.0)
    nn = S.max(axis=1)
    print(f"nearest-neighbour cos mean={nn.mean():.3f}; near-duplicates (cos>0.999): {(nn > 0.999).sum()} "
          f"({(nn > 0.999).mean():.0%})")

    ev = np.linalg.svd(X - X.mean(axis=0), compute_uv=False) ** 2
    cum = np.cumsum(ev / ev.sum())
    print("principal components for 50/90/99% variance:", [int(np.searchsorted(cum, t) + 1) for t in (0.5, 0.9, 0.99)])

    # --- §10.3 implied confidence (chunk-as-query proxy) ---
    section("§10.3 Confidence proxy")
    S_nodup = np.where(S > 0.999, -1.0, S)
    top5 = np.sort(S_nodup, axis=1)[:, -5:]
    s_bar = top5.mean(axis=1)
    conf = np.minimum(1.0, 0.4 * min(1.0, 5 / 3) + 0.6 * np.maximum(0.0, s_bar))
    print(f"top-5 mean similarity={s_bar.mean():.3f} (top-1 {top5[:, -1].mean():.3f})")
    print(f"implied confidence min/mean/max = {conf.min():.3f} / {conf.mean():.3f} / {conf.max():.3f}")
    print(f"confidence floor at baseline cos {off.mean():.2f}: {0.4 + 0.6 * off.mean():.3f}")

    # --- §8, §12 constants ---
    section("§8, §12 Constants")
    print(f"temperature 0.2: 1-logit gap -> {np.exp(1 / 0.2):.0f}x less likely (vs {np.e:.1f}x at T=1)")
    waits = [min(10, max(1, 2 ** (a - 1))) for a in (1, 2)]
    print(f"backoff waits={waits} s, worst-case added delay={sum(waits)} s, P(fail | p=0.1)={0.1 ** 3:.3f}")


if __name__ == "__main__":
    main()
