"""Integration tests for the evaluation pipeline.

This script runs various test scenarios (fake data, real data, manual input)
by temporarily modifying the config.py file and executing the main pipeline.
"""

import os
import subprocess
import sys

# Robust path handling
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)

CONFIG_PATH = os.path.join(BASE_DIR, "config.py")
DB_PATH = os.path.join(BASE_DIR, "data", "evaluation_test.db")
OUTPUT_CSV = os.path.join(ROOT_DIR, "output", "evaluation_results.csv")

# Original Config Content (will be read from file)
ORIGINAL_CONFIG = ""


def read_config():
    """Reads the original configuration from config.py."""
    global ORIGINAL_CONFIG
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        ORIGINAL_CONFIG = f.read()


def restore_config():
    """Restores the original configuration to config.py."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        f.write(ORIGINAL_CONFIG)
    print("Configuration restored.")


def write_config(q_per_ctx, ans_per_q, metrics, use_fake, context_files):
    """Writes a temporary test configuration to config.py."""
    config_content = (
        "import os\n\n"
        "# Project structure\n"
        f"BASE_DIR = {repr(BASE_DIR)}\n"
        f"PROJECT_ROOT = {repr(ROOT_DIR)}\n"
        "CONTEXT_DIR = os.path.join(BASE_DIR, \"context\")\n"
        "QUESTION_PROMPTS_DIR = os.path.join(\n"
        "    BASE_DIR, \"question_instructions\")\n"
        "ANSWER_PROMPTS_DIR = os.path.join(\n"
        "    BASE_DIR, \"answer_instructions\")\n"
        "EVAL_PROMPTS_DIR = os.path.join(\n"
        "    BASE_DIR, \"evaluation_instructions\")\n"
        "OUTPUT_DIR = os.path.join(PROJECT_ROOT, \"output\")\n\n"
        "# Generation settings\n"
        f"QUESTIONS_PER_CONTEXT = {q_per_ctx}\n"
        f"ANSWERS_PER_QUESTION = {ans_per_q}\n\n"
        "# Evaluation settings\n"
        f"ACTIVE_METRICS = {metrics}\n\n"
        "# Context Settings\n"
        f"CONTEXT_FILES = {context_files}\n\n"
        "# Model settings\n"
        "TARGET_MODEL = \"llama3.1:latest\"\n"
        "JUDGE_MODEL = \"llama3.1:latest\"\n\n"
        "# Database settings\n"
        f"SQLITE_FILE_NAME = {repr(DB_PATH)}\n\n"
        "# Testing/Dev settings\n"
        f"USE_FAKE_DATA = {use_fake}\n\n"
        "# Ensure output directory exists\n"
        "os.makedirs(OUTPUT_DIR, exist_ok=True)\n"
    )
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        f.write(config_content)


def clean_environment():
    """Removes the test database and CSV output."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    if os.path.exists(OUTPUT_CSV):
        os.remove(OUTPUT_CSV)


def run_pipeline(test_name, extra_args=None):
    """Runs the main pipeline as a subprocess."""
    print(f"\n========== RUNNING: {test_name} ==========")
    python_exe = os.path.join(ROOT_DIR, "venv", "bin", "python3")
    cmd = [python_exe, "-m", "Backend.main"]
    if extra_args:
        cmd.extend(extra_args)

    # Run the pipeline
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                                cwd=ROOT_DIR, check=False)
    except subprocess.SubprocessError as e:
        print(f"Subprocess error: {e}")
        return False

    # Always print output for visibility
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)

    if result.returncode != 0:
        print(f"FAILED: {test_name} (Exit code {result.returncode})")
        return False

    if "Error" in result.stdout or "Error" in result.stderr:
        print(f"FAILED: {test_name} (Error detected in output)")
        return False

    if not os.path.exists(OUTPUT_CSV):
        print(f"FAILED: {test_name} (Output CSV not found)")
        return False

    print(f"PASSED: {test_name}")
    return True


def main():
    """Main test execution loop."""
    read_config()

    try:
        # TEST 1: Fake Data (Small)
        clean_environment()
        write_config(q_per_ctx=1,
                     ans_per_q=2,
                     metrics=["relevance"],
                     use_fake=True,
                     context_files=["01_account_management.md"])
        if not run_pipeline("Test 1: Small Fake Data"):
            sys.exit(1)

        # TEST 2: Real Data (Small)
        clean_environment()
        write_config(q_per_ctx=1,
                     ans_per_q=1,
                     metrics=["relevance"],
                     use_fake=False,
                     context_files=["01_account_management.md"])
        if not run_pipeline("Test 2: Small Real Data"):
            sys.exit(1)

        # TEST 3: Manual Input (Fake)
        clean_environment()
        write_config(q_per_ctx=1,
                     ans_per_q=1,
                     metrics=["relevance"],
                     use_fake=True,
                     context_files=["01_account_management.md"])
        manual_args = [
            "--question", "How do I reset my password?", "--context",
            "Backend/context/01_account_management.md", "--fake"
        ]
        if not run_pipeline("Test 3: Manual Input Feature",
                            extra_args=manual_args):
            sys.exit(1)

        # TEST 4: Load Test (Fake)
        clean_environment()
        all_metrics = [
            "relevance", "accuracy", "completeness", "coherence", "clarity",
            "empathy", "safety"
        ]
        write_config(q_per_ctx=5,
                     ans_per_q=2,
                     metrics=all_metrics,
                     use_fake=True,
                     context_files=["01_account_management.md"])
        if not run_pipeline("Test 4: Load Test (Fake)"):
            sys.exit(1)

    except Exception:  # pylint: disable=broad-except
        print("An unexpected error occurred during test execution")
    finally:
        restore_config()


if __name__ == "__main__":
    main()
