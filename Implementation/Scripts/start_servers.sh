#!/bin/bash

# Get project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMPLEMENTATION_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

VENV_PYTHON="$IMPLEMENTATION_ROOT/venv/bin/python3"
BACKEND_DIR="$IMPLEMENTATION_ROOT/Backend"
FRONTEND_DIR="$IMPLEMENTATION_ROOT/Frontend"

echo "Stopping any existing processes on ports 8000 and 5173..."
fuser -k 8000/tcp 5173/tcp 2>/dev/null || true
sleep 1

echo "Starting Backend (FastAPI) on port 8000..."
cd "$IMPLEMENTATION_ROOT"
# Run as module to handle relative imports
nohup "$VENV_PYTHON" -m Backend.server > "$BACKEND_DIR/backend_server.log" 2>&1 &

echo "Starting Frontend (Vite) on port 5173..."
cd "$FRONTEND_DIR"
# CI=true prevents Vite from suspending in background when non-interactive
nohup env CI=true npm run dev -- --host 0.0.0.0 --port 5173 > "$FRONTEND_DIR/frontend_server.log" 2>&1 &

echo "Servers are starting in the background."
echo "Backend Log: $BACKEND_DIR/backend_server.log"
echo "Frontend Log: $FRONTEND_DIR/frontend_server.log"

TS_IP=$(tailscale ip -4 2>/dev/null)
echo "Tailscale IP: $TS_IP"
echo "URL: http://$TS_IP:5173"
