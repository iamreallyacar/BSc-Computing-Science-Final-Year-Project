import os

# Project structure
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
CONTEXT_DIR = os.path.join(BASE_DIR, "context")
QUESTION_PROMPTS_DIR = os.path.join(BASE_DIR, "question_instructions")
ANSWER_PROMPTS_DIR = os.path.join(BASE_DIR, "answer_instructions")
EVAL_PROMPTS_DIR = os.path.join(BASE_DIR, "evaluation_instructions")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")

# Generation settings
QUESTIONS_PER_CONTEXT = 1
ANSWERS_PER_QUESTION = 1

# Evaluation settings
ACTIVE_METRICS = ['relevance']

# Context Settings
CONTEXT_FILES = ['01_account_management.md']

# Model settings
TARGET_MODEL = "llama3.1"
JUDGE_MODEL = "llama3.1"

# Testing/Dev settings
USE_FAKE_DATA = False

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)
