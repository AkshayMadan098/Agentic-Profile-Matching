# Implementation Plan: LangGraph-Based AI Candidate Matching & Screening Agent

This document outlines the phase-wise implementation plan for building the Candidate Matching and Screening Agent. The phases are structured to establish foundational components first, followed by orchestration logic, advanced tool behaviors, interactive flows, and final system optimization.

---

## Roadmap Overview

```mermaid
gantt
    title Recruitment Agent Implementation Timeline
    dateFormat  YYYY-MM-DD
    section Phase 1: Ingestion
    Project Setup & Ingestion Pipeline    :active, p1, 2026-06-24, 4d
    section Phase 2: Orchestration
    Core LangGraph Framework              : p2, after p1, 5d
    section Phase 3: Tooling
    Specialized Agent Tools               : p3, after p2, 4d
    section Phase 4: UX & Flow
    Interactive Conversation Loop         : p4, after p3, 5d
    section Phase 5: Verification
    Advanced Screening & QA               : p5, after p4, 4d
```

---

## Phase 1: Ingestion, Parsers & Database Setup (Days 1–4)
* **Goal**: Establish the repository structure, implement parsing pipelines, and configure the local vector database.

### Tasks
1. **Initialize Workspace**:
   * Create the directory structure detailed in [architecture.md](file:///Users/subu/Project3/docs/architecture.md).
   * Create `requirements.txt` with dependencies (`langgraph`, `langchain`, `chromadb`, `pdfplumber`, `pydantic`, `openai`, `google-generativeai`).
2. **Implement Resume Parser (`src/utils/parser.py`)**:
   * Build utility functions to load and extract text from `.pdf`, `.txt`, and `.md` resumes.
   * Implement basic metadata extractor (e.g., attempt to parse name, email, phone numbers, and raw text blocks).
3. **Configure Vector Database (`src/database/vector_store.py`)**:
   * Initialize a local ChromaDB/FAISS instance in the project path.
   * Set up an ingestion routine that converts raw text into vector embeddings (using standard embedding API wrappers).
4. **Data Ingestion Script**:
   * Write a Python script to populate the database with a provided batch of resume documents.
   * Verify ingestion by performing a standard similarity query.

### Phase Deliverables
* Ingestion pipelines that load local resumes, parse texts, generate vector representations, and store them securely in the database.

---

## Phase 2: Core Agent Framework & Graph Orchestration (Days 5–9)
* **Goal**: Define the state schemas, implement the basic node handlers, and establish the baseline sequential graph workflow.

### Tasks
1. **Define State Structure (`src/agent/state.py`)**:
   * Code the `AgentState` TypedDict class containing fields for history, parsed criteria, candidate pools, and feedback flags.
2. **Implement Graph Nodes (`src/agent/nodes.py`)**:
   * `ParseJD`: Extracts JD parameters into structures.
   * `SearchResumes`: Generates queries and calls the vector search API.
   * `RankCandidates`: Computes similarity/experience alignment scores.
   * `GenerateReport`: Saves candidate shortlists to local output directories.
3. **Assemble the Graph Workflow (`src/agent/graph.py`)**:
   * Initialize a `StateGraph` instance.
   * Map nodes to handlers and wire default edges: `START` $\rightarrow$ `ParseJD` $\rightarrow$ `SearchResumes` $\rightarrow$ `RankCandidates` $\rightarrow$ `GenerateReport` $\rightarrow$ `END`.
4. **Integration Test Run**:
   * Run the graph using a mock Job Description to verify that the sequential flow executes, candidates are queried and ranked, and a baseline markdown report is successfully generated.

### Phase Deliverables
* A functioning LangGraph state machine executing candidate sourcing, ranking, and report generation in a single sequential sweep.

---

## Phase 3: Specialized Agent Tools (Days 10–13)
* **Goal**: Build and integrate the specialized tools required by the agent to perform advanced evaluations.

### Tasks
1. **Requirements Extraction Tool (`src/tools/extraction.py`)**:
   * Implement `extract_requirements(jd: str) -> JobRequirements` using structured output models to partition mandatory requirements vs nice-to-have items.
2. **Candidate Comparison Tool (`src/tools/evaluation.py`)**:
   * Implement `compare_candidates(candidate_ids: list)` to execute side-by-side LLM comparisons.
   * Set up evaluation prompts to highlight specific trade-offs (e.g. comparing years of experience vs framework depth).
3. **Interview Question Generator (`src/tools/evaluation.py`)**:
   * Implement `generate_interview_questions(candidate_id: str)` to produce tailored screening questions targeting identified gaps in a candidate's profile.
4. **Bind Tools to Graph**:
   * Register these tools within the agent runtime, allowing nodes (such as `RankCandidates` and `GenerateReport`) to leverage them dynamically during the graph execution.

### Phase Deliverables
* Functional tool modules capable of structured entity parsing, deep candidate comparison, and gap-based screening question generation.

---

## Phase 4: Conversational Loop & Dynamic Re-ranking (Days 14–18)
* **Goal**: Implement conversational query support, interactive human validation checkpoints, and real-time candidate re-ranking.

### Tasks
1. **Incorporate State Checkpoints**:
   * Add memory savers (e.g., `SqliteSaver`) to the LangGraph execution setup to maintain state across execution runs.
2. **Implement the Human Feedback Node**:
   * Define the interactive feedback node which intercepts state, requests human verification, and reads feedback.
3. **Build Interactive CLI Loop (`src/main.py`)**:
   * Create an interactive conversation loop where recruiters can enter natural language inputs.
   * Match user inputs:
     * *Refinements*: Route graph back to `ExtractRequirements` node to update search parameters and re-trigger search/ranking workflows.
     * *Questions/Comparisons*: Formulate immediate conversational answers directly using stored state details (e.g. using candidate summaries).
     * *Approvals*: Finalize workflow and exit graph.
4. **Implement ranking explainability**:
   * Write prompt templates explaining changes in candidate ranking when the requirements are altered mid-conversation.

### Phase Deliverables
* An interactive conversational CLI where recruiters can query candidate profiles, adjust job requirements dynamically, and watch the system update shortlist rankings on the fly.

---

## Phase 5: Advanced Screening, QA & Polish (Days 19–22)
* **Goal**: Add funnel-based multi-round screening capabilities, enrich reporting outputs, and run system validation tests.

### Tasks
1. **Multi-Round Funnel Logic**:
   * Code a funnel-filtering system:
     * Retrieve a large initial candidate pool (e.g., top 100 matching resumes).
     * Run lightweight heuristics to narrow down to top 10.
     * Execute deep LLM evaluations on the top 10 to establish the final shortlist and generate hire/no-hire recommendations.
2. **Format and Polish Reports**:
   * Enrich output reports with strengths/gaps grids, match summaries, and targeted interview questions.
   * Export reports cleanly as formatted Markdown files in `data/outputs/`.
3. **System Testing & Validation**:
   * Set up test cases: matching developers against distinct frontend, backend, and fullstack roles.
   * Verify system accuracy under dynamic changes (e.g., adding "Docker" as a must-have mid-chat).
4. **Deliver Getting Started Guides**:
   * Draft `README.md` containing run scripts, configuration guides, and environment setups.

### Phase Deliverables
* A production-ready AI Candidate Matching agent featuring multi-round screening, robust PDF/Text reports, and an interactive refinement loop.
