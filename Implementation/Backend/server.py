"""FastAPI server for the LLM evaluation dashboard.

This module provides the REST API endpoints used by the React frontend to
explore the generated dataset and trigger manual evaluations.
"""

import os
from typing import List, Optional
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import select, Session
from .database import engine, get_session
from .models import Context, Question, Answer, Evaluation, MetricType, FinalResult, EvaluationProfile
from .generators import Generator
from .data_manager import DataManager
from .evaluators import Evaluator
from . import config

app = FastAPI(title="LLM Evaluation Framework API")

# Enable CORS for React frontend (Vite default port 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# 1. READ-ONLY ENDPOINTS (Dataset Explorer)
# ---------------------------------------------------------

@app.get("/api/stats")
def get_global_stats():
    """Returns the aggregated statistics from the most recent run."""
    stats_path = os.path.join(config.OUTPUT_DIR, "statistics.json")
    if not os.path.exists(stats_path):
        raise HTTPException(status_code=404, detail="Statistics file not found")
    
    import json
    with open(stats_path, "r") as f:
        return json.load(f)

@app.get("/api/contexts")
def get_all_contexts():
    """Returns all context documents in the database."""
    with get_session() as session:
        statement = select(Context)
        return session.exec(statement).all()

@app.get("/api/questions/{context_id}")
def get_questions_by_context(context_id: int):
    """Returns all questions generated for a specific context."""
    with get_session() as session:
        statement = select(Question).where(Question.context_id == context_id)
        return session.exec(statement).all()

@app.get("/api/answers/{question_id}")
def get_answers_with_evals(question_id: str):
    """Returns all answers for a question, including their evaluations."""
    with get_session() as session:
        # Get all answers for this question
        statement = select(Answer).where(Answer.question_id == question_id)
        answers = session.exec(statement).all()
        
        results = []
        for answer in answers:
            # Re-bind for evaluations
            session.add(answer)
            
            # Format evaluation profile
            eval_profile = {}
            for e in answer.evaluations:
                eval_profile[e.metric_name] = {
                    "score": e.score,
                    "analysis": e.feature_analysis,
                    "justification": e.justification
                }
            
            results.append({
                "id": answer.id,
                "text": answer.text,
                "type": answer.type,
                "model": answer.target_model,
                "evaluations": eval_profile
            })
            
        return results

# ---------------------------------------------------------
# 2. INTERACTIVE ENDPOINTS (Sandbox)
# ---------------------------------------------------------

@app.post("/api/evaluate/manual")
def evaluate_manual_input(context_id: int, question_text: str):
    """Generates a 'Best' answer and evaluates it for a manual question.
    
    NOTE: This endpoint works entirely in-memory and does NOT persist
    any data to the database. This prevents sandbox testing from
    polluting the research dataset.
    """
    try:
        # 1. Fetch Context (read-only)
        with get_session() as read_session:
            db_context = read_session.get(Context, context_id)
            if not db_context:
                raise HTTPException(status_code=404, detail="Context not found")
            
            # Copy context data for in-memory use
            context_text = db_context.text
            context_source = db_context.source
        
        # 2. Create in-memory Question (no database session)
        q = Question(
            id=f"manual_{str(uuid.uuid4())[:6]}",
            context_id=context_id,
            text=question_text,
            type="manual"
        )
        # Note: q.context relationship not available in memory-only mode
        
        # 3. Generate 'Best' Answer (in-memory)
        gen = Generator()
        prompt_template = DataManager.load_prompt("answer_instructions", "best.md")
        prompt = prompt_template.replace("{context}", context_text).replace("{question}", question_text)
        
        ans_text = gen.llm.query(prompt, marker="Answer:")
        if not ans_text:
            ans_text = "[Error: Could not generate answer]"
        
        # 4. Create in-memory Answer
        answer = Answer(
            id=str(uuid.uuid4())[:8],
            question_id=q.id,
            text=ans_text,
            type="best",
            target_model=config.TARGET_MODEL
        )
        answer.question = q  # Link for evaluation access
        
        # 5. Run Evaluation WITHOUT database persistence
        evaluator = Evaluator()
        eval_results = evaluator.evaluate_dataset_memory_only(
            [answer], 
            context_text, 
            question_text
        )
        
        if not eval_results:
            raise HTTPException(status_code=500, detail="Evaluation failed")
        
        # 6. Return JSON format for frontend
        res = eval_results[0]
        return res.to_csv_row()
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in manual evaluation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # Allow running server.py directly
    uvicorn.run(app, host="0.0.0.0", port=8000)
