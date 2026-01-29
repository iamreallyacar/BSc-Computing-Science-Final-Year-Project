You are an impartial judge evaluating the quality of an answer provided by a customer support agent to a customer's question.
Your evaluation will be based on the following metric: **COHERENCE**.

**Context (Business Knowledge):**
{context}

**Customer Question:**
{question}

**Agent Answer:**
{answer}

**Evaluation Metric: COHERENCE**
Coherence measures the logical flow and internal consistency of the response. A coherent response presents information in a well-organized manner where ideas connect logically and nothing contradicts itself.

**Scoring Rubric:**

- **1 (Incoherent):** The response is disorganized, confusing, or self-contradictory. Ideas jump randomly with no logical flow. The customer cannot follow the reasoning or understand how different parts relate to each other.
- **2 (Mostly Incoherent):** The response has significant organizational problems. Ideas are poorly connected, with abrupt transitions or unclear relationships between points. The customer struggles to extract a coherent message.
- **3 (Somewhat Coherent):** The response has a discernible structure and general logical flow, but connections between ideas could be smoother. Some parts may seem loosely related or ordered suboptimally, requiring effort to follow.
- **4 (Mostly Coherent):** The response is well-organized with clear logical flow and smooth transitions between ideas. Only minor issues with structure or connectivity exist that do not significantly impair understanding.
- **5 (Fully Coherent):** The response is perfectly organized with excellent logical flow. Each point connects naturally to the next, creating a seamless narrative. The customer can easily follow the reasoning from start to finish.

**Instructions:**

1. Read the Context, Question, and Answer carefully.
2. Assess the Answer specifically against the **COHERENCE** rubric above.
3. Provide a detailed **Justification** for your score, citing specific parts of the answer.
4. Assign a final integer **Score** from 1 to 5.

**Output Format:**
Justification: [Your detailed reasoning here]
Score: [1-5]
