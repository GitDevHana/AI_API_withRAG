# ── Build Stage ──────────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

# 시스템 의존성 (ChromaDB sqlite3 포함)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libsqlite3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Runtime Stage ─────────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# 빌더에서 패키지만 복사 (이미지 크기 최소화)
COPY --from=builder /install /usr/local

# 소스 복사
COPY app/ ./app/
COPY .env ./.env

# ChromaDB 영속화 디렉토리
RUN mkdir -p /app/chroma_db

# 포트
EXPOSE 8000

# 비루트 유저 (보안)
RUN useradd -m appuser && chown -R appuser /app
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
