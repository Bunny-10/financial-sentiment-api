#!/usr/bin/env bash
# Start the Streamlit dashboard.
# Requires the API server to be running first (./run_api.sh).

set -e
cd "$(dirname "$0")"

source venv/bin/activate

export PYTHONPATH="$(pwd):$PYTHONPATH"

PORT=${UI_PORT:-8501}

echo "Starting Streamlit dashboard on http://localhost:${PORT}"

streamlit run ui/app.py --server.port "$PORT" --server.headless true
