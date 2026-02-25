"""Evaluation logic for assessing LLM answers.

This module provides the Evaluator class which uses a judge LLM to score
generated answers against various metrics like accuracy, relevance, etc.
"""

import re
from typing import List
from tqdm import tqdm
from .models import FinalResult, EvaluationProfile, Evaluation, MetricType, Answer
from .llm_client import LLMClient
from .data_manager import DataManager
from .database import get_session
from . import config
from .config import JUDGE_MODEL, TARGET_MODEL, ACTIVE_METRICS


class Evaluator:
    """Evaluates generated answers using an LLM as a judge.

    Attributes:
        llm: An instance of LLMClient used for evaluation queries.
    """

    def __init__(self):
        """Initializes the Evaluator with a judge model client."""
        self.llm = LLMClient(model=JUDGE_MODEL, use_fake=config.USE_FAKE_DATA)

    def _parse_response(self, text: str, metric: MetricType,
                        answer_id: str) -> Evaluation:
        """Parses LLM output for feature analysis, justification, and score.

        Args:
            text: The raw text output from the judge LLM.
            metric: The metric being evaluated.
            answer_id: The ID of the answer being evaluated.

        Returns:
            Evaluation: A populated Evaluation object.
        """
        if not text:
            return Evaluation(
                answer_id=answer_id,
                judge_model=JUDGE_MODEL,
                metric_name=metric,
                score=None,
                feature_analysis="Error: No response from LLM judge.",
                justification="Error: No response from LLM judge.")

        # 1. Regex to find Feature Analysis
        # It should be between "Step 1: Feature Analysis" and
        # "Step 2: Final Scoring"
        analysis_pattern = (r"Step 1: Feature Analysis(.*?)"
                            r"(?=Step 2: Final Scoring|$)")
        analysis_match = re.search(analysis_pattern,
                                   text,
                                   re.DOTALL | re.IGNORECASE)
        feature_analysis = (analysis_match.group(1).strip()
                            if analysis_match else "Analysis not found.")

        # 2. Regex to find Justification
        # It should be after "Step 2: Final Scoring" and "Justification:"
        just_pattern = r"Justification:?(?:\*\*|)?\s*(.*?)(?=Score:|$)"
        just_match = re.search(just_pattern, text, re.DOTALL | re.IGNORECASE)
        justification_text = (just_match.group(1).strip()
                              if just_match else "Justification not found.")

        # 3. Regex to find Score
        # Try finding "Score: X" first
        score_match = re.search(r"Score:?\s*(?:\*\*)?(\d)", text, re.IGNORECASE)
        
        # If not found, try "score this response a X out of 5" or "X out of 5"
        if not score_match:
            score_match = re.search(r"score.*?(\d)\s*(?:out of 5|/5)", text, re.IGNORECASE)
        
        # Last resort: just find the first digit that looks like a standalone score
        if not score_match:
            # Look for a number 1-5 that's either at the end or has a space around it
            score_match = re.search(r"\b([1-5])\b(?![^/]*5)", text)

        score_val = None
        if score_match:
            try:
                s = int(score_match.group(1))
                if 1 <= s <= 5:
                    score_val = s
            except ValueError:
                pass

        return Evaluation(answer_id=answer_id,
                          judge_model=JUDGE_MODEL,
                          metric_name=metric,
                          score=score_val,
                          feature_analysis=feature_analysis,
                          justification=justification_text)

    def evaluate_dataset(self, answers: List[Answer]) -> List[FinalResult]:
        """Evaluates a list of answers using the judge LLM.

        Args:
            answers: A list of Answer objects to be evaluated.

        Returns:
            List[FinalResult]: A list of combined answer and evaluation data.
        """
        results = []

        # Filter metrics based on config
        active_metrics = [m for m in MetricType if m.value in ACTIVE_METRICS]

        print(f"--- 3. Evaluating Answers ({len(answers)} items "
              f"x {len(active_metrics)} metrics) ---")

        metric_prompts = {
            m: DataManager.get_evaluation_prompt(m) for m in active_metrics
        }

        with get_session() as session:
            for answer in tqdm(answers, desc="Evaluations"):
                # Re-bind the answer to the current session
                session.add(answer)

                profile = EvaluationProfile()

                if not answer.text or "Error" in answer.text:
                    continue

                for metric in active_metrics:
                    base_prompt = metric_prompts[metric]

                    # Ensure we have the question context available
                    context_text = (answer.question.context_text
                                    if answer.question else "")
                    question_text = (answer.question.text
                                     if answer.question else "")

                    final_prompt = (base_prompt.replace(
                        "{context}", context_text).replace(
                            "{question}", question_text).replace(
                                "{answer}", answer.text))

                    response = self.llm.query(final_prompt)

                    # Parse and Save to DB
                    eval_obj = self._parse_response(response, metric, answer.id)
                    session.add(eval_obj)

                    # Update in-memory profile
                    profile.results[metric] = eval_obj

                session.commit()  # Commit after each answer

                # Finalize Result Object for return
                final_res = FinalResult(answer=answer,
                                        evaluation=profile,
                                        target_model=TARGET_MODEL,
                                        judge_model=JUDGE_MODEL)
                results.append(final_res)

        return results
