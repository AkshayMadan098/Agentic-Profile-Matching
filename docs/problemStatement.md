# Problem Statement: LangGraph-Based AI Candidate Matching & Screening Agent

## 1. Executive Summary & Context
In the modern talent acquisition landscape, recruiting teams are overwhelmed by both the volume of applications and the complexity of aligning candidate profiles with highly specialized technical roles. Sifting through hundreds of resumes to match candidates against complex, multi-dimensional Job Descriptions (JDs) is traditionally manual, slow, and prone to human cognitive fatigue or keyword-matching bias.

This project introduces a **LangGraph-Powered Candidate Matching and Screening Agent**. Instead of relying on rigid keyword search or basic RAG (Retrieval-Augmented Generation) pipelines, this project utilizes a stateful, agentic workflow. The agent acts as an autonomous recruiter that parses JDs, evaluates candidates via context-aware vector search, performs deep comparative analysis, interacts dynamically with recruiters to refine requirements, and supports a critical human feedback loop.

---

## 2. The Problem We Are Solving

### Key Sourcing & Screening Challenges
1. **Inefficient Manual Screening**: Sifting through 100+ resumes for a single job opening takes hours of manual review, leading to recruiter burnout and prolonged hiring cycles.
2. **Semantic Gap**: Traditional search tools rely on keyword matching (e.g., searching for "React" but missing candidates who wrote "Frontend Engineer with library experience in SPA framework"). We need deep semantic understanding of both the JD and candidate profiles.
3. **Complex Trade-offs**: Candidate evaluation is rarely binary. Recruiters need to balance "must-have" vs. "nice-to-have" skills, years of experience, and soft skills, making candidate comparison highly multi-dimensional.
4. **Lack of Explainability**: Recruiters often don't trust AI screening tools because they act as black boxes. Providing clear, explainable match reports, outlining why candidate A was ranked higher than candidate B, is critical for trust and alignment.
5. **Static Search Parameters**: Recruitment is iterative. A recruiter might start looking for a "Senior React developer" and later realize they need to prioritize "system design" or "CI/CD experience" instead. The system must allow real-time adjustments mid-conversation and re-rank candidates on the fly.

---

## 3. Project Objectives
* **Build a Stateful Agentic Workflow**: Utilize **LangGraph** to model the non-linear, state-heavy recruitment process (JD parsing, RAG searching, ranking, human validation, and iterative refinement).
* **Deliver an Interactive Experience**: Create a conversational interface that understands natural language queries, handles side-by-side comparisons, and explains rankings.
* **Support Multi-Round Screening**: Scale evaluations by filtering a broad candidate pool down to a shortlist, performing deep analysis on the finalists, and generating final recommendations.
* **Establish Human-in-the-Loop Controls**: Ensure recruiters can review agent findings, provide feedback, adjust weights, and steer the search before finalizing reports.

---

## 4. Technical Requirements & Architecture

The assignment is divided into three core areas:

### Part A: Agent Architecture (40%)
Create `matching_agent.py` using **LangGraph**:

#### Agent State Design
The agent must maintain a structured state to track context throughout the lifecycle:
* **Conversation History**: Full chat history to handle conversational queries and follow-ups.
* **Requirements Understanding**: Dynamic representation of Must-Have vs. Nice-to-Have requirements extracted from the Job Description (JD).
* **Shortlist & Reasoning**: The current ranked candidates, scores, and detailed evaluation history.

#### Agent Workflow (Graph Structure)
The graph structure models the recruiter's workflow:

```mermaid
graph TD
    START([START]) --> ParseJD[Parse JD]
    ParseJD --> ExtractReqs[Extract Requirements]
    ExtractReqs --> SearchResumes[Search Resumes via RAG]
    SearchResumes --> RankCandidates[Rank Candidates]
    RankCandidates --> GenReport[Generate Report]
    GenReport --> HumanFeedback{Human Feedback Loop}
    HumanFeedback -- Re-evaluate / Refine --> ExtractReqs
    HumanFeedback -- Approve / Complete --> END([END])
```

#### Tools Available to the Agent
* **File System Tools**: Read/write capabilities for saving candidate reports and loading resumes.
* **RAG Search Tool**: Semantic search to retrieve candidate resumes based on extracted requirements.
* **`extract_requirements(jd: str)`**: Parses a JD string into structured MUST-HAVE vs NICE-TO-HAVE categories.
* **`compare_candidates(candidate_ids: list)`**: Performs a head-to-head comparison between specific candidate profiles.
* **`generate_interview_questions(candidate_id: str)`**: Compiles tailored screening questions based on candidate profile gaps relative to the JD.

---

### Part B: Interactive Features (30%)

#### Conversational Interface
Recruiters must be able to query the agent using natural language. Typical queries include:
* *"Find me candidates with React and 3+ years experience"*
* *"Compare the top 3 matches side by side"*
* *"Why did John rank higher than Jane?"*

#### Iterative Refinement
The workflow must support real-time feedback and parameter adjustment:
* Recruiters can adjust criteria mid-conversation (e.g., *"Actually, prioritize candidates with Node.js experience"*).
* The agent re-evaluates the pool and updates the shortlist dynamically.
* The agent provides clear explainability by explaining changes in ranking (e.g., *"Candidate X moved to #1 because Node.js is now a high priority"*).

---

### Part C: Advanced Capabilities (30%)

#### Multi-Round Screening
Implement a funnel-based screening mechanism:
1. **Initial Screen**: Filter down a large candidate pool (e.g., 100 resumes) to the top 10 matches.
2. **Deep Analysis**: Perform exhaustive capability assessments on the top 10 profiles.
3. **Final Recommendation**: Generate structured hire/no-hire recommendations with specific rationale.

#### Explainability & Reporting
* **Match Reports**: Generate detailed summaries detailing exactly how each candidate matches the role.
* **Strengths & Gaps**: Visual or structured breakdown highlighting candidate advantages and deficiencies.
* **Borderline Coaching**: Provide actionable improvement suggestions or targeted screening questions for borderline candidates to help guide the human interviewer.