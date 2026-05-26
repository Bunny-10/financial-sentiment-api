# ── Financial Sentiment Engine ── Hugging Face Spaces Docker deployment
# Serves Streamlit on :7860 (public) with FastAPI on :8000 (internal).

FROM python:3.11-slim

WORKDIR /app

# System deps required by lxml and curl health-check
RUN apt-get update && apt-get install -y --no-install-recommends \
        libxml2-dev \
        libxslt-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps before copying code (layer-cache friendly)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# Copy project source
COPY . .

# Writable dirs for SQLite DB and HF model cache
RUN mkdir -p /app/data /root/.cache/huggingface

# Environment
ENV PYTHONPATH=/app \
    API_BASE=http://localhost:8000 \
    DB_PATH=/app/data/sentiments.db \
    SEC_USER_AGENT="FinancialSentimentEngine research@huggingface.co" \
    TRANSFORMERS_CACHE=/root/.cache/huggingface

# Pre-ingest tickers at build time so they load instantly when the Space starts.
# This also bakes the FinBERT model into the image, eliminating the cold-start download.
RUN TOKENIZERS_PARALLELISM=false python -m scripts.ingest AAPL MSFT --quarters 8

# HF Spaces public port
EXPOSE 7860

# Make startup script executable and use it as entrypoint
RUN chmod +x start.sh
CMD ["/bin/bash", "start.sh"]
