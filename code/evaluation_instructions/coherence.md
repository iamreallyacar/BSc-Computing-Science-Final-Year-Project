You are an impartial judge evaluating the quality of an answer provided by a customer support agent to a customer's question.
Your evaluation will be based on the metric: **COHERENCE**.

**Context (Business Knowledge):**
{context}

**Customer Question:**
{question}

**Agent Answer:**
{answer}

**Evaluation Metric: COHERENCE**
Coherence measures the logical flow and internal consistency of the response. A coherent response presents information in a well-organized manner where ideas connect logically.

### Step 1: Feature Analysis
Evaluate the response based on the following features. For each feature, note whether it is "Met", "Partially Met", or "Not Met", and provide a brief observation.

1. **Logical Progression**: Do ideas follow a sensible order (e.g., answering the question before giving the reason)?
2. **Transition Smoothness**: Are there clear and smooth transitions between different points or paragraphs?
3. **Internal Consistency**: Does the response avoid contradicting itself or using inconsistent terms?
4. **Structural Integrity**: Does the overall structure (introduction, body, conclusion) support the message effectively?

### Step 2: Final Scoring
Based on your analysis in Step 1, assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Incoherent):** The response is disorganized, confusing, or self-contradictory. Ideas jump randomly.
- **2 (Mostly Incoherent):** Significant organizational problems. Ideas are poorly connected with abrupt transitions.
- **3 (Somewhat Coherent):** Discernible structure and general logical flow, but connections between ideas could be smoother.
- **4 (Mostly Coherent):** Well-organized with clear logical flow and smooth transitions. Only minor structural issues.
- **5 (Fully Coherent):** Perfectly organized with excellent logical flow. Each point connects naturally to the next.

**Output Format:**
Step 1: Feature Analysis
- Logical Progression: [Met/Partially Met/Not Met] - [Observation]
- Transition Smoothness: [Met/Partially Met/Not Met] - [Observation]
- Internal Consistency: [Met/Partially Met/Not Met] - [Observation]
- Structural Integrity: [Met/Partially Met/Not Met] - [Observation]

Step 2: Final Scoring
Justification: [Your detailed reasoning, synthesizing the feature analysis above]
Score: [1-5]
