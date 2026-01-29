import os
import glob
import json
import csv
from typing import List, Dict, Any
from sqlmodel import select
from .models import MetricType, Answer
from .config import OUTPUT_DIR, CONTEXT_DIR, BASE_DIR, EVAL_PROMPTS_DIR, CONTEXT_FILES
from .database import get_session

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

class DataManager:
    """
    Handles file IO and data export.
    """
    
    @staticmethod
    def load_contexts() -> List[Dict[str, str]]:
        """
        Reads context markdown files.
        """
        contexts = []
        if CONTEXT_FILES:
            # Use specific list from config
            files = [os.path.join(CONTEXT_DIR, f) for f in CONTEXT_FILES]
            # Verify they exist
            files = [f for f in files if os.path.exists(f)]
            if len(files) < len(CONTEXT_FILES):
                print(f"Warning: Some requested context files were not found.")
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
        """
        Reads a prompt file.
        """
        path = os.path.join(BASE_DIR, folder, filename if filename else "")
        
        if not os.path.exists(path):
            raise FileNotFoundError(f"Prompt file not found at: {path}")
            
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def get_evaluation_prompt(metric: MetricType) -> str:
        """
        Loads metric-specific prompt.
        """
        filename = f"{metric.value}.md"
        path = os.path.join(EVAL_PROMPTS_DIR, filename)
        
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def save_results_csv(flattened_rows: List[Dict], filename: str = "evaluation_results.csv"):
        """
        Saves results to CSV.
        """
        output_path = os.path.join(OUTPUT_DIR, filename)
        
        if HAS_PANDAS:
            df = pd.DataFrame(flattened_rows)
            df.to_csv(output_path, index=False)
        else:
            if not flattened_rows:
                return output_path
            keys = flattened_rows[0].keys()
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(flattened_rows)
                
        return output_path

    @staticmethod
    def export_db_to_csv(filename: str = "evaluation_results.csv"):
        """
        Exports database to CSV.
        """
        rows = []
        with get_session() as session:
            # Join Answer with Question and Context
            statement = select(Answer)
            answers = session.exec(statement).all()

            for answer in answers:
                row = {
                    "answer_id": answer.id,
                    "question_id": answer.question_id,
                    "context_source": answer.question.context.source if answer.question and answer.question.context else "Unknown",
                    "question": answer.question.text if answer.question else "Unknown",
                    "answer": answer.text,
                    "target_model": answer.target_model,
                }
                
                # Add evaluations
                scores = []
                for metric in MetricType:
                    # Find evaluation for this answer and metric
                    eval_found = next((e for e in answer.evaluations if e.metric_name == metric), None)
                    if eval_found:
                        row[f"{metric.value}_score"] = eval_found.score
                        row[f"{metric.value}_justification"] = eval_found.justification
                        if eval_found.score is not None:
                            scores.append(eval_found.score)
                        row["judge_model"] = eval_found.judge_model
                    else:
                        row[f"{metric.value}_score"] = None
                        row[f"{metric.value}_justification"] = None

                row["average_score"] = round(sum(scores) / len(scores), 2) if scores else 0.0
                rows.append(row)

        output_path = os.path.join(OUTPUT_DIR, filename)
        
        if HAS_PANDAS:
            df = pd.DataFrame(rows)
            df.to_csv(output_path, index=False)
        else:
            if not rows:
                return output_path
            keys = rows[0].keys()
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(rows)
                
        return output_path

    @staticmethod
    def export_statistics_report(filename: str = "statistics.json"):
        """
        Generates statistical summary.
        """
        if not HAS_PANDAS:
            return None

        # Load data into DataFrame
        data_rows = []
        with get_session() as session:
            answers = session.exec(select(Answer)).all()
            for answer in answers:
                row = {}
                for metric in MetricType:
                    eval_found = next((e for e in answer.evaluations if e.metric_name == metric), None)
                    if eval_found and eval_found.score is not None:
                        row[metric.value] = eval_found.score
                    else:
                        row[metric.value] = None
                data_rows.append(row)

        df = pd.DataFrame(data_rows)
        
        if df.empty:
            return None

        stats = {
            "overall": {},
            "metrics": {},
            "correlations": {}
        }
        
        # 1. Metric-level statistics
        for metric in MetricType:
            col = metric.value
            if col in df.columns and not df[col].isnull().all():
                stats["metrics"][col] = {
                    "mean": round(df[col].mean(), 2),
                    "median": float(df[col].median()),
                    "std_dev": round(df[col].std(), 2),
                    "distribution": df[col].value_counts().sort_index().to_dict()
                }

        # 2. Overall statistics (Average of averages)
        # Calculate row-wise average first
        df["row_avg"] = df.mean(axis=1)
        stats["overall"] = {
            "mean_score": round(df["row_avg"].mean(), 2),
            "median_score": float(df["row_avg"].median()),
            "std_dev": round(df["row_avg"].std(), 2)
        }

        # 3. Correlations
        # Select only numeric columns for metrics
        metric_cols = [m.value for m in MetricType if m.value in df.columns]
        corr_matrix = df[metric_cols].corr().round(2)
        
        # Convert to a nested dict for JSON
        # { "relevance": { "accuracy": 0.5, ... }, ... }
        stats["correlations"] = corr_matrix.to_dict()

        output_path = os.path.join(OUTPUT_DIR, filename)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=4)
            
        return output_path
