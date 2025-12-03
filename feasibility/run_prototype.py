import subprocess
import os
import re

def run_ollama(prompt, model="llama3.1"):
    try:
        result = subprocess.run(
            ["ollama", "run", model, prompt],
            capture_output=True,
            text=True,
            check=True,
            timeout=180
        )
        return result.stdout.strip()
    except FileNotFoundError:
        return "Error: 'ollama' command not found. Make sure Ollama is installed and in your PATH."
    except subprocess.CalledProcessError as e:
        return f"Error running ollama: {e}\n{e.stderr}"
    except subprocess.TimeoutExpired:
        return "Error: Ollama command timed out after 3 minutes."

def parse_evaluation(evaluation_text):
    score_match = re.search(r"\*?\*?Score:\*?\*?\s*(\d)", evaluation_text)
    score = int(score_match.group(1)) if score_match else None

    justification_match = re.search(r"\*?\*?Justification:\*?\*?\s*(.*)", evaluation_text, re.DOTALL)
    if justification_match:
        justification = justification_match.group(1).strip()
    else:
        justification = "Could not parse justification."

    return score, justification

def main():
    base_dir = "."
    
    print("--- 1. Loading all input files... ---")
    
    context_file = os.path.join(base_dir, "data/business_context.txt")
    question_prompt_file = os.path.join(base_dir, "prompts/generation/question_generation_prompt.txt")
    answer_prompt_file = os.path.join(base_dir, "prompts/generation/answer_generation_prompt.txt")
    evaluation_prompt_file = os.path.join(base_dir, "prompts/evaluation/relevance.txt")
    output_file = os.path.join(base_dir, "output/evaluation_results.txt")

    try:
        with open(context_file, "r") as f: business_context = f.read()
        with open(question_prompt_file, "r") as f: question_generation_prompt = f.read()
        with open(answer_prompt_file, "r") as f: answer_generation_prompt = f.read()
        with open(evaluation_prompt_file, "r") as f: evaluation_prompt = f.read()
        print("   - All files loaded successfully.")
    except FileNotFoundError as e:
        print(f"Error: Could not find a necessary file. {e}")
        return

    print("\n--- 2. Generating 5 synthetic customer questions... ---")
    num_questions_to_generate = 5
    generated_questions = []
    existing_questions_str = "None"

    for i in range(num_questions_to_generate):
        print(f"   - Generating question {i+1}/{num_questions_to_generate}...")
        prompt = question_generation_prompt.replace("{context}", business_context).replace("{existing_questions}", existing_questions_str)
        new_question = run_ollama(prompt).split("New Question:")[-1].strip()

        if "Error:" not in new_question and new_question:
            generated_questions.append(new_question)
            existing_questions_str = "\n".join([f"- {q}" for q in generated_questions])
        else:
            print(f"      - Error generating question, skipping. Output: {new_question}")

    print(f"\n   >>> Generated {len(generated_questions)} questions. <<<")

    print("\n--- 3. Generating answers and evaluating for Relevance... ---")
    all_results = []

    for i, question in enumerate(generated_questions):
        print(f"\n--- Processing Q{i+1}: {question[:80]}... ---")

        print("   - Generating answer...")
        answer_prompt = answer_generation_prompt.replace("{context}", business_context).replace("{question}", question)
        generated_answer = run_ollama(answer_prompt).split("Answer:")[-1].strip()
        
        if "Error:" in generated_answer:
            print(f"      - Error generating answer: {generated_answer}")
            continue
        
        print("   - Evaluating for Relevance...")
        eval_prompt_filled = evaluation_prompt.replace("{context}", business_context).replace("{question}", question).replace("{answer}", generated_answer)
        evaluation_output = run_ollama(eval_prompt_filled)
        
        if "Error:" in evaluation_output:
            score, justification = None, evaluation_output
        else:
            score, justification = parse_evaluation(evaluation_output)

        all_results.append({
            "question": question,
            "answer": generated_answer,
            "relevance_score": score,
            "relevance_justification": justification
        })

    print("\n\n" + "="*80)
    print("--- SIMPLIFIED EVALUATION RESULTS (METRIC: RELEVANCE) ---")
    print("="*80)
    
    output_content = []

    for i, result in enumerate(all_results):
        report_str = (
            f"\n----- Result for Question #{i+1} -----\n"
            f"  Question: {result['question']}\n"
            f"  Answer: {result['answer']}\n\n"
            f"  --- Relevance Evaluation ---\n"
            f"    Score: {result['relevance_score']}/5\n"
            f"    Justification: {result['relevance_justification']}\n"
            f"----------------------------------\n"
        )
        print(report_str)
        output_content.append(report_str)

    try:
        with open(output_file, "w") as f:
            f.write("".join(output_content))
        print(f"\nResults have been saved to {output_file}")
    except IOError as e:
        print(f"\nError saving results to file: {e}")


if __name__ == "__main__":
    main()