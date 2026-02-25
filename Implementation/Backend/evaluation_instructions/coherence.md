You are an impartial judge evaluating the quality of an answer provided by a customer support agent.
Evaluate the response against the metric: **COHERENCE**.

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

**Definition: COHERENCE**
Coherence measures the logical flow and internal consistency of the response. A coherent response presents information in a well-organized manner where ideas connect logically.

### Step 1: Feature Analysis
Evaluate the response for each feature below. Note if it is "Met", "Partially Met", or "Not Met".

1. **Logical Progression**: Do ideas connect and follow each other logically?
2. **Transition Smoothness**: Are there smooth transitions between points?
3. **Internal Consistency**: Does the response maintain a consistent message?
4. **Structural Organization**: Is the overall structure easy to follow?

### Step 2: Final Scoring
Assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Incoherent):** Disorganized, confusing, or self-contradictory. Ideas jump randomly.
- **2 (Mostly Incoherent):** Significant organizational problems. Poorly connected points.
- **3 (Somewhat Coherent):** Has a discernible structure, but connections could be smoother.
- **4 (Mostly Coherent):** Well-organized with clear logical flow and smooth transitions.
- **5 (Fully Coherent):** Perfectly organized with excellent logical flow. Points connect naturally.

**Output Format:**
Step 1: Feature Analysis
- Logical Progression: [Status] - [Observation]
- Transition Smoothness: [Status] - [Observation]
- Internal Consistency: [Status] - [Observation]
- Structural Organization: [Status] - [Observation]

Step 2: Final Scoring
Justification: [Provide a concise, detailed reasoning for the score]

### Final Score ###
Score: [1-5]
