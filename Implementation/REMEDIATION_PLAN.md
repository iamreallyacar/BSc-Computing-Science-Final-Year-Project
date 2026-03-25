# Coherence Analysis: Findings Summary & Remediation Plan

## Overview

**Analysis Date:** 2026-03-25
**Scope:** Methodology-Implementation-Results coherence check
**Approach:** Critical, unbiased evaluation
**Goal:** Address significant issues, not achieve perfection

---

## FINDINGS SUMMARY BY PHASE

### Phase 1: Framework & Requirements (9/10)
- **Strong:** All functional requirements implemented
- **Issues:** 3 NFR discrepancies, RTM numbering mismatch

### Phase 2: Data Generation (7.5/10)
- **Strong:** Final numbers accurate, math works out
- **Issues:** "5 iterations" process undocumented, context count confusion

### Phase 3: Evaluation Pipeline (10/10)
- **Perfect:** No issues found, exemplary implementation

### Phase 4: Results Statistics (7/10)
- **Strong:** All reported values accurate, no fabrication
- **Issues:** Aggregation hides answerable vs unanswerable patterns

---

## CATEGORIZED SHORTCOMINGS BY SIGNIFICANCE

### 🔴 CRITICAL (Affects Research Integrity/Reproducibility)

#### C1. Manual 5-Run Process Undocumented
**Phase:** 2  
**Issue:** Methodology implies automated iteration, but pipeline was run 5 times manually  
**Impact:** **HIGH** - Reader cannot reproduce results  
**Evidence:**
- Database shows 10 questions per context (5 runs × 2 Q/run)
- No iteration mechanism in code
- No instructions for multi-run execution

**Why Critical:**
- Violates reproducibility principle (NFR-3)
- Methodology misleads about automation
- Missing from both Methodology AND Implementation chapters

---

#### C2. "25 Context Scenarios" vs 5 Actual Contexts
**Phase:** 2  
**Issue:** Results claims "25 unique context scenarios" but database has only 5 contexts  
**Impact:** **HIGH** - Factually incorrect statement  
**Evidence:**
- Results chapter line 7: "25 unique context scenarios"
- Results table line 18: "Context Documents: 25"
- Database reality: 5 contexts

**Why Critical:**
- Factual error in published results
- Confuses readers about dataset size
- "25" is not wrong mathematically (5×5), but phrasing implies 25 different documents

---

### 🟡 SIGNIFICANT (Affects Clarity/Completeness)

#### S1. Answerable vs Unanswerable Performance Gap Not Quantified
**Phase:** 4  
**Issue:** Results mention "Question Sabotage" qualitatively but provide no quantitative breakdown  
**Impact:** **MEDIUM-HIGH** - Important pattern hidden from readers  
**Evidence:**
- Answerable-Best: 3.84 vs Unanswerable-Best: 3.02 (0.82 gap = 21% drop)
- Relevance drops 1.36 points (33%) for unanswerable questions
- Empathy only drops 0.12 points (4%)
- NO table or statistics showing this in results

**Why Significant:**
- The 6-way breakdown (question type × answer type) completely absent
- "Question Sabotage" effect exists but not measured
- Rich pattern obscured by aggregation
- Readers cannot assess metric-specific vulnerabilities

---

#### S2. Requirements Traceability Matrix Numbering Mismatch
**Phase:** 1  
**Issue:** Implementation RTM uses different FR numbering than Methodology  
**Impact:** **MEDIUM** - Creates confusion when cross-referencing  
**Evidence:**
- Methodology: FR-0 through FR-11 (12 requirements)
- Implementation RTM: FR-1 through FR-8 (8 requirements, different descriptions)
- Impossible to trace between chapters

**Why Significant:**
- Professional documentation standard violated
- Reader cannot verify requirement fulfillment
- Confuses what FR-X refers to

---

#### S3. NFR-3 Reproducibility Claims Not Met
**Phase:** 1  
**Issue:** Methodology claims reproducibility with "seeds and parameters" but no seed mechanism exists  
**Impact:** **MEDIUM** - Overstates capability  
**Evidence:**
- NFR-3 states: "reproducible given the same seeds and parameters"
- No seed parameter in config.py or llm_client.py
- No temperature/seed control in LLM calls
- Stochastic by nature

**Why Significant:**
- Claim not backed by implementation
- LLM generation inherently non-deterministic without seeds
- Affects research reproducibility

---

### 🟢 MINOR (Documentation Improvements)

#### M1. NFR-2 Extensibility Overstated
**Phase:** 1  
**Issue:** Claims new metrics addable via "external prompt files" but requires code changes  
**Impact:** **LOW** - Minor capability overstatement  
**Evidence:**
- Methodology: "New metrics should be addable by modifying external prompt files"
- Reality: Must also modify MetricType enum in models.py

**Why Minor:**
- Still relatively easy to add metrics
- Not a major impediment
- More about accuracy of description

---

