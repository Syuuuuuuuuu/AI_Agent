FROM python:3.13-slim

LABEL maintainer="AI Deep Research Agent"
LABEL description="基于阿里云Qwen-Deep-Research模型的AI前沿DeepResearch Agent服务"

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv (快速 Python 包管理器)
RUN pip install --no-cache-dir uv

# 创建非root用户，并让其拥有工作目录
RUN useradd -m -u 1000 appuser && chown appuser:appuser /app

# 先复制依赖文件（利用 Docker 层缓存）
COPY --chown=appuser:appuser pyproject.toml uv.lock ./

USER appuser

# 用 uv 安装依赖
RUN uv sync --frozen --no-dev

# 复制后端代码
COPY --chown=appuser:appuser . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
