#!/bin/bash
# Container startup: launch FastAPI then Streamlit once the API is healthy.
set -e

export PYTHONPATH=/app
export API_BASE=http://localhost:8000

echo "==> Starting FastAPI on :8000 …"
uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 1 &

echo "==> Waiting for API health check …"
TIMEOUT=120
ELAPSED=0
until curl -sf http://localhost:8000/health >/dev/null 2>&1; do
    sleep 2
    ELAPSED=$((ELAPSED + 2))
    if [ $ELAPSED -ge $TIMEOUT ]; then
        echo "ERROR: API did not become healthy within ${TIMEOUT}s" >&2
        exit 1
    fi
done
echo "==> API ready after ${ELAPSED}s"

echo "==> Starting Streamlit on :7860 …"
exec streamlit run ui/app.py \
    --server.port 7860 \
    --server.address 0.0.0.0 \
    --server.headless true \
    --server.enableCORS false \
    --server.enableXsrfProtection false
