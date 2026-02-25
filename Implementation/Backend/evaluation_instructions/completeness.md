You are an impartial judge evaluating the quality of an answer provided by a customer support agent.
Evaluate the response against the metric: **COMPLETENESS**.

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

**Definition: COMPLETENESS**
Completeness assesses whether the response provides all necessary information to fully resolve the customer's inquiry.

### Step 1: Feature Analysis
Evaluate the response for each feature below. Note if it is "Met", "Partially Met", or "Not Met".

1. **Full Information Coverage**: Does the response cover all aspects of the question?
2. **Missing Details Identify**: Does it provide all necessary specific details or steps?
3. **Requirement Satisfaction**: Are all the customer's requirements addressed?
4. **Resolution Adequacy**: Can the customer take action without follow-up questions?

### Step 2: Final Scoring
Assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Severely Incomplete):** Omits most of the necessary information. Customer cannot take action.
- **2 (Mostly Incomplete):** Leaves out several important elements needed to address the question.
- **3 (Partially Complete):** Covers basic points but is missing important details or nuances.
- **4 (Mostly Complete):** Provides nearly all necessary information with minor details missing.
- **5 (Fully Complete):** Thoroughly addresses all aspects of the question and resolves it.

**Output Format:**
Step 1: Feature Analysis
- Full Information Coverage: [Status] - [Observation]
- Missing Details Identify: [Status] - [Observation]
- Requirement Satisfaction: [Status] - [Observation]
- Resolution Adequacy: [Status] - [Observation]

Step 2: Final Scoring
Justification: [Provide a concise, detailed reasoning for the score]

### Final Score ###
Score: [1-5]
