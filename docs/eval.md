# Evaluation Criteria (Phase-Wise Verification)

This document provides structured evaluation criteria, testing metrics, and verification steps for each implementation phase of the Candidate Matching and Screening Agent.

---

## Phase 1: Ingestion, Parsers & Database Setup

### 1. Core Verification Objective
Ensure all candidate resume files (PDF, Text, Markdown) are correctly parsed, converted into vector representations, and indexed within the local vector database without data loss.

### 2. Evaluation Metrics
* **Parsing Success Rate**: 100% of readable PDFs/Text documents in `data/resumes/` must be ingested.
* **Extraction Fidelity**: Extracted plain text must capture key structural tokens (e.g. name, contact, skills).
* **Retrieval Query Latency**: Retrieval queries on the vector database must return results in under 500ms.

### 3. Verification Test Scenario
* **Input**: Place three resumes in `data/resumes/`:
  1. `alex.pdf` (frontend experience, React expert)
  2. `bob.txt` (backend experience, Python expert)
  3. `charlie.md` (DevOps experience, Kubernetes & AWS)
* **Test Command**: Run a RAG test script:
  ```bash
  python src/database/vector_store.py --query "React Frontend Developer"
  ```
* **Expected Output**: Alex's resume is returned as the highest similarity match (top hit).

---

## Phase 2: Core Agent Framework & Graph Orchestration

### 2. Core Verification Objective
Verify that the LangGraph workflow compiles, handles state transitions correctly, and completes execution without exceptions.

### 2. Evaluation Metrics
* **Graph Compilation**: Zero runtime errors during `graph.compile()`.
* **State Persistence**: State updates flow correctly across nodes (e.g. parsed JD in `ParseJD` is accessible by `SearchResumes`).
* **Output File Creation**: A markdown report must be written to `data/outputs/` upon workflow completion.

### 3. Verification Test Scenario
* **Input**: Feed a basic JD string: *"We need a React developer with 3 years of experience."*
* **Test Command**: Run the compiled workflow in dry-run mode:
  ```bash
  python src/agent/graph.py --test-jd "We need a React developer with 3 years of experience."
  ```
* **Expected Output**:
  * Node trace: `START` $\rightarrow$ `ParseJD` $\rightarrow$ `SearchResumes` $\rightarrow$ `RankCandidates` $\rightarrow$ `GenerateReport` $\rightarrow$ `END`.
  * A markdown report containing at least Alex (the React developer matched from database) listed in the shortlist.

---

## Phase 3: Specialized Agent Tools

### 3. Core Verification Objective
Evaluate the accuracy and structure of the customized agent tools (`extract_requirements`, `compare_candidates`, `generate_interview_questions`).

### 2. Evaluation Metrics
* **Extraction Precision**: Must-have vs nice-to-have parsing should align with job specifications.
* **Structured Output Integrity**: Comparison tool must generate structured JSON or a clean Markdown matrix.
* **Question Relevance**: Generated questions must directly target candidate gaps relative to the JD requirements.

### 3. Verification Test Scenario
* **Inputs**:
  * Job Description requiring React, TypeScript (Must-Have), and AWS (Nice-to-Have).
  * Candidate Alex (React expert, lacks AWS) and candidate Charlie (AWS expert, lacks React).
* **Test Commands**:
  ```bash
  python src/tools/extraction.py --test-jd "..."
  python src/tools/evaluation.py --compare "alex_id,charlie_id"
  python src/tools/evaluation.py --questions "alex_id"
  ```
* **Expected Output**:
  * `extract_requirements`: React and TypeScript under MUST-HAVE, AWS under NICE-TO-HAVE.
  * `compare_candidates`: Markdown grid showing Alex matching frontend criteria and Charlie matching cloud criteria.
  * `generate_interview_questions`: Alex is asked questions specifically about AWS (e.g., *"How do you deploy frontend apps using AWS services?"*).

---

## Phase 4: Conversational Loop & Dynamic Re-ranking

### 4. Core Verification Objective
Confirm that the conversational UI supports checkpoint saving, interrupts on user feedback, updates criteria, and re-ranks candidates on-the-fly.

### 2. Evaluation Metrics
* **State Checkpoint Persistence**: State must persist across user interaction boundaries.
* **Refinement Re-ranking Accuracy**: Re-ranking must reflect updated requirements (e.g. Node.js moves candidate Bob to top position).
* **Explainability Score**: Explainability outputs must detail the exact shift in rankings.

### 3. Verification Test Scenario
* **Input Sequence in CLI**:
  1. Input JD: *"Frontend Engineer. Required: React. Nice to have: Node.js"*
     * *Shortlist output*: Alex is #1.
  2. Input feedback: *"Actually, change the requirements: Node.js is now a Must-Have."*
* **Expected Output**:
  * The agent re-runs `RankCandidates`.
  * Candidate Bob (who has Python & Node.js but less React) moves above candidates who have only React.
  * The agent outputs: *"Ranking updated. Bob is now ranked #1 because Node.js was upgraded to a MUST-HAVE skill, overriding Alex's frontend-only score."*

---

## Phase 5: Advanced Screening & Polish

### 5. Core Verification Objective
Validate funnel-based screening functionality, final recommendation formatting, and end-to-end user experience.

### 2. Evaluation Metrics
* **Funnel Efficiency**: Funnel logic must filter candidate pool correctly (e.g. 100 $\rightarrow$ 10 $\rightarrow$ 3 shortlist).
* **Markdown Standard Compliance**: Generated reports must render perfectly in Markdown viewers (no broken links, broken grids, or unclosed HTML tags).
* **Recommendation Correctness**: Borderline candidates must receive constructive recommendations rather than binary rejections.

### 3. Verification Test Scenario
* **Input**: Place 15 candidate resumes in `data/resumes/`. Run main script with a Fullstack JD.
* **Test Command**: Run final end-to-end recruitment script:
  ```bash
  python src/main.py --jd-file data/jd_fullstack.txt --output data/outputs/final_shortlist.md
  ```
* **Expected Output**:
  * The script outputs a report in `data/outputs/final_shortlist.md`.
  * The report includes:
    * A summary matching grid.
    * Strengths/Gaps list for each of the top 3 shortlist candidates.
    * A list of customized interview screening questions.
    * Explicit "Coaching tips" for borderline candidates.
