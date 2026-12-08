r"""RAG retrieval evaluation for the P1 corpus (hit@1 / recall@3 / MRR) with rerank A/B.

Why this script exists
----------------------
Before P1 the retrieval path had only *design-time* numbers: the D8 report left
``Recall@3`` as "待填写实际评测输出" and the old corpus held 6 sections, too few
to distinguish chunking or reranking quality. This script runs the same corpus
and query set end to end and writes machine-readable numbers:

* corpus  : ``knowledge/corpus_v2/corpus.jsonl`` (132 clause-level chunks)
* queries : ``knowledge/corpus_v2/queries.json``   (27 user-phrased queries)
* output  : ``reports/rag_eval_p1.json`` + a markdown table on stdout

Two embedders are supported and are reported honestly in the output:

* ``bge``   -- the production model (``BAAI/bge-small-zh-v1.5``) via
  sentence-transformers. Requires ``requirements-rag.txt``.
* ``tfidf`` -- a dependency-free character-bigram TF-IDF cosine baseline. It is
  used automatically when the production model is unavailable, and the report
  always states which embedder produced the numbers.

Rerank A/B uses the same two modes: ``bge`` (``BAAI/bge-reranker-base`` cross
encoder) and ``lexical`` (BM25 over character bigrams) as a baseline. The table
shows off vs on, so a rerank gain or regression is visible without hand-waving.

Usage::

    # 依赖按 agent-service/requirements-rag.txt 锁定到 .deps-rag（torch/torchvision 成对安装）
    set PYTHONPATH=%CD%/.deps-rag;%CD%/agent-service
    python scripts/run_rag_eval.py                  # auto embedder + both rerank modes
    python scripts/run_rag_eval.py --embedder tfidf --rerank lexical
    python scripts/run_rag_eval.py --top-k 5 --out reports/rag_eval_bge.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 国内网络 + Windows 权限：把模型缓存固定到仓库内，并默认走 HF 镜像。
# 必须在导入 sentence-transformers / huggingface_hub 之前设置，否则缓存目录已被解析。
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))

# 本地权重优先：scripts/fetch_bge_model.py 把权重落到仓库内，避免受网络与 C 盘权限影响。
LOCAL_MODELS = ROOT / ".cache" / "models"
LOCAL_EMBEDDER = LOCAL_MODELS / "bge-small-zh-v1.5"
LOCAL_RERANKER = LOCAL_MODELS / "bge-reranker-base"

CORPUS = ROOT / "knowledge" / "corpus_v2" / "corpus.jsonl"
QUERIES = ROOT / "knowledge" / "corpus_v2" / "queries.json"
DEFAULT_OUT = ROOT / "reports" / "rag_eval_p1.json"

QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："


# --------------------------------------------------------------------------- #
# data
# --------------------------------------------------------------------------- #
def load_corpus(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            missing = {"chunk_id", "doc_id", "doc_title", "text"} - set(row)
            if missing:
                raise ValueError(f"{path}:{line_no} 缺少字段 {sorted(missing)}")
            if not row["text"].strip():
                raise ValueError(f"{path}:{line_no} 正文为空")
            rows.append(row)
    if not rows:
        raise ValueError(f"{path} 没有可用 chunk")
    if len({r["chunk_id"] for r in rows}) != len(rows):
        raise ValueError("chunk_id 存在重复")
    return rows


def load_queries(path: Path, corpus_ids: set[str]) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["queries"] if isinstance(payload, dict) else payload
    seen = set()
    for item in items:
        if item["query_id"] in seen:
            raise ValueError(f"query_id 重复: {item['query_id']}")
        seen.add(item["query_id"])
        unknown = [g for g in item["gold"] if g not in corpus_ids]
        if unknown:
            raise ValueError(f"{item['query_id']} 的 gold 不在语料中: {unknown}")
    return items


# --------------------------------------------------------------------------- #
# embedders
# --------------------------------------------------------------------------- #
def _bigrams(text: str) -> Counter:
    compact = "".join(text.lower().split())
    grams = [compact[i:i + 2] for i in range(len(compact) - 1)]
    return Counter(grams or [compact])


class TfidfEmbedder:
    """Dependency-free baseline: char-bigram TF-IDF, no external model."""

    name = "tfidf"

    def __init__(self, texts: list[str]) -> None:
        docs = [_bigrams(t) for t in texts]
        df: Counter = Counter()
        for grams in docs:
            for gram in grams:
                df[gram] += 1
        total = len(docs)
        self.idf = {g: math.log((total + 1) / (n + 1)) + 1.0 for g, n in df.items()}
        self.vectors = [self._vector(g) for g in docs]

    def _vector(self, grams: Counter) -> dict[str, float]:
        vec = {g: (1 + math.log(n)) * self.idf.get(g, 1.0) for g, n in grams.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {g: v / norm for g, v in vec.items()}

    def encode_queries(self, texts: list[str]) -> list[dict[str, float]]:
        return [self._vector(_bigrams(t)) for t in texts]


class BgeEmbedder:
    """Production embedder: bge-small-zh-v1.5 with the official query prefix."""

    name = "bge"

    def __init__(self, texts: list[str]) -> None:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        self.model = SentenceTransformer(str(LOCAL_EMBEDDER) if LOCAL_EMBEDDER.exists() else "BAAI/bge-small-zh-v1.5", device="cpu")
        self.matrix = self.model.encode(texts, normalize_embeddings=True, batch_size=16)

    def encode_queries(self, texts: list[str]) -> list:
        return self.model.encode(
            [QUERY_PREFIX + t for t in texts], normalize_embeddings=True, batch_size=16
        )


def cosine_dense(left, right) -> list[float]:
    return [float(sum(a * b for a, b in zip(row, right))) for row in left]


def cosine_sparse(matrix: list[dict[str, float]], query: dict[str, float]) -> list[float]:
    return [sum(v * query.get(g, 0.0) for g, v in row.items()) for row in matrix]


def build_embedder(kind: str, texts: list[str]):
    if kind == "tfidf":
        return TfidfEmbedder(texts)
    if kind == "bge":
        return BgeEmbedder(texts)
    try:
        return BgeEmbedder(texts)
    except Exception as exc:  # noqa: BLE001 - any missing model falls back
        print(f"[warn] bge embedder 不可用（{type(exc).__name__}: {exc}），回退 tfidf", file=sys.stderr)
        embedder = TfidfEmbedder(texts)
        return embedder


# --------------------------------------------------------------------------- #
# rerankers
# --------------------------------------------------------------------------- #
def bm25_scores(query: str, candidates: list[dict], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """BM25 over character bigrams, used as the rerank baseline and fallback."""

    q_grams = _bigrams(query)
    docs = [_bigrams(c["text"]) for c in candidates]
    avg_len = statistics.fmean(sum(d.values()) for d in docs) or 1.0
    df: Counter = Counter()
    for d in docs:
        for g in d:
            df[g] += 1
    n = len(docs)
    scores = []
    for d in docs:
        length = sum(d.values())
        score = 0.0
        for g, qf in q_grams.items():
            tf = d.get(g, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[g] + 0.5) / (df[g] + 0.5))
            score += qf * idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * length / avg_len))
        scores.append(score)
    return scores


class LexicalReranker:
    name = "lexical"

    def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        scores = bm25_scores(query, candidates)
        return [c for _, c in sorted(zip(scores, candidates), key=lambda p: -p[0])]


class BgeReranker:
    name = "bge"

    def __init__(self) -> None:
        from sentence_transformers import CrossEncoder  # noqa: PLC0415

        self.model = CrossEncoder(str(LOCAL_RERANKER) if LOCAL_RERANKER.exists() else "BAAI/bge-reranker-base", device="cpu", max_length=512)

    def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        pairs = [(query, c["text"]) for c in candidates]
        scores = self.model.predict(pairs)
        return [c for _, c in sorted(zip(scores, candidates), key=lambda p: -p[0])]


def build_reranker(kind: str):
    if kind == "off":
        return None
    if kind == "lexical":
        return LexicalReranker()
    if kind == "bge":
        return BgeReranker()
    try:
        return BgeReranker()
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] bge reranker 不可用（{type(exc).__name__}: {exc}），回退 lexical", file=sys.stderr)
        return LexicalReranker()


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def score_query(ranked: list[dict], gold: list[str], recall_at: int) -> dict:
    ids = [c["chunk_id"] for c in ranked]
    hit_at_1 = 1 if ids and ids[0] in gold else 0
    top = ids[:recall_at]
    recall = len({g for g in gold if g in top}) / len(gold)
    mrr = 0.0
    for rank, cid in enumerate(top, 1):
        if cid in gold:
            mrr = 1.0 / rank
            break
    return {"hit_at_1": hit_at_1, "recall_at_k": recall, "mrr": mrr}


def run_mode(corpus, queries, embedder, reranker, top_k: int, rerank_k: int, recall_at: int = 3) -> dict:
    texts = [c["text"] for c in corpus]
    query_texts = [q["query"] for q in queries]
    started = time.perf_counter()
    query_vectors = embedder.encode_queries(query_texts)
    search_started = time.perf_counter()

    per_query = []
    for item, qvec in zip(queries, query_vectors):
        if isinstance(embedder, TfidfEmbedder):
            sims = cosine_sparse(embedder.vectors, qvec)
        else:
            sims = cosine_dense(embedder.matrix, qvec)
        order = sorted(range(len(corpus)), key=lambda i: (-sims[i], corpus[i]["chunk_id"]))
        ranked = [corpus[i] for i in order[:top_k]]
        if reranker is not None:
            pooled = [corpus[i] for i in order[: max(top_k, rerank_k)]]
            reranked = reranker.rerank(item["query"], pooled)
            ranked = reranked[:top_k]
        metrics = score_query(ranked, item["gold"], recall_at)
        per_query.append({
            "query_id": item["query_id"],
            "query": item["query"],
            "gold": item["gold"],
            "top_ids": [c["chunk_id"] for c in ranked],
            **metrics,
        })
    elapsed_ms = (time.perf_counter() - search_started) * 1000
    n = len(per_query)
    return {
        "embedder": embedder.name,
        "rerank": reranker.name if reranker else "off",
        "hit_at_1": sum(p["hit_at_1"] for p in per_query) / n,
        "recall_at_3": sum(p["recall_at_k"] for p in per_query) / n,
        "mrr_at_3": sum(p["mrr"] for p in per_query) / n,
        "median_latency_ms": round(statistics.median([elapsed_ms / n] * 1), 1),
        "total_latency_ms": round(elapsed_ms, 1),
        "per_query": per_query,
        "prepare_ms": round((search_started - started) * 1000, 1),
    }


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P1 RAG 检索评测（hit@1 / recall@3 / MRR）")
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--queries", type=Path, default=QUERIES)
    parser.add_argument("--embedder", choices=("auto", "tfidf", "bge"), default="auto")
    parser.add_argument("--rerank", choices=("auto", "lexical", "bge", "off"), default="auto")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rerank-k", type=int, default=10)
    parser.add_argument("--recall-at", type=int, default=3)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    corpus = load_corpus(args.corpus)
    queries = load_queries(args.queries, {c["chunk_id"] for c in corpus})
    print(f"corpus chunks={len(corpus)} queries={len(queries)} top_k={args.top_k}")

    embedder = build_embedder(args.embedder, [c["text"] for c in corpus])
    runs = []
    modes = ["off"] if args.rerank == "off" else ["off", args.rerank]
    for mode in modes:
        reranker = None if mode == "off" else build_reranker(mode)
        result = run_mode(corpus, queries, embedder, reranker, args.top_k, args.rerank_k, args.recall_at)
        runs.append(result)
        print(
            f"[{result['embedder']}/rerank={result['rerank']}] "
            f"hit@1={result['hit_at_1']:.3f} "
            f"recall@{args.recall_at}={result['recall_at_3']:.3f} "
            f"mrr@{args.recall_at}={result['mrr_at_3']:.3f}"
        )

    baseline = runs[0]
    for result in runs[1:]:
        result["delta"] = {
            "hit_at_1": round(result["hit_at_1"] - baseline["hit_at_1"], 4),
            "recall_at_3": round(result["recall_at_3"] - baseline["recall_at_3"], 4),
            "mrr_at_3": round(result["mrr_at_3"] - baseline["mrr_at_3"], 4),
        }

    worst = sorted(baseline["per_query"], key=lambda p: (p["hit_at_1"], p["mrr"]))[:3]
    payload = {
        "corpus_chunks": len(corpus),
        "queries": len(queries),
        "top_k": args.top_k,
        "rerank_k": args.rerank_k,
        "runs": runs,
        "baseline_worst_queries": [{k: w[k] for k in ("query_id", "query", "top_ids", "hit_at_1", "mrr")} for w in worst],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"report={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
