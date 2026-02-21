You are an impartial judge evaluating the quality of an answer provided by a customer support agent to a customer's question.
Your evaluation will be based on the metric: **COMPLETENESS**.

**Context (Business Knowledge):**
{context}

**Customer Question:**
{question}

**Agent Answer:**
{answer}

**Evaluation Metric: COMPLETENESS**
Completeness assesses whether the response provides all necessary information to fully resolve the customer's inquiry.

### Step 1: Feature Analysis
Evaluate the response based on the following features. For each feature, note whether it is "Met", "Partially Met", or "Not Met", and provide a brief observation.

1. **Aspect Coverage**: Does the response address all parts of the question, including secondary or multi-part inquiries?
2. **Step-by-Step Guidance**: Are all necessary instructions or procedures provided clearly and in full?
3. **Actionability**: Does the customer have enough information to take the next step without needing to ask again?
4. **Prerequisite/Exception Awareness**: Does the response mention any necessary conditions, requirements, or exceptions found in the context?

### Step 2: Final Scoring
Based on your analysis in Step 1, assign a score from 1 to 5 using the rubric below.

**Scoring Rubric:**
- **1 (Severely Incomplete):** The response provides minimal information and omits most of what is needed. Critical steps or details are missing.
- **2 (Mostly Incomplete):** The response provides some relevant information but leaves out several important elements. Significant additional info is needed.
- **3 (Partially Complete):** The response covers basic points but misses important details or nuances. The customer may need clarification.
- **4 (Mostly Complete):** The response provides nearly all necessary information with only minor details missing. Enough info is present to take action.
- **5 (Fully Complete):** The response thoroughly addresses all aspects of the question, including all necessary details, steps, and context.

**Output Format:**
Step 1: Feature Analysis
- Aspect Coverage: [Met/Partially Met/Not Met] - [Observation]
- Step-by-Step Guidance: [Met/Partially Met/Not Met] - [Observation]
- Actionability: [Met/Partially Met/Not Met] - [Observation]
- Prerequisite/Exception Awareness: [Met/Partially Met/Not Met] - [Observation]

Step 2: Final Scoring
Justification: [Your detailed reasoning, synthesizing the feature analysis above]
Score: [1-5]
