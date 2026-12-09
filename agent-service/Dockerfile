# FastAPI + LangGraph Agent 网关。默认 RULES 模式，不配置模型 Key 也能跑通演示。
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Shanghai
# 国内网络直连 PyPI（files.pythonhosted.org）经常读超时，默认走清华镜像。
# 需要完全隔离外网时，可用 --build-arg INSTALL_RAG=0 只装基础依赖。
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
# 知识库问答（RAG）默认开启：Chroma + BGE 向量模型。PyPI 上的 torch 默认带
# CUDA 依赖（nvidia-* 合计约 2.5GB，且镜像仓偶发返回损坏分片导致 hash 校验
# 失败），这里改走阿里云镜像的 **CPU 版**轮子。
ARG INSTALL_RAG=1
ARG TORCH_WHEEL_BASE=https://mirrors.aliyun.com/pytorch-wheels/cpu
RUN groupadd --system app && useradd --system --gid app --create-home app
WORKDIR /app
COPY requirements.txt requirements-rag.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --timeout 300 --retries 10 \
        --index-url "$PIP_INDEX_URL" -r requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_RAG" = "1" ]; then \
        pip install --timeout 300 --retries 10 \
            "$TORCH_WHEEL_BASE/torch-2.9.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl" \
            "$TORCH_WHEEL_BASE/torchvision-0.24.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl" \
        && pip install --timeout 300 --retries 10 \
            --index-url "$PIP_INDEX_URL" -r requirements-rag.txt; \
    fi
COPY main.py mock_backend.py mock_day7_backend.py ./
COPY app ./app
COPY scripts ./scripts
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
# 知识库语料由 compose 以只读卷挂到 /knowledge（见 docker-compose.yml），
# 与 store.py 期望的“仓库根目录”结构一致。
ENV HF_HOME=/app/.cache/huggingface \
    BANKPILOT_RAG_DIR=/app/.cache/rag_chroma
RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /app/.cache && chown -R app:app /app/.cache
USER app
EXPOSE 8000
# 首次启动按需构建 RAG 索引，然后交给 CMD 启动服务。
# 容器内监听 0.0.0.0；本机开发仍建议 127.0.0.1
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
