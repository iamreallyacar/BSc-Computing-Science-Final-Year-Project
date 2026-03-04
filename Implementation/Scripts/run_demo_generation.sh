#!/bin/bash

# Configuration for Demo Generation
# This script generates a full 1:3:21 ratio dataset for 5 context files.
# It targets: 10 Questions, 30 Answers, and 210 Evaluations.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMPLEMENTATION_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_PATH="$IMPLEMENTATION_DIR/venv"
BACKEND_DIR="$IMPLEMENTATION_DIR/Backend"
DB_PATH="$BACKEND_DIR/data/demo_prefilled.db"
LOG_FILE="$SCRIPT_DIR/demo_generation.log"

echo "=== LLM Evaluation Framework: Demo Data Generation ==="
echo "Targeting: 5 Contexts x 2 Qs/Context x 3 Ans/Q x 7 Metrics"
echo "Total expected evaluations: 210"
echo "------------------------------------------------------"

# 1. Setup Environment
if [ ! -d "$VENV_PATH" ]; then
    echo "Error: Virtual environment not found at $VENV_PATH"
    exit 1
fi

source "$VENV_PATH/bin/activate"
export PYTHONPATH="$PYTHONPATH:$IMPLEMENTATION_DIR"

# 2. Database Management
if [ -f "$DB_PATH" ]; then
    echo "Moving existing database to backup..."
    mv "$DB_PATH" "${DB_PATH}.bak_$(date +%s)"
fi

# 3. Run Generation
echo "Starting generation in background... this may take 15-30 minutes."
echo "Log file: $LOG_FILE"
echo "You can follow progress with: tail -f $LOG_FILE"
echo "------------------------------------------------------"

# Run the main pipeline from the implementation root as a module
cd "$IMPLEMENTATION_DIR"
nohup "$VENV_PATH/bin/python3" -m Backend.main --output demo_results.csv > "$LOG_FILE" 2>&1 &

echo "Generation process started with PID: $!"
echo "The script will continue in the background."
deactivate
