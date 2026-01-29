from typing import List, Dict
import uuid
from tqdm import tqdm
from sqlmodel import select
from .models import Context, Question, Answer
from .llm_client import LLMClient
from .data_manager import DataManager
from .database import get_session
from . import config

class Generator:
    """
    Generates questions and answers using multiple strategies.
    """
    def __init__(self):
        self.llm = LLMClient(model=config.TARGET_MODEL)

    def generate_dataset(self, contexts: List[dict], manual_questions: List[Question] = None) -> List[Answer]:
        """
        Runs generation pipeline with diverse prompt strategies.
        If manual_questions is provided, skips question generation and only generates answers.
        """
        created_questions = []
        
        # Load Question Prompts
        q_prompts = {
            "answerable": DataManager.load_prompt("question_instructions", "answerable.md"),
            "unanswerable": DataManager.load_prompt("question_instructions", "unanswerable.md")
        }

        if manual_questions:
            print(f"--- 1. Using {len(manual_questions)} Manually Provided Questions ---")
            created_questions = manual_questions
        else:
            print(f"--- 1. Generating Questions ({len(contexts)} contexts) ---")
            
            # Calculate split
            total_q = config.QUESTIONS_PER_CONTEXT
            num_answerable = (total_q // 2) + (total_q % 2)
            num_unanswerable = total_q // 2
            
            print(f"   Strategy: {num_answerable} answerable, {num_unanswerable} unanswerable per context.")

            with get_session() as session:
                for ctx in tqdm(contexts, desc="Contexts"):
                    generated_qs_text = ""
                    context_text = ctx["text"]
                    source = ctx["source"]
                    
                    # Check if Context exists or create it
                    statement = select(Context).where(Context.source == source)
                    db_context = session.exec(statement).first()
                    if not db_context:
                        db_context = Context(source=source, text=context_text)
                        session.add(db_context)
                        session.commit()
                        session.refresh(db_context)
                    
                    # Helper to generate loop
                    def run_q_gen(q_type: str, count: int, history: str):
                        local_history = history
                        prompt_template = q_prompts[q_type]
                        
                        for _ in range(count):
                            # Format prompt
                            hist_str = local_history if local_history else "None"
                            prompt = prompt_template.replace("{context}", context_text)\
                                                    .replace("{existing_questions}", hist_str)
                            
                            # Generate
                            marker = "New Question:"
                            new_question_text = self.llm.query(prompt, marker=marker)
                            
                            if new_question_text:
                                # Store Question
                                question = Question(
                                    id=str(uuid.uuid4())[:8],
                                    context_id=db_context.id,
                                    text=new_question_text,
                                    type=q_type
                                )
                                # Link for in-memory access
                                question.context = db_context
                                
                                session.add(question)
                                session.commit()
                                session.refresh(question)
                                
                                created_questions.append(question)
                                
                                # Update history
                                if not local_history:
                                    local_history = f"- {new_question_text}"
                                else:
                                    local_history += f"\n- {new_question_text}"
                        return local_history

                    # Generate Answerable
                    generated_qs_text = run_q_gen("answerable", num_answerable, generated_qs_text)
                    
                    # Generate Unanswerable (sharing history to avoid overlapping topics if possible)
                    run_q_gen("unanswerable", num_unanswerable, generated_qs_text)

        print(f"--- 2. Generating Answers for {len(created_questions)} questions ---")
        
        # Load Answer Prompts
        a_prompts = {
            "best": DataManager.load_prompt("answer_instructions", "best.md"),
            "vague": DataManager.load_prompt("answer_instructions", "vague.md"),
            "incorrect": DataManager.load_prompt("answer_instructions", "incorrect.md")
        }
        
        created_answers = []
        
        # We need a session for saving answers
        with get_session() as session:
            for q_input in tqdm(created_questions, desc="Answers"):
                # Ensure question is attached to this session to safely access attributes/relationships
                q = session.merge(q_input)
                
                # We generate one of EACH type for every question
                for ans_type, prompt_template in a_prompts.items():
                    
                    prompt = prompt_template.replace("{context}", q.context_text)\
                                            .replace("{question}", q.text)
                    
                    ans_text = self.llm.query(prompt, marker="Answer:")
                    if not ans_text:
                        ans_text = "[Error: Could not generate answer]"
                    
                    answer = Answer(
                        id=str(uuid.uuid4())[:8],
                        question_id=q.id,
                        text=ans_text,
                        type=ans_type,
                        target_model=config.TARGET_MODEL
                    )
                    # Link for usage immediately after
                    answer.question = q
                    
                    session.add(answer)
                    session.commit()
                    session.refresh(answer)
                    created_answers.append(answer)
                
        return created_answers