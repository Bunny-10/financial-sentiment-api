#!/usr/bin/env bash
# Start the FastAPI sentiment server.
# The FinBERT model is loaded once at startup (~20–40 s on first run; cached after that).

set -e
cd "$(dirname "$0")"

source venv/bin/activate

export PYTHONPATH="$(pwd):$PYTHONPATH"

PORT=${API_PORT:-8000}

echo "Starting Financial Sentiment API on http://localhost:${PORT}"
echo "Docs: http://localhost:${PORT}/docs"

uvicorn api.main:app --host 0.0.0.0 --port "$PORT" --reload
