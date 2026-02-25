#!/bin/bash

# Configuration for Demo Generation
# This script generates a full 1:3:21 ratio dataset for 5 context files.
# It targets: 10 Questions, 30 Answers, and 210 Evaluations.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PATH="$PROJECT_ROOT/venv"
CODE_DIR="$PROJECT_ROOT/code"
DB_PATH="$CODE_DIR/data/evaluation.db"
DEMO_DB_PATH="$CODE_DIR/data/demo_prefilled.db"
LOG_FILE="$PROJECT_ROOT/demo_generation.log"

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
export PYTHONPATH="$PYTHONPATH:$CODE_DIR"

# 2. Database Management
if [ -f "$DB_PATH" ]; then
    echo "Moving existing database to backup..."
    mv "$DB_PATH" "${DB_PATH}.bak_$(date +%s)"
fi

# 3. Run Generation
echo "Starting generation... this may take 15-30 minutes."
echo "You can follow progress in another terminal with:"
echo "tail -f $LOG_FILE"
echo "------------------------------------------------------"

# Run the main pipeline from the project root as a module
cd "$PROJECT_ROOT"
python3 -m code.main --output demo_results.csv > "$LOG_FILE" 2>&1

# 4. Finalize
if [ -f "$DB_PATH" ]; then
    echo "Generation complete!"
    echo "Renaming database to: demo_prefilled.db"
    mv "$DB_PATH" "$DEMO_DB_PATH"
    echo "Success! The demonstration database is ready at: $DEMO_DB_PATH"
    echo "The CSV results are available at: $PROJECT_ROOT/output/demo_results.csv"
else
    echo "Error: Generation failed. Check $LOG_FILE for details."
fi

deactivate
