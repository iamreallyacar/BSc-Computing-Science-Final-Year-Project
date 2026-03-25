"""File IO and data management for the evaluation framework.

This module provides the DataManager class which handles loading contexts,
prompts, and exporting evaluation results to CSV and JSON formats.
"""

import os
import glob
import json
import csv
from typing import List, Dict
from sqlmodel import select
from .models import MetricType, Answer, Question
from .config import OUTPUT_DIR, CONTEXT_DIR, BASE_DIR, EVAL_PROMPTS_DIR, CONTEXT_FILES
from .database import get_session

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


class DataManager:
    """Utility class for handling data input/output operations."""

    @staticmethod
    def load_contexts() -> List[Dict[str, str]]:
        """Reads context markdown files from the context directory.

        Returns:
            List[Dict[str, str]]: A list of dicts with 'source' and 'text' keys.
        """
        contexts = []
        if CONTEXT_FILES:
            # Use specific list from config
            files = [os.path.join(CONTEXT_DIR, f) for f in CONTEXT_FILES]
            # Verify they exist
            files = [f for f in files if os.path.exists(f)]
            if len(files) < len(CONTEXT_FILES):
                print("Warning: Some requested context files were not found.")
        else:
            # Load all
            files = glob.glob(os.path.join(CONTEXT_DIR, "*.md"))

        for file_path in sorted(files):
            with open(file_path, "r", encoding="utf-8") as f:
                contexts.append({
                    "source": os.path.basename(file_path),
                    "text": f.read()
                })
        return contexts

    @staticmethod
    def load_prompt(folder: str, filename: str = None) -> str:
        """Reads a prompt file from a specific folder.

        Args:
            folder: The subfolder containing the prompt.
            filename: The name of the file to read.

        Returns:
            str: The content of the prompt file.

        Raises:
            FileNotFoundError: If the prompt file is missing.
        """
        path = os.path.join(BASE_DIR, folder, filename if filename else "")

        if not os.path.exists(path):
            raise FileNotFoundError(f"Prompt file not found at: {path}")

        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def get_evaluation_prompt(metric: MetricType) -> str:
        """Loads the evaluation prompt for a specific metric.

        Args:
            metric: The MetricType to load the prompt for.

        Returns:
            str: The prompt text.
        """
        filename = f"{metric.value}.md"
        path = os.path.join(EVAL_PROMPTS_DIR, filename)

        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def save_results_csv(flattened_rows: List[Dict],
                         filename: str = "evaluation_results.csv") -> str:
        """Saves evaluation results to a CSV file.

        Args:
            flattened_rows: A list of dictionaries representing CSV rows.
            filename: The name of the output file.

        Returns:
            str: The path to the saved CSV file.
        """
        output_path = os.path.join(OUTPUT_DIR, filename)

        if HAS_PANDAS:
            df = pd.DataFrame(flattened_rows)
            df.to_csv(output_path, index=False)
        else:
            if not flattened_rows:
                return output_path
            keys = flattened_rows[0].keys()
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(flattened_rows)

        return output_path

    @staticmethod
    def export_db_to_csv(filename: str = "evaluation_results.csv") -> str:
        """Exports all answers and evaluations from the database to CSV.

        Args:
            filename: The name of the output CSV file.

        Returns:
            str: The path to the generated CSV file.
        """
        rows = []
        with get_session() as session:
            # Join Answer with Question and Context
            statement = select(Answer)
            answers = session.exec(statement).all()

            for answer in answers:
                context_src = "Unknown"
                if answer.question and answer.question.context:
                    context_src = answer.question.context.source

                row = {
                    "answer_id": answer.id,
                    "question_id": answer.question_id,
                    "context_source": context_src,
                    "question": answer.question.text if answer.question
                                else "Unknown",
                    "answer": answer.text,
                    "target_model": answer.target_model,
                }

                # Add evaluations
                scores = []
                for metric in MetricType:
                    # Find evaluation for this answer and metric
                    eval_found = next((e for e in answer.evaluations
                                       if e.metric_name == metric), None)
                    if eval_found:
                        row[f"{metric.value}_score"] = eval_found.score
                        row[f"{metric.value}_feature_analysis"] = (
                            eval_found.feature_analysis)
                        row[f"{metric.value}_justification"] = (
                            eval_found.justification)
                        if eval_found.score is not None:
                            scores.append(eval_found.score)
                        row["judge_model"] = eval_found.judge_model
                    else:
                        row[f"{metric.value}_score"] = None
                        row[f"{metric.value}_feature_analysis"] = None
                        row[f"{metric.value}_justification"] = None

                row["average_score"] = (round(sum(scores) / len(scores), 2)
                                        if scores else 0.0)
                rows.append(row)

        output_path = os.path.join(OUTPUT_DIR, filename)

        if HAS_PANDAS:
            df = pd.DataFrame(rows)
            df.to_csv(output_path, index=False)
        else:
            if not rows:
                return output_path
            keys = rows[0].keys()
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(rows)

        return output_path

    @staticmethod
    def export_statistics_report(filename: str = "statistics.json") -> str:
        """Generates a statistical summary report from database evaluations.

        Args:
            filename: The name of the output JSON file.

        Returns:
            str: The path to the generated JSON file, or None if failed.
        """
        if not HAS_PANDAS:
            return None

        # Load data into DataFrame
        data_rows = []
        with get_session() as session:
            # Join Answer with Question to get both types
            statement = select(Answer, Question).join(Question)
            results = session.exec(statement).all()
            for answer, question in results:
                # Combined key for the requested 6 categories
                combined_type = f"{question.type}_{answer.type}"
                row = {
                    "type": combined_type,
                    "question_type": question.type,
                    "answer_type": answer.type
                }
                for metric in MetricType:
                    eval_found = next((e for e in answer.evaluations
                                       if e.metric_name == metric), None)
                    if eval_found and eval_found.score is not None:
                        row[metric.value] = eval_found.score
                    else:
                        row[metric.value] = None
                data_rows.append(row)

        df = pd.DataFrame(data_rows)

        if df.empty:
            return None

        stats = {"overall": {}, "metrics": {}, "correlations": {}, "by_type": {}}

        # 1. Metric-level statistics
        for metric in MetricType:
            col = metric.value
            if col in df.columns and not df[col].isnull().all():
                stats["metrics"][col] = {
                    "mean":
                        round(df[col].mean(), 2),
                    "median":
                        float(df[col].median()),
                    "std_dev":
                        round(df[col].std(), 2),
                    "distribution":
                        df[col].value_counts().sort_index().to_dict()
                }

        # 2. Overall statistics (Average of averages)
        # Calculate row-wise average first (excluding grouping columns)
        exclude_cols = ['type', 'question_type', 'answer_type']
        numeric_df = df.drop(columns=[c for c in exclude_cols if c in df.columns])
        df["row_avg"] = numeric_df.mean(axis=1)
        stats["overall"] = {
            "mean_score": round(df["row_avg"].mean(), 2),
            "median_score": float(df["row_avg"].median()),
            "std_dev": round(df["row_avg"].std(), 2)
        }

        # 3. Breakdown by Combined Type (6 categories)
        if "type" in df.columns:
            for type_name in df["type"].unique():
                type_df = df[df["type"] == type_name]
                if not type_df.empty:
                    stats["by_type"][type_name] = {
                        "mean_score": round(type_df["row_avg"].mean(), 2),
                        "count": int(len(type_df)),
                        "metrics": {}
                    }
                    # Add metric-level mean for each type
                    for metric in MetricType:
                        col = metric.value
                        if col in type_df.columns and not type_df[col].isnull().all():
                            stats["by_type"][type_name]["metrics"][col] = round(type_df[col].mean(), 2)

        # 4. Correlations
        # Select only numeric columns for metrics
        metric_cols = [m.value for m in MetricType if m.value in df.columns]
        corr_matrix = df[metric_cols].corr().round(2)

        # Convert to a nested dict for JSON
        stats["correlations"] = corr_matrix.to_dict()

        output_path = os.path.join(OUTPUT_DIR, filename)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=4)

        return output_path
