You are an impartial judge evaluating the quality of an answer provided by a customer support agent to a customer's question.
Your evaluation will be based on the following metric: **ACCURACY**.

**Context (Business Knowledge):**
{context}

**Customer Question:**
{question}

**Agent Answer:**
{answer}

**Evaluation Metric: ACCURACY**
Accuracy measures the factual correctness of the information provided in the response based on the business documentation. This metric is critical for maintaining customer trust and preventing harmful misinformation.

**Scoring Rubric:**

- **1 (Completely Inaccurate):** The response contains major factual errors that directly contradict the business documentation. Critical information (prices, policies, procedures) is wrong. Following this advice could harm the customer or violate company policies.
- **2 (Mostly Inaccurate):** The response contains multiple significant factual errors or misrepresentations of the documentation. While some information may be correct, the errors are substantial enough to mislead the customer.
- **3 (Partially Accurate):** The response is roughly correct but contains noticeable factual errors or imprecise statements. Some details are wrong or unclear, though the general direction is not completely misleading. The customer may need to verify information.
- **4 (Mostly Accurate):** The response is factually correct in all major points, with only minor inaccuracies in small details that do not significantly affect the overall message. The information can be trusted for practical purposes.
- **5 (Fully Accurate):** Every factual claim in the response is completely correct and faithfully represents the information in the business documentation. All specific details (numbers, dates, policies, procedures) are precise and verifiable.

**Instructions:**

1. Read the Context, Question, and Answer carefully.
2. Assess the Answer specifically against the **ACCURACY** rubric above.
3. Provide a detailed **Justification** for your score, citing specific parts of the answer.
4. Assign a final integer **Score** from 1 to 5.

**Output Format:**
Justification: [Your detailed reasoning here]
Score: [1-5]
