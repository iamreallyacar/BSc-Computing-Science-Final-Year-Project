import re
from typing import List
from tqdm import tqdm
from .models import FinalResult, EvaluationProfile, Evaluation, MetricType, Answer
from .llm_client import LLMClient
from .data_manager import DataManager
from .database import get_session
from .config import JUDGE_MODEL, TARGET_MODEL, ACTIVE_METRICS

class Evaluator:
    """
    Evaluates answers using LLM judge.
    """
    def __init__(self):
        self.llm = LLMClient(model=JUDGE_MODEL)

    def _parse_response(self, text: str, metric: MetricType, answer_id: str) -> Evaluation:
        """Parses LLM output for score."""
        if not text:
            return Evaluation(
                answer_id=answer_id,
                judge_model=JUDGE_MODEL,
                metric_name=metric, 
                score=None, 
                justification="Error: No response from LLM judge."
            )

        # Regex to find Score
        score_match = re.search(r"(?:\*\*|)?Score:?(?:\*\*|)?\s*(\d)", text, re.IGNORECASE)
        # Regex to find Justification
        just_match = re.search(r"(?:\*\*|)?Justification:?(?:\*\*|)?\s*(.*)", text, re.DOTALL | re.IGNORECASE)
        
        score_val = None
        if score_match:
            try:
                s = int(score_match.group(1))
                if 1 <= s <= 5:
                    score_val = s
            except ValueError:
                pass

        justification_text = just_match.group(1).strip() if just_match else text

        return Evaluation(
            answer_id=answer_id,
            judge_model=JUDGE_MODEL,
            metric_name=metric,
            score=score_val,
            justification=justification_text
        )

    def evaluate_dataset(self, answers: List[Answer]) -> List[FinalResult]:
        """
        Evaluates list of answers.
        """
        results = []
        
        # Filter metrics based on config
        active_metrics = [m for m in MetricType if m.value in ACTIVE_METRICS]
        
        print(f"--- 3. Evaluating Answers ({len(answers)} items x {len(active_metrics)} metrics) ---")
        
        metric_prompts = {m: DataManager.get_evaluation_prompt(m) for m in active_metrics}

        with get_session() as session:
            for answer in tqdm(answers, desc="Evaluations"):
                # Re-bind the answer to the current session to allow lazy loading of relationships
                session.add(answer)
                
                profile = EvaluationProfile()
                
                if not answer.text or "Error" in answer.text:
                    continue

                for metric in active_metrics:
                    base_prompt = metric_prompts[metric]
                    
                    # Ensure we have the question context available
                    context_text = answer.question.context_text if answer.question else ""
                    question_text = answer.question.text if answer.question else ""
                    
                    final_prompt = base_prompt.replace("{context}", context_text)\
                                              .replace("{question}", question_text)\
                                              .replace("{answer}", answer.text)
                    
                    response = self.llm.query(final_prompt)
                    
                    # Parse and Save to DB
                    eval_obj = self._parse_response(response, metric, answer.id)
                    session.add(eval_obj)
                    
                    # Update in-memory profile
                    profile.results[metric] = eval_obj

                session.commit() # Commit after each answer

                # Finalize Result Object for return
                final_res = FinalResult(
                    answer=answer,
                    evaluation=profile,
                    target_model=TARGET_MODEL,
                    judge_model=JUDGE_MODEL
                )
                results.append(final_res)

        return results
