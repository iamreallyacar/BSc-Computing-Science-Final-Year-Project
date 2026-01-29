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
