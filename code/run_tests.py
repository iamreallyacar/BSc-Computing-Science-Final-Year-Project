import os
import sys
import shutil
import subprocess
import time

"""
Runs system tests.
"""

# Robust path handling
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)

CONFIG_PATH = os.path.join(BASE_DIR, "config.py")
DB_PATH = os.path.join(ROOT_DIR, "evaluation.db")
OUTPUT_CSV = os.path.join(ROOT_DIR, "output", "evaluation_results.csv")

# Original Config Content (will be read from file)
ORIGINAL_CONFIG = ""

def read_config():
    """
    Reads original config.
    """
    global ORIGINAL_CONFIG
    with open(CONFIG_PATH, "r") as f:
        ORIGINAL_CONFIG = f.read()

def restore_config():
    """
    Restores original config.
    """
    with open(CONFIG_PATH, "w") as f:
        f.write(ORIGINAL_CONFIG)
    print("Configuration restored.")

def write_config(q_per_ctx, ans_per_q, metrics, use_fake, context_files):
    """
    Writes temporary test config.
    """
    config_content = f"""import os

# Project structure
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
CONTEXT_DIR = os.path.join(BASE_DIR, "context")
QUESTION_PROMPTS_DIR = os.path.join(BASE_DIR, "question_instructions")
ANSWER_PROMPTS_DIR = os.path.join(BASE_DIR, "answer_instructions")
EVAL_PROMPTS_DIR = os.path.join(BASE_DIR, "evaluation_instructions")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")

# Generation settings
QUESTIONS_PER_CONTEXT = {q_per_ctx}
ANSWERS_PER_QUESTION = {ans_per_q}

# Evaluation settings
ACTIVE_METRICS = {metrics}

# Context Settings
CONTEXT_FILES = {context_files}

# Model settings
TARGET_MODEL = "llama3.1"
JUDGE_MODEL = "llama3.1"

# Testing/Dev settings
USE_FAKE_DATA = {use_fake}

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)
"""
    with open(CONFIG_PATH, "w") as f:
        f.write(config_content)

def clean_environment():
    """
    Removes test database and CSV.
    """
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    if os.path.exists(OUTPUT_CSV):
        os.remove(OUTPUT_CSV)

def run_pipeline(test_name, extra_args=None):
    """
    Runs the main pipeline.
    """
    print(f"\n========== RUNNING: {test_name} ==========")
    cmd = [sys.executable, "-m", "code.main"]
    if extra_args:
        cmd.extend(extra_args)
    
    # Run the pipeline
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT_DIR)
    
    if result.returncode != 0:
        print(f"FAILED: {test_name}")
        print("STDOUT:", result.stdout)
        print("STDERR:", result.stderr)
        return False
    
    if not os.path.exists(OUTPUT_CSV):
        print(f"FAILED: {test_name} (Output CSV not found)")
        return False
        
    print(f"PASSED: {test_name}")
    return True

def main():
    """
    Main test execution loop.
    """
    read_config()
    
    try:
        # TEST 1: Fake Data (Small)
        clean_environment()
        write_config(q_per_ctx=1, ans_per_q=2, metrics=['relevance'], use_fake=True, context_files=['01_account_management.md'])
        if not run_pipeline("Test 1: Small Fake Data"): sys.exit(1)

        # TEST 2: Real Data (Small)
        # Uses LLM - kept small to avoid overloading integrated graphics
        clean_environment()
        write_config(q_per_ctx=1, ans_per_q=1, metrics=['relevance'], use_fake=False, context_files=['01_account_management.md'])
        if not run_pipeline("Test 2: Small Real Data"): sys.exit(1)

        # TEST 3: Manual Input (Fake)
        # Verifies the new manual question feature
        clean_environment()
        write_config(q_per_ctx=1, ans_per_q=1, metrics=['relevance'], use_fake=True, context_files=['01_account_management.md'])
        manual_args = ["--question", "How do I reset my password?", "--context", "code/context/01_account_management.md", "--fake"]
        if not run_pipeline("Test 3: Manual Input Feature", extra_args=manual_args): sys.exit(1)

        # TEST 4: Load Test (Fake)
        clean_environment()
        all_metrics = ["relevance", "accuracy", "completeness", "coherence", "clarity", "empathy", "safety"]
        write_config(q_per_ctx=5, ans_per_q=2, metrics=all_metrics, use_fake=True, context_files=['01_account_management.md'])
        if not run_pipeline("Test 4: Load Test (Fake)"): sys.exit(1)
            
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        restore_config()
        # clean_environment() # Optional: keep last run results

if __name__ == "__main__":
    main()
