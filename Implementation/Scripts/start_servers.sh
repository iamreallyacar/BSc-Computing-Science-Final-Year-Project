#!/bin/bash

# Get project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$PROJECT_ROOT/venv/bin/python3"
CODE_DIR="$PROJECT_ROOT/code"
FRONTEND_DIR="$PROJECT_ROOT/frontend"

echo "Stopping any existing processes on ports 8000 and 5173..."
fuser -k 8000/tcp 5173/tcp 2>/dev/null || true
sleep 1

echo "Starting Backend (FastAPI) on port 8000..."
cd "$PROJECT_ROOT"
export PYTHONPATH="$PYTHONPATH:$PROJECT_ROOT"
nohup "$VENV_PYTHON" -m uvicorn code.server:app --host 0.0.0.0 --port 8000 > "$CODE_DIR/backend_server.log" 2>&1 &

echo "Starting Frontend (Vite) on port 5173..."
cd "$FRONTEND_DIR"
nohup npm run dev -- --host 0.0.0.0 --port 5173 > "$FRONTEND_DIR/frontend_server.log" 2>&1 &

echo "Servers are starting in the background."
echo "Backend Log: $CODE_DIR/backend_server.log"
echo "Frontend Log: $FRONTEND_DIR/frontend_server.log"
