#!/bin/bash

# Get the directory where the script is located
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PATH="$PROJECT_ROOT/code/venv"

# Check if the virtual environment exists
if [ ! -d "$VENV_PATH" ]; then
    echo "Error: Virtual environment not found at $VENV_PATH"
    echo "Please ensure the venv is set up correctly."
    exit 1
fi

# Activate the virtual environment
source "$VENV_PATH/bin/activate"

# Run the test script
# run_tests.py handles its own path logic to find config and main module
python "$PROJECT_ROOT/code/run_tests.py"

# Deactivate the virtual environment
deactivate
