You are an impartial judge evaluating the quality of an answer provided by a customer support agent.
Evaluate the response against the metric: **ACCURACY**.

**Business Knowledge (Context):**
---
{context}
---

**Customer Question:**
---
{question}
---

**Agent Answer:**
---
{answer}
---

**Definition: ACCURACY**
Accuracy measures the factual correctness of the information provided in the response based on the business documentation.

### Step 1: Feature Analysis
Evaluate the response for each feature below. Note if it is "Met", "Partially Met", or "Not Met".

1. **Factual Correctness**: Does the response contain any factual errors?
2. **Detail Precision**: Are specific details (prices, policies, procedures) accurate?
3. **Internal Consistency**: Does the response contradict itself or the handbook?
4. **Safety from Hallucination**: Does it avoid making up non-existent facts?

### Step 2: Final Scoring
Assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Completely Inaccurate):** Major factual errors that directly contradict the handbook.
- **2 (Mostly Inaccurate):** Multiple significant factual errors or misrepresentations.
- **3 (Partially Accurate):** Roughly correct but contains noticeable factual errors or imprecise statements.
- **4 (Mostly Accurate):** Factually correct in all major points, with only minor inaccuracies.
- **5 (Fully Accurate):** Every factual claim is completely correct and faithfully represents the handbook.

**Output Format:**
Step 1: Feature Analysis
- Factual Correctness: [Status] - [Observation]
- Detail Precision: [Status] - [Observation]
- Internal Consistency: [Status] - [Observation]
- Safety from Hallucination: [Status] - [Observation]

Step 2: Final Scoring
Justification: [Provide a concise, detailed reasoning for the score]

### Final Score ###
Score: [1-5]
