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

        # Split text into Analysis and Scoring sections to avoid cross-matching
        scoring_part = text
        if "Step 2: Final Scoring" in text:
            scoring_part = text.split("Step 2: Final Scoring")[-1]
        elif "Final Score" in text:
            scoring_part = text.split("Final Score")[-1]

        # 2. Regex to find Justification
        # It should be after "Step 2: Final Scoring" and "Justification:"
        # We search in the scoring_part primarily
        just_pattern = r"Justification:?(?:\*\*|)?\s*(.*?)(?=Score:|\d\s*out of 5|###|$)"
        just_match = re.search(just_pattern, scoring_part, re.DOTALL | re.IGNORECASE)
        
        # If not found in scoring_part, try the whole text
        if not just_match:
            just_match = re.search(just_pattern, text, re.DOTALL | re.IGNORECASE)
            
        justification_text = (just_match.group(1).strip()
                              if just_match else "Justification not found.")

        # 3. Regex to find Score
        # We prioritize the scoring_part and look for the LAST match if multiple exist
        score_val = None
        
        # Try finding "Score: X" with various formatting
        # This handles: "Score: 5", "Score: **5**", "Score**: 5", "Final Score: 5"
        score_patterns = [
            r"(?i)Score\D*([1-5])",              # "Score" followed by non-digits then a digit 1-5
            r"(?i)(\d)\s*(?:out of 5|/5)",      # "X out of 5" or "X/5"
            r"\b([1-5])\b"                       # Standalone digit 1-5 (last resort)
        ]

        # Search in scoring_part first
        for pattern in score_patterns:
            matches = list(re.finditer(pattern, scoring_part))
            if matches:
                # Take the last match in the scoring section
                try:
                    score_val = int(matches[-1].group(1))
                    break
                except (ValueError, IndexError):
                    continue
        
        # If still not found, search in the full text but be more restrictive
        if score_val is None:
            for pattern in score_patterns[:2]: # Only use the more specific patterns
                matches = list(re.finditer(pattern, text))
                if matches:
                    try:
                        score_val = int(matches[-1].group(1))
                        break
                    except (ValueError, IndexError):
                        continue

        return Evaluation(answer_id=answer_id,
                          judge_model=JUDGE_MODEL,
                          metric_name=metric,
                          score=score_val,
                          feature_analysis=feature_analysis,
                          justification=justification_text)

    def evaluate_dataset(self, answers: List[Answer], session: Optional[Session] = None) -> List[FinalResult]:
        """Evaluates a list of answers using the judge LLM.

        Args:
            answers: A list of Answer objects to be evaluated.
            session: Optional existing SQLModel session.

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

        # If no session provided, create a new one
        if session is None:
            from .database import get_session
            with get_session() as new_session:
                return self._run_evaluation_loop(answers, active_metrics, metric_prompts, new_session)
        else:
            return self._run_evaluation_loop(answers, active_metrics, metric_prompts, session)

    def _run_evaluation_loop(self, answers, active_metrics, metric_prompts, session):
        results = []
        for answer in tqdm(answers, desc="Evaluations"):
            # Use merge to reconcile the answer state with the current session
            # This handles cases where the answer might be attached to another session
            answer = session.merge(answer)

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

                eval_obj = None
                max_retries = 3
                for attempt in range(max_retries):
                    response = self.llm.query(final_prompt)

                    # Parse and Save to DB
                    eval_obj = self._parse_response(response, metric, answer.id)
                    if eval_obj.score is not None:
                        break  # Successfully extracted score
                    
                    if attempt < max_retries - 1:
                        print(f"  -> Retry {attempt + 1}/{max_retries - 1} for {metric.value} (Score not found)")
                        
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

    def evaluate_dataset_memory_only(self, answers: List[Answer], 
                                     context_text: str, 
                                     question_text: str) -> List[FinalResult]:
        """Evaluates answers WITHOUT database persistence (for sandbox/testing).
        
        Args:
            answers: A list of Answer objects to be evaluated.
            context_text: The context document text.
            question_text: The question text.
            
        Returns:
            List[FinalResult]: A list of combined answer and evaluation data.
        """
        results = []
        
        # Filter metrics based on config
        active_metrics = [m for m in MetricType if m.value in ACTIVE_METRICS]
        
        print(f"--- Sandbox Evaluation (Memory-Only) ({len(answers)} items "
              f"x {len(active_metrics)} metrics) ---")
        
        metric_prompts = {
            m: DataManager.get_evaluation_prompt(m) for m in active_metrics
        }
        
        for answer in answers:
            profile = EvaluationProfile()
            
            if not answer.text or "Error" in answer.text:
                continue
            
            for metric in active_metrics:
                base_prompt = metric_prompts[metric]
                
                final_prompt = (base_prompt
                    .replace("{context}", context_text)
                    .replace("{question}", question_text)
                    .replace("{answer}", answer.text))
                
                eval_obj = None
                max_retries = 3
                for attempt in range(max_retries):
                    response = self.llm.query(final_prompt)
                    
                    # Parse response (no DB save)
                    eval_obj = self._parse_response(response, metric, answer.id)
                    if eval_obj.score is not None:
                        break  # Successfully extracted score
                    
                    if attempt < max_retries - 1:
                        print(f"  -> Retry {attempt + 1}/{max_retries - 1} for {metric.value} (Score not found)")
                
                # DON'T add to session or commit - keep in memory only
                profile.results[metric] = eval_obj
            
            # Finalize Result Object for return
            final_res = FinalResult(
                answer=answer,
                evaluation=profile,
                target_model=TARGET_MODEL,
                judge_model=JUDGE_MODEL
            )
            results.append(final_res)
        
        return results
