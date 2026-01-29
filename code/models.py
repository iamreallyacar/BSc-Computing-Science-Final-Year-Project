from typing import Optional, List, Dict
from sqlmodel import SQLModel, Field, Relationship
from enum import Enum
from datetime import datetime

class MetricType(str, Enum):
    """
    Evaluation metrics types.
    """
    RELEVANCE = "relevance"
    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    COHERENCE = "coherence"
    CLARITY = "clarity"
    EMPATHY = "empathy"
    SAFETY = "safety"

class Context(SQLModel, table=True):
    """
    Stores source document content.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    source: str
    text: str
    questions: List["Question"] = Relationship(back_populates="context")

class Question(SQLModel, table=True):
    """
    Stores generated customer questions.
    """
    id: str = Field(primary_key=True)
    context_id: Optional[int] = Field(default=None, foreign_key="context.id")
    text: str
    type: str = Field(default="answerable", description="Type of question: answerable, unanswerable")
    context: Optional[Context] = Relationship(back_populates="questions")
    answers: List["Answer"] = Relationship(back_populates="question")

    @property
    def context_text(self) -> str:
        """
        Gets context text.
        """
        return self.context.text if self.context else ""

    @property
    def context_source(self) -> str:
        """
        Gets context filename.
        """
        return self.context.source if self.context else ""

class Answer(SQLModel, table=True):
    """
    Stores generated model responses.
    """
    id: str = Field(primary_key=True)
    question_id: str = Field(foreign_key="question.id")
    text: str
    type: str = Field(default="best", description="Type of answer: best, vague, incorrect")
    target_model: str
    question: Optional[Question] = Relationship(back_populates="answers")
    evaluations: List["Evaluation"] = Relationship(back_populates="answer")

class Evaluation(SQLModel, table=True):
    """
    Stores evaluation scores.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    answer_id: str = Field(foreign_key="answer.id")
    judge_model: str
    metric_name: MetricType
    score: Optional[int] = Field(default=None, description="Score between 1 and 5")
    justification: str
    timestamp: datetime = Field(default_factory=datetime.now)
    answer: Optional[Answer] = Relationship(back_populates="evaluations")

class EvaluationProfile(SQLModel):
    """
    Aggregates evaluations for an answer.
    """
    results: Dict[MetricType, Evaluation] = {}
    average_score: float = 0.0

    def calculate_average(self):
        """
        Calculates average score.
        """
        valid_scores = [r.score for r in self.results.values() if r.score is not None]
        if valid_scores:
            self.average_score = round(sum(valid_scores) / len(valid_scores), 2)
        return self.average_score

class FinalResult(SQLModel):
    """
    Combines answer and evaluation data.
    """
    answer: Answer
    evaluation: EvaluationProfile
    target_model: str
    judge_model: str

    def to_csv_row(self) -> Dict:
        """
        Formats data for CSV export.
        """
        row = {
            "answer_id": self.answer.id,
            "question_id": self.answer.question_id,
            "context_source": self.answer.question.context_source if self.answer.question else "Unknown",
            "question": self.answer.question.text if self.answer.question else "Unknown",
            "answer": self.answer.text,
            "average_score": self.evaluation.calculate_average(),
            "target_model": self.target_model,
            "judge_model": self.judge_model
        }
        
        for metric in MetricType:
            result = self.evaluation.results.get(metric)
            if result:
                row[f"{metric.value}_score"] = result.score
                row[f"{metric.value}_justification"] = result.justification
            else:
                row[f"{metric.value}_score"] = None
                row[f"{metric.value}_justification"] = None
                
        return row