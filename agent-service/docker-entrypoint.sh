#!/bin/sh
# 容器入口：首次启动时按需补齐 BGE 模型并构建知识库索引，随后启动 uvicorn。
set -eu

if [ "${BANKPILOT_RAG_AUTOBUILD:-1}" = "1" ] && python -c "import chromadb" >/dev/null 2>&1; then
    # 1) 补齐/校验 BGE 模型快照（下载中断会留下缺文件的半成品，这里会自动补全）。
    attempt=1
    while [ "$attempt" -le 3 ]; do
        if python - <<'PY'
from huggingface_hub import snapshot_download

path = snapshot_download("BAAI/bge-small-zh-v1.5")
print(f"[entrypoint] BGE 模型就绪：{path}", flush=True)
PY
        then
            break
        fi
        echo "[entrypoint] BGE 模型下载失败（第 ${attempt} 次），10 秒后重试" >&2
        attempt=$((attempt + 1))
        sleep 10
    done

    # 2) 指纹不一致或索引为空时构建 Chroma 索引。
    status=0
    python - <<'PY' || status=$?
from app.rag.store import load_collection

try:
    collection = load_collection()
    print(f"[entrypoint] RAG 索引已就绪：chunks={collection.count()}", flush=True)
except Exception as exc:  # noqa: BLE001 - 只用于判断是否需要重建
    print(f"[entrypoint] RAG 索引需要构建：{type(exc).__name__}: {exc}", flush=True)
    raise SystemExit(3)
PY
    if [ "$status" = "3" ]; then
        echo "[entrypoint] 开始构建知识库索引（首次启动约 1-3 分钟，取决于模型下载速度）" >&2
        # 先尝试增量构建；若索引目录里是旧版本/半成品（例如上次构建中断），
        # 显式 --rebuild 重建本地集合。只在 load_collection() 已失败时走到这里。
        python scripts/build_knowledge_index.py \
            || python scripts/build_knowledge_index.py --rebuild \
            || echo "[entrypoint] 索引构建失败：知识库问答将返回 503" >&2
    fi
fi

exec "$@"
