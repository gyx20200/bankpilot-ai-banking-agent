# FastAPI + LangGraph Agent 网关。默认 RULES 模式，不配置模型 Key 也能跑通演示。
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Shanghai
RUN groupadd --system app && useradd --system --gid app --create-home app
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py mock_backend.py mock_day7_backend.py ./
COPY app ./app
USER app
EXPOSE 8000
# 容器内监听 0.0.0.0；本机开发仍建议 127.0.0.1
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
