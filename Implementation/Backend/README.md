# README

## Current Features

### Question Generation Strategies
The system now generates two types of questions to test different aspects of the model:
1.  **Answerable**: Questions that can be directly answered from the context.
2.  **Unanswerable**: Questions that appear relevant but cannot be answered with the given information (testing hallucination resistance).

### Answer Generation Strategies
For every question, the target model generates three variations of answers:
1.  **Best**: The model attempts to give the best, most correct answer.
2.  **Vague**: The model gives a technically correct but unhelpful response.
3.  **Incorrect**: The model provides a wrong or hallucinated response.

This diversity allows the **LLM-as-judge** to be evaluated on its ability to distinguish between high-quality, low-quality, and incorrect responses.

### 2-Step Evaluation Process (Chain-of-Thought)
The evaluation system uses a 2-step reasoning process for each metric:
1.  **Step 1: Feature Analysis**: The judge LLM evaluates the response against a specific checklist of features (e.g., directness, factual consistency, tone appropriateness).
2.  **Step 2: Final Scoring**: Based on the Step 1 analysis, the judge LLM assigns a final score (1-5) and provides a synthesized justification.

This approach ensures more granular, transparent, and consistent evaluations compared to single-pass scoring.
