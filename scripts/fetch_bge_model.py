"""Resumable model downloader for the BGE evaluation stack.

Why: the corporate proxy drops long-lived connections around ~900 MB, so
``huggingface_hub`` aborts mid-file with ``ChunkedEncodingError`` and leaves a
truncated ``model.safetensors`` behind. This script downloads with HTTP Range
requests and appends to a partial file, so a broken connection only costs the
current chunk instead of the whole file.

Usage::

    python scripts/fetch_bge_model.py --repo BAAI/bge-reranker-base --out .cache/models/bge-reranker-base
    python scripts/fetch_bge_model.py --repo BAAI/bge-small-zh-v1.5 --out .cache/models/bge-small-zh-v1.5

It fetches only the files sentence-transformers needs (config/tokenizer/weights),
writes plain files (no hub cache layout), and verifies the final byte count
against the server's Content-Length before reporting success.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

FILES = [
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "sentencepiece.bpe.model",
    "modules.json",
    "sentence_bert_config.json",
    "1_Pooling/config.json",
]

ENDPOINT = os.environ.get("HF_ENDPOINT", "https://huggingface.co").rstrip("/")


def remote_size(url: str) -> int:
    request = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(request, timeout=30) as response:
        return int(response.headers.get("Content-Length", "0"))


def fetch(url: str, target: Path, attempts: int = 8) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    total = remote_size(url)
    if total <= 0:
        raise RuntimeError(f"HEAD 未返回 Content-Length: {url}")
    if target.exists() and target.stat().st_size == total:
        print(f"  skip (已完整 {total} B) {target.name}")
        return
    for attempt in range(1, attempts + 1):
        have = target.stat().st_size if target.exists() else 0
        if have >= total:
            break
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=60) as response:
                mode = "ab" if have else "wb"
                with target.open(mode) as handle:
                    while True:
                        chunk = response.read(1024 * 512)
                        if not chunk:
                            break
                        handle.write(chunk)
                        have += len(chunk)
                        if have % (20 * 1024 * 1024) < 1024 * 512:
                            print(f"  {target.name}: {have / 1048576:.0f}/{total / 1048576:.0f} MB", flush=True)
        except Exception as exc:  # noqa: BLE001 - any network error retries with resume
            print(f"  连接中断（第 {attempt} 次）：{type(exc).__name__}，已下载 {have}/{total} B", flush=True)
            time.sleep(min(2 * attempt, 10))
    size = target.stat().st_size if target.exists() else 0
    if size != total:
        raise RuntimeError(f"{target.name} 不完整：{size}/{total} B")
    print(f"  ok {target.name} {size} B")


def write_st_config(out: Path, dim: int, pooling: str) -> None:
    """Write the sentence-transformers module layout for a plain HF checkpoint.

    The BGE repos ship weights in HF format but not always ``modules.json``; without it
    SentenceTransformer silently falls back to mean pooling, while BGE is trained for
    CLS pooling + L2 normalize. Writing the layout explicitly keeps the embedding
    identical to the published model instead of a "close enough" compromise.
    """

    if pooling == "cls":
        (out / "1_Pooling").mkdir(parents=True, exist_ok=True)
        (out / "1_Pooling" / "config.json").write_text(
            json.dumps({
                "word_embedding_dimension": dim,
                "pooling_mode_cls_token": True,
                "pooling_mode_mean_tokens": False,
                "pooling_mode_max_tokens": False,
                "pooling_mode_mean_sqrt_len_tokens": False,
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        modules = [
            {"idx": 0, "name": "0", "path": "", "type": "sentence_transformers.models.Transformer"},
            {"idx": 1, "name": "1", "path": "1_Pooling", "type": "sentence_transformers.models.Pooling"},
            {"idx": 2, "name": "2", "path": "2_Normalize", "type": "sentence_transformers.models.Normalize"},
        ]
        (out / "modules.json").write_text(json.dumps(modules, indent=2) + "\n", encoding="utf-8")
        print(f"  wrote modules.json + 1_Pooling/config.json (cls, dim={dim})", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="断点续传下载 BGE 模型文件")
    parser.add_argument("--repo", required=True, help="例如 BAAI/bge-reranker-base")
    parser.add_argument("--out", type=Path, required=True, help="本地模型目录")
    parser.add_argument("--endpoint", default=ENDPOINT, help="HF 端点（默认 https://huggingface.co）")
    parser.add_argument("--st-pooling", choices=("none", "cls"), default="none", help="为 embedder 写入 sentence-transformers 模块布局")
    parser.add_argument("--dim", type=int, default=512, help="CLS 池化时的向量维度")
    args = parser.parse_args(argv)

    base = f"{args.endpoint.rstrip('/')}/{args.repo}/resolve/main"
    print(f"repo={args.repo} -> {args.out}")
    for name in FILES:
        url = f"{base}/{name}"
        try:
            fetch(url, args.out / name)
        except Exception as exc:  # noqa: BLE001
            if name in {"modules.json", "sentence_bert_config.json", "1_Pooling/config.json", "sentencepiece.bpe.model"}:
                print(f"  skip optional {name}: {exc}", flush=True)
                continue
            print(f"  FAILED {name}: {exc}", file=sys.stderr, flush=True)
            return 1
    if args.st_pooling == "cls":
        write_st_config(args.out, args.dim, "cls")
    print(f"done -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
