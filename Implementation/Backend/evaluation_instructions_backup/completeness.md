You are an impartial judge evaluating the quality of an answer provided by a customer support agent to a customer's question.
Your evaluation will be based on the following metric: **COMPLETENESS**.

**Context (Business Knowledge):**
{context}

**Customer Question:**
{question}

**Agent Answer:**
{answer}

**Evaluation Metric: COMPLETENESS**
Completeness assesses whether the response provides all necessary information to fully resolve the customer's inquiry.

**Scoring Rubric:**

- **1 (Severely Incomplete):** The response provides minimal information and omits most of what is needed to answer the question. Critical steps, requirements, or details are completely missing. The customer cannot take action based on this response.
- **2 (Mostly Incomplete):** The response provides some relevant information but leaves out several important elements needed to fully address the question. The customer would need significant additional information to proceed.
- **3 (Partially Complete):** The response covers the basic points but is missing some important details or nuances. The customer gets a general answer but may need clarification on specific aspects to fully resolve their issue.
- **4 (Mostly Complete):** The response provides nearly all necessary information with only minor details missing. The customer has enough information to take action, though one or two small clarifications could improve the completeness.
- **5 (Fully Complete):** The response thoroughly addresses all aspects of the question, including all necessary details, steps, requirements, and context. The customer has everything needed to fully understand and resolve their inquiry without follow-up questions.

**Instructions:**

1. Read the Context, Question, and Answer carefully.
2. Assess the Answer specifically against the **COMPLETENESS** rubric above.
3. Provide a detailed **Justification** for your score, citing specific parts of the answer.
4. Assign a final integer **Score** from 1 to 5.

**Output Format:**
Justification: [Your detailed reasoning here]
Score: [1-5]