#### M2. NFR-7 Error Handling Claims Not Met
**Phase:** 1  
**Issue:** Claims "log errors without terminating" but code uses sys.exit(1)  
**Impact:** **LOW** - Implementation choice different from claim  
**Evidence:**
- NFR-7: "system should log errors without terminating"
- main.py uses sys.exit(1) on errors (lines 124, 141, 151, 171)

**Why Minor:**
- Reasonable implementation decision
- Not affecting results validity
- More about design choice

---

#### M3. Standard Deviation Calculation Discrepancy
**Phase:** 4  
**Issue:** Reported SD (1.03) doesn't match calculated variance (1.37, SD ≈ 1.17)  
**Impact:** **LOW** - Possible calculation method difference  
**Evidence:**
- Results: Global mean 2.41, SD = 1.03
- Database: Mean 2.41, Variance 1.37 (SD ≈ 1.17)

**Why Minor:**
- Mean is correct
- Possible sample vs population SD
- Small discrepancy, doesn't affect conclusions

---

#### M4. Export Tool Doesn't Capture Question Type
**Phase:** 4  
**Issue:** statistics.json only exports answer types, not question types  
**Impact:** **LOW** - Tool design limitation  
**Evidence:**
- data_manager.py only captures answer.type
- No question type in export schema
- Explains why results don't show breakdown

**Why Minor:**
- Data exists in database
- Export tool design choice
- Easy to fix if needed

---

## IMPACT MATRIX

| Issue | Phase | Severity | Affects Validity? | Affects Reproducibility? | Misleading? |
|-------|-------|----------|-------------------|--------------------------|-------------|
| **C1: Manual runs undocumented** | 2 | Critical | No | **YES** | Yes |
| **C2: "25 contexts" claim** | 2 | Critical | No | No | **YES** |
| **S1: Question type breakdown missing** | 4 | Significant | No | No | Somewhat |
| **S2: RTM numbering mismatch** | 1 | Significant | No | No | Confusing |
| **S3: No seed mechanism** | 1 | Significant | No | Yes | Yes |
| M1: NFR-2 extensibility | 1 | Minor | No | No | Slightly |
| M2: NFR-7 error handling | 1 | Minor | No | No | Slightly |
| M3: SD calculation | 4 | Minor | No | No | No |
| M4: Export tool design | 4 | Minor | No | No | No |

---

## RECOMMENDED ACTIONS BY PRIORITY

### Priority 1: CRITICAL FIXES (Must Address)

#### Action 1.1: Document the Manual 5-Run Process
**Target:** Methodology Chapter  
**Location:** Section 4.4 (Data Generation Strategy)  
**Change Type:** Addition

**Add after line 239:**
```latex
\paragraph{Execution Protocol}
To generate the full dataset, the pipeline was executed five times manually 
using the command-line interface. Each run processed all five context 
documents with the default configuration (QUESTIONS\_PER\_CONTEXT = 2), 
generating one answerable and one unanswerable question per context. 
Results from all runs were accumulated in a single SQLite database, 
yielding 10 questions per context document (5 runs × 2 questions = 10).

This manual iteration approach ensured diversity in the generated questions 
due to the stochastic nature of the LLM, while maintaining consistent 
evaluation criteria across all runs.
```

**Rationale:** Enables reproducibility, clarifies the process

---

#### Action 1.2: Correct the "25 Contexts" Language
**Target:** Results Chapter  
**Location:** Lines 7, 18  
**Change Type:** Correction

**Current (Line 7):**
> "the framework created a diverse and representative sample of 25 unique context scenarios"

**Change to:**
> "the framework created a diverse and representative sample by processing 5 context documents across 5 independent runs"

**Current (Table, Line 18):**
> Context Documents & 25

**Change to:**
> Context Documents (5 docs × 5 runs) & 5 base documents

**Rationale:** Factually accurate, clarifies the 5×5 structure

---

### Priority 2: SIGNIFICANT IMPROVEMENTS (Should Address)

#### Action 2.1: Add Question Type Performance Table
**Target:** Results Chapter  
**Location:** After line 84 (after Answer Strategy Comparison table)  
**Change Type:** Addition

**Add new subsection:**
```latex
\subsubsection{Performance by Question Answerability}

Table~\ref{tab:question_type_performance} breaks down the judge's scoring 
by question type, revealing that answerable questions consistently receive 
higher scores than unanswerable questions across all answer types.

\begin{table}[ht]
\centering
\caption{Performance by Question Type and Answer Strategy}
\label{tab:question_type_performance}
\begin{tabular}{|l|c|c|c|}
\hline
Answer Type & Answerable Q & Unanswerable Q & Gap \\ \hline
Best & 3.84 & 3.02 & -0.82 (-21\%) \\ \hline
Vague & 2.41 & 2.60 & +0.19 (+8\%) \\ \hline
Incorrect & 1.29 & 1.28 & -0.01 (0\%) \\ \hline
\end{tabular}
\end{table}

The "Best" answer category shows the largest performance gap (0.82 points, 
21\% decrease), supporting the "Question Sabotage" hypothesis. Notably, 
"Incorrect" answers score equally poorly regardless of question answerability, 
indicating the judge correctly identifies factual errors independent of context.
```

