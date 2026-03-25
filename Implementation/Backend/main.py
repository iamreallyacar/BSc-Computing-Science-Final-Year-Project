"""Main entry point for the LLM evaluation pipeline.

This script orchestrates the full pipeline: initializing the database,
parsing command-line arguments, loading contexts, generating questions
and answers, evaluating them using a judge model, and exporting results.
"""

import argparse
import os
import sys
import uuid
from sqlmodel import select
from . import config
from .data_manager import DataManager
from .database import create_db_and_tables, get_session
from .evaluators import Evaluator
from .generators import Generator
from .models import Context, Question


def main():
    """Orchestrates the evaluation pipeline from generation to export."""
    # 0. Initialize Database
    print("Initializing database...")
    create_db_and_tables()

    # 1. Parse Arguments
    parser = argparse.ArgumentParser(
        description="Automated LLM-as-a-Judge Evaluation Framework")
    parser.add_argument("--limit",
                        type=int,
                        default=None,
                        help="Override QUESTIONS_PER_CONTEXT for testing")
    parser.add_argument("--output",
                        type=str,
                        default="evaluation_results.csv",
                        help="Filename for the output CSV")

    # Manual Input Arguments
    parser.add_argument("--question",
                        type=str,
                        default=None,
                        help="Manually input a question (requires --context)")
    parser.add_argument("--context",
                        type=str,
                        default=None,
                        help="Context file path for manual question")
    parser.add_argument(
        "--fake",
        action="store_true",
        help="Use fake data instead of calling LLM (for testing)")

    args = parser.parse_args()

    # Apply configuration overrides
    if args.limit:
        print(f"OVERRIDE: Setting QUESTIONS_PER_CONTEXT to {args.limit}")
        config.QUESTIONS_PER_CONTEXT = args.limit

    if args.fake:
        print("OVERRIDE: Setting USE_FAKE_DATA to True")
        config.USE_FAKE_DATA = True

    print("=== Starting Evaluation Pipeline ===")

    manual_questions = []
    contexts = []

    # 2. Logic Split: Manual vs Auto
    if args.question:
        if not args.context:
            print("Error: --context is required when using --question")
            sys.exit(1)

        # Handle Manual Input
        print(f"Manual Input Mode: Question='{args.question}', "
              f"Context='{args.context}'")

        # Load the specific context file
        if not os.path.exists(args.context):
            print(f"Error: Context file '{args.context}' not found.")
            sys.exit(1)

        with open(args.context, "r", encoding="utf-8") as f:
            context_text = f.read()
            source = os.path.basename(args.context)

        # Save to DB immediately
        with get_session() as session:
            # Context
            statement = select(Context).where(Context.source == source)
            db_context = session.exec(statement).first()
            if not db_context:
                db_context = Context(source=source, text=context_text)
                session.add(db_context)
                session.commit()
                session.refresh(db_context)

            # Question
            q = Question(id=str(uuid.uuid4())[:8],
                         context_id=db_context.id,
                         text=args.question,
                         type="manual")
            # Link for immediate usage
            q.context = db_context

            session.add(q)
            session.commit()
            session.refresh(q)

            manual_questions.append(q)
            print(f"Saved manual question ID: {q.id}")

    else:
        # Standard Auto Mode
        try:
            contexts = DataManager.load_contexts()
            if not contexts:
                print("Error: No markdown context files found in code/context/")
                sys.exit(1)
            print(f"Loaded {len(contexts)} context documents.")
        except Exception as e:  # pylint: disable=broad-except
            print(f"Error loading contexts: {e}")
            sys.exit(1)

    # 3. Generate Dataset (Questions & Answers)
    try:
        gen = Generator()
        # Pass manual_questions if they exist
        if manual_questions:
            answers = gen.generate_dataset(contexts=[],
                                           manual_questions=manual_questions)
        else:
            answers = gen.generate_dataset(contexts)

    except KeyboardInterrupt:
        print("\nProcess interrupted by user during generation.")
        sys.exit(1)
    except Exception as e:  # pylint: disable=broad-except
        print(f"Error during generation: {e}")
        sys.exit(1)

    # 4. Evaluate Dataset
    try:
        evaluator = Evaluator()
        _ = evaluator.evaluate_dataset(answers)
    except KeyboardInterrupt:
        print("\nProcess interrupted by user during evaluation.")
        sys.exit(1)
    except Exception as e:  # pylint: disable=broad-except
        print(f"Error during evaluation: {e}")
        sys.exit(1)

    # 5. Save Results
    print("--- 4. Exporting Results ---")
    try:
        # CSV Export
        output_path = DataManager.export_db_to_csv(filename=args.output)
        print(f"Success! Results exported to: {output_path}")

        # Statistics JSON Export
        stats_path = DataManager.export_statistics_report(
            filename="statistics.json")
        if stats_path:
            print(f"Statistics report saved to: {stats_path}")

        db_name = os.path.basename(config.SQLITE_FILE_NAME)
        print(f"All data is also stored in the SQLite database ({db_name}).")

    except Exception as e:  # pylint: disable=broad-except
        print(f"Error exporting results: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
