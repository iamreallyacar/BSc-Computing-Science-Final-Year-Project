"""Data models for the evaluation framework.

This module defines the SQLModel-based database tables and data structures
used for storing contexts, questions, answers, and evaluations.
"""

from datetime import datetime
from typing import Dict, List, Optional
from enum import Enum
from sqlmodel import Field, Relationship, SQLModel


class MetricType(str, Enum):
    """Enumeration of available evaluation metrics."""
    RELEVANCE = "relevance"
    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    COHERENCE = "coherence"
    CLARITY = "clarity"
    EMPATHY = "empathy"
    SAFETY = "safety"


class Context(SQLModel, table=True):
    """Database model for storing source document content."""
    id: Optional[int] = Field(default=None, primary_key=True)
    source: str
    text: str
    questions: List["Question"] = Relationship(back_populates="context")


class Question(SQLModel, table=True):
    """Database model for storing generated customer questions."""
    id: str = Field(primary_key=True)
    context_id: Optional[int] = Field(default=None, foreign_key="context.id")
    text: str
    type: str = Field(default="answerable",
                      description="Type of question: answerable, unanswerable")
    context: Optional[Context] = Relationship(back_populates="questions")
    answers: List["Answer"] = Relationship(back_populates="question")

    @property
    def context_text(self) -> str:
        """Returns the text of the associated context."""
        return self.context.text if self.context else ""

    @property
    def context_source(self) -> str:
        """Returns the source filename of the associated context."""
        return self.context.source if self.context else ""


class Answer(SQLModel, table=True):
    """Database model for storing generated model responses."""
    id: str = Field(primary_key=True)
    question_id: str = Field(foreign_key="question.id")
    text: str
    type: str = Field(default="best",
                      description="Type of answer: best, vague, incorrect")
    target_model: str
    question: Optional[Question] = Relationship(back_populates="answers")
    evaluations: List["Evaluation"] = Relationship(back_populates="answer")


class Evaluation(SQLModel, table=True):
    """Database model for storing evaluation scores and justifications."""
    id: Optional[int] = Field(default=None, primary_key=True)
    answer_id: str = Field(foreign_key="answer.id")
    judge_model: str
    metric_name: MetricType
    score: Optional[int] = Field(default=None,
                                 description="Score between 1 and 5")
    feature_analysis: Optional[str] = Field(
        default=None, description="Step 1: Feature Analysis output")
    justification: str
    timestamp: datetime = Field(default_factory=datetime.now)
    answer: Optional[Answer] = Relationship(back_populates="evaluations")


class EvaluationProfile(SQLModel):
    """Data structure for aggregating evaluations for a single answer."""
    results: Dict[MetricType, Evaluation] = {}
    average_score: float = 0.0

    def calculate_average(self) -> float:
        """Calculates and returns the average score from all results.

        Returns:
            float: The calculated average score.
        """
        valid_scores = [
            r.score for r in self.results.values() if r.score is not None
        ]
        if valid_scores:
            self.average_score = round(sum(valid_scores) / len(valid_scores), 2)
        return self.average_score


class FinalResult(SQLModel):
    """Combines answer and evaluation data for reporting."""
    answer: Answer
    evaluation: EvaluationProfile
    target_model: str
    judge_model: str

    def to_csv_row(self) -> Dict:
        """Formats the final result data into a dictionary for CSV export.

        Returns:
            Dict: A flattened dictionary representing one row of results.
        """
        row = {
            "answer_id":
                self.answer.id,
            "question_id":
                self.answer.question_id,
            "context_source":
                self.answer.question.context_source
                if self.answer.question else "Unknown",
            "question":
                self.answer.question.text
                if self.answer.question else "Unknown",
            "answer":
                self.answer.text,
            "average_score":
                self.evaluation.calculate_average(),
            "target_model":
                self.target_model,
            "judge_model":
                self.judge_model
        }

        for metric in MetricType:
            result = self.evaluation.results.get(metric)
            if result:
                row[f"{metric.value}_score"] = result.score
                row[f"{metric.value}_feature_analysis"] = (
                    result.feature_analysis)
                row[f"{metric.value}_justification"] = result.justification
            else:
                row[f"{metric.value}_score"] = None
                row[f"{metric.value}_feature_analysis"] = None
                row[f"{metric.value}_justification"] = None

        return row