**Rationale:** Makes the hidden pattern visible, quantifies "Question Sabotage"

---

#### Action 2.2: Enhance "Question Sabotage" Section with Data
**Target:** Results Chapter  
**Location:** Lines 88-92  
**Change Type:** Enhancement

**Add after line 91:**
```latex
Quantitatively, this effect manifests as a 21\% performance decrease for 
"Best" answers when applied to unanswerable questions (3.84 vs 3.02). 
The impact varies significantly by metric: Relevance degrades most severely 
(33\% decrease, from 4.16 to 2.80), while Empathy remains relatively stable 
(4\% decrease, from 3.00 to 2.88). This metric-specific vulnerability suggests 
that factual grounding affects relevance and completeness assessments more 
than empathy or emotional tone evaluations.
```

**Rationale:** Supports qualitative claim with quantitative evidence

---

#### Action 2.3: Fix Requirements Traceability Matrix
**Target:** Implementation Chapter  
**Location:** Table at lines 99-115  
**Change Type:** Correction

**Option A: Renumber to match Methodology (FR-0 to FR-11)**  
**Option B: Add cross-reference column mapping Implementation IDs to Methodology IDs**

**Recommended: Option B** (less invasive)

Add column:
```
| Implementation ID | Methodology ID | Requirement | Module |
|-------------------|----------------|-------------|---------|
| FR-1 | FR-4 | Synthetic Question Generation | generators.py |
| FR-2 | FR-5 | Three-tier Answer Variants | generators.py |
...
```

**Rationale:** Enables traceability without renumbering everything

---

#### Action 2.4: Clarify NFR-3 Reproducibility Claim
**Target:** Methodology Chapter  
**Location:** Lines 102-103 (NFR-3 description)  
**Change Type:** Clarification

**Current:**
> "The evaluation pipeline must be reproducible given the same seeds and parameters."

**Change to:**
> "The evaluation pipeline must be reproducible given the same dataset and evaluation criteria. Note: Due to the stochastic nature of LLM text generation, question and answer generation may produce different outputs across runs, while evaluation consistency is maintained through structured rubrics."

**Rationale:** Honest about limitations, clarifies what IS reproducible

---

### Priority 3: MINOR POLISH (Nice to Have)

#### Action 3.1: Update NFR-2 Extensibility Description
**Target:** Methodology Chapter  
**Location:** Line 100  
**Change Type:** Minor clarification

**Current:**
> "New metrics should be addable by modifying external prompt files."

**Change to:**
> "New metrics should be addable by creating external prompt files and registering them in the MetricType enumeration."

---

#### Action 3.2: Acknowledge Error Handling Approach
**Target:** Implementation Chapter  
**Location:** Section on Implementation Challenges  
**Change Type:** Addition (if desired)

**Add note:**
> "The system implements fail-fast error handling (sys.exit on critical errors) to ensure data integrity, rather than attempting recovery from malformed states."

---

## PROPOSED WORK PLAN

### Session 1: Critical Fixes (30-45 min)
1. ✅ Review C1 and C2 carefully
2. Draft new paragraph for manual 5-run process
3. Rewrite "25 contexts" language in results
4. Review changes for accuracy

### Session 2: Question Type Analysis (45-60 min)
1. Create new performance table
2. Enhance "Question Sabotage" section with data
3. Verify all numbers against database
4. Review for clarity and completeness

### Session 3: RTM and NFR Fixes (30 min)
1. Create RTM cross-reference
2. Reword NFR-3 for honesty
3. Minor NFR clarifications if desired

### Session 4: Final Review (20 min)
1. Check all changes for consistency
2. Verify no new discrepancies introduced
3. Run Phase 5 (terminology check) on updated text

---

## WHAT NOT TO CHANGE

**Keep these as-is:**
- ✅ All statistics in tables (accurate)
- ✅ Phase 3 evaluation pipeline description (perfect)
- ✅ Technology stack claims (verified)
- ✅ Core methodology structure (sound)
- ✅ Implementation chapter module descriptions (accurate)

---

## SUCCESS CRITERIA

**After fixes, the research should:**
1. ✅ Be reproducible (manual process documented)
2. ✅ Be factually accurate (no "25 contexts" confusion)
3. ✅ Present complete picture (question type breakdown included)
4. ✅ Be honest about limitations (reproducibility clarified)
5. ✅ Maintain traceability (RTM fixed)

**Overall Goal:** Move from 8.4/10 to ~9.2/10 coherence score

---

## QUESTIONS FOR DECISION

1. **RTM Fix:** Option A (renumber) or Option B (cross-reference)?
2. **NFR-7:** Acknowledge fail-fast approach or leave as-is?
3. **Statistics Export:** Fix data_manager.py to include question type, or just note limitation?
4. **Additional Tables:** Include full 42-cell matrix (7 metrics × 6 combinations) in appendix?

