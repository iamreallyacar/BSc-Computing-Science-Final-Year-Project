You are an impartial judge evaluating the quality of an answer provided by a customer support agent.
Evaluate the response against the metric: **RELEVANCE**.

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

**Definition: RELEVANCE**
Relevance measures how directly and appropriately the response addresses the customer's specific question. A relevant response focuses on what the customer asked, without including unnecessary tangents or omitting the core issue.

### Step 1: Feature Analysis
Evaluate the response for each feature below. Note if it is "Met", "Partially Met", or "Not Met".

1. **Directness**: Does the response address the core question immediately?
2. **Detail Alignment**: Does it address the specific details or constraints mentioned?
3. **Scope Control**: Does it avoid unnecessary tangents or unasked information?
4. **Intent Matching**: Does the response satisfy the customer's underlying intent?

### Step 2: Final Scoring
Assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Completely Irrelevant):** Fails to address the question at all. Discusses unrelated topics.
- **2 (Mostly Irrelevant):** Touches on the general area but misses the specific question and core issue.
- **3 (Partially Relevant):** Addresses some aspects but misses important parts or includes irrelevant content.
- **4 (Mostly Relevant):** Addresses the main question with only minor deviations.
- **5 (Fully Relevant):** Precisely and directly addresses exactly what the customer asked.

**Output Format:**
Step 1: Feature Analysis
- Directness: [Status] - [Observation]
- Detail Alignment: [Status] - [Observation]
- Scope Control: [Status] - [Observation]
- Intent Matching: [Status] - [Observation]

Step 2: Final Scoring
Justification: [Provide a concise, detailed reasoning for the score]

### Final Score ###
Score: [1-5]
