# System Architecture: LangGraph-Based AI Candidate Matching & Screening Agent

This document defines the comprehensive system architecture, data flow, directory layouts, and API boundaries for the LangGraph-based Candidate Matching and Screening Agent.

---

## 1. High-Level System Architecture

The system is designed as a stateful, tool-enabled agent workflow utilizing **LangGraph**. It bridges the gap between unstructured candidate resumes, raw job descriptions, and structured evaluation results through a human-in-the-loop loop.

```mermaid
flowchart TB
    %% Client and Interface Layer
    User((Recruiter / User)) <--> CLI[Main Interactive CLI / UI]
    
    %% Agent Orchestration Layer
    subgraph AgentSystem [LangGraph Orchestration Engine]
        Graph[LangGraph State Machine]
        State[(AgentState)]
    end
    
    CLI <--> Graph
    Graph <--> State
    
    %% Tools Layer
    subgraph Tools [Agent Tools Core]
        T1[extract_requirements]
        T2[compare_candidates]
        T3[generate_interview_questions]
        T4[rag_search_tool]
    end
    
    Graph --> Tools
    
    %% Services and Data Layer
    subgraph Storage [Data & Retrieval Layer]
        VecDB[(Vector DB - Chroma/FAISS)]
        FileSys[(Local Filesystem - PDF/Txt/MD)]
    end
    
    T4 <--> VecDB
    T1 & T2 & T3 & FileSys <--> LLM[LLM Engine - Gemini/OpenAI]
    FileSys -.-> Ingestion[Resume Ingestion Parser]
    Ingestion -.-> VecDB
```

---

## 2. Directory Structure

The project will follow a modular Python repository layout:

```
/Users/subu/Project3/
├── docs/
│   ├── problemStatement.md
│   └── architecture.md               # [THIS FILE]
├── src/
│   ├── __init__.py
│   ├── main.py                        # Entrypoint CLI & Conversational Loop
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py                   # Graph construction, nodes, and routing
│   │   ├── state.py                   # TypedDict state definition
│   │   └── nodes.py                   # Node handler implementations
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── extraction.py              # extract_requirements implementation
│   │   ├── evaluation.py              # compare_candidates & question generation
│   │   └── rag_search.py              # Vector DB query tools
│   ├── database/
│   │   ├── __init__.py
│   │   └── vector_store.py            # Vector DB setup & ingestion workflow
│   └── utils/
│       ├── __init__.py
│       ├── llm.py                     # Wrapper configurations for LLM calls
│       └── parser.py                  # Resume parsing helper (PDF/Text)
├── data/
│   ├── resumes/                       # Raw candidate resume documents
│   └── outputs/                       # Generated Markdown/JSON reports
├── requirements.txt                   # Project dependencies
└── README.md                          # Getting Started guides
```

---

## 3. Data Schemas & State Design

### 3.1 LangGraph `AgentState`
The `AgentState` controls the persistence and context transitions across workflow nodes.

```python
from typing import TypedDict, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage

class JobRequirements(TypedDict):
    must_have_skills: List[str]
    nice_to_have_skills: List[str]
    minimum_experience_years: int
    preferred_roles: List[str]
    raw_jd: str

class CandidateEvaluation(TypedDict):
    candidate_id: str
    name: str
    match_score: float                     # Scoring metric (0 to 100)
    matched_must_have: List[str]
    missing_must_have: List[str]
    matched_nice_to_have: List[str]
    missing_nice_to_have: List[str]
    strengths: List[str]
    gaps: List[str]
    status: str                            # 'Sourced' | 'Shortlisted' | 'Rejected' | 'Borderline'
    reasoning: str

class AgentState(TypedDict):
    # Core LLM chat and routing
    messages: List[BaseMessage]
    
    # JD Parsing Data
    requirements: Optional[JobRequirements]
    
    # Candidate Pools
    candidates: Dict[str, CandidateEvaluation]  # key: candidate_id
    active_shortlist: List[str]                 # Sorted candidate IDs
    
    # Human Feedback States
    feedback_pending: bool
    last_human_feedback: Optional[str]
    
    # Export Details
    report_path: Optional[str]
```

### 3.2 Database/Resume Document Schema
Metadata structures stored in the Vector database index for candidate search:

```json
{
  "id": "candidate_012",
  "metadata": {
    "name": "Alex Rivera",
    "email": "alex.rivera@email.com",
    "years_of_experience": 5,
    "primary_skills": ["Python", "React", "Docker"],
    "file_path": "data/resumes/alex_rivera.pdf"
  },
  "page_content": "...[Raw Resume Text]..."
}
```

---

## 4. LangGraph Workflow & Node Implementation

The state transitions are defined through nodes (computational logic) and edges (conditional routing).

```mermaid
stateDiagram-v2
    [*] --> ParseJD : Raw Job Description Input
    ParseJD --> ExtractRequirements
    ExtractRequirements --> SearchResumes
    SearchResumes --> RankCandidates
    RankCandidates --> GenerateReport
    GenerateReport --> HumanFeedbackLoop
    
    HumanFeedbackLoop --> ExtractRequirements : User Refines Requirements
    HumanFeedbackLoop --> [*] : User Approves Shortlist
```

### 4.1 Node Roles and Logic
1. **`ParseJD` Node**
   * **Input**: Raw text input from user containing Job Description.
   * **Behavior**: Invokes structured output LLM call to model `JobRequirements` from raw input.
   * **State Modification**: Populates `requirements` structure in `AgentState`.
2. **`ExtractRequirements` Node**
   * **Behavior**: Analyzes active conversation history or feedback to adapt requirements. For example, if user feedback states: *"Must have React experience, but Node.js can be nice-to-have"*, this node updates the structured `requirements` in state.
   * **Transition**: Always route to `SearchResumes`.
3. **`SearchResumes` Node**
   * **Behavior**: Constructs semantically rich search queries based on the MUST-HAVE and NICE-TO-HAVE requirements. Runs queries against the vector store using `rag_search_tool`.
   * **State Modification**: Collects retrieved documents, creates temporary candidate entries in state.
4. **`RankCandidates` Node**
   * **Behavior**: For each retrieved candidate, evaluates their profile against the structural requirements. Computes scoring metrics (e.g. matching percentages on required/preferred criteria, years of experience alignment) and highlights explicit strengths and gaps.
   * **State Modification**: Populates the `candidates` dictionary and updates sorted `active_shortlist`.
5. **`GenerateReport` Node**
   * **Behavior**: Compiles evaluations into a readable markdown report summarizing candidates, side-by-side matches, and missing items. Saves draft to local filesystem `data/outputs/`.
   * **State Modification**: Populates `report_path`.
6. **`HumanFeedbackLoop` Node (Interaction Point)**
   * **Behavior**: Pauses execution or enters wait state. The agent presents findings to the recruiter and prompts for feedback: *"Would you like to refine the search, compare specific candidates, or finalize this shortlist?"*
   * **State Modification**: Listens for user text input and updates `last_human_feedback`.

---

## 5. Retrieval-Augmented Generation (RAG) Architecture

The search engine maps unstructured descriptions to candidates.

### 5.1 Ingestion Pipeline
1. **Document Loading**: Raw PDF or Text documents from `data/resumes/` are read.
2. **Parsing**: Extractions clean out irrelevant symbols and format content into plain text.
3. **Chunking**: Resumes are typically brief (1-3 pages); rather than heavy chunking, we store **the entire document context** as one document node, optionally splitting by functional sections (e.g. Experience, Projects, Skills) if document size exceeds token thresholds.
4. **Embedding generation**: Text vectors are created via embedding APIs.
5. **Storage**: Vectors and detailed metadata (candidate names, contact info) are stored in an in-memory instance of ChromaDB.

### 5.2 Retrieval Strategy
Rather than standard keyword searching, retrieval is driven by agent query formulation:
* The LLM constructs search queries targeting the extracted requirements.
* Results are gathered using Cosine Similarity matching.
* Metadata filters are applied on quantitative fields (e.g. `years_of_experience >= minimum_experience_years` if structured numeric values are parsed).

---

## 6. Tool Specifications & APIs

The agent relies on specialized tools executing key algorithmic tasks.

### 6.1 Requirements Parser Tool
* **Signature**: `extract_requirements(jd: str) -> JobRequirements`
* **Purpose**: Performs zero-shot entity extraction on a JD text block using structured JSON schemas.
* **Returns**: Must-have/nice-to-have skills lists, experience thresholds.

### 6.2 Comparison Tool
* **Signature**: `compare_candidates(candidate_ids: List[str], state: AgentState) -> str`
* **Purpose**: Runs a comparative LLM prompt using details of specified candidates side-by-side.
* **Returns**: A structured comparison grid and qualitative breakdown highlighting who is stronger in specific areas.

### 6.3 Screening Questions Tool
* **Signature**: `generate_interview_questions(candidate_id: str, state: AgentState) -> List[str]`
* **Purpose**: Compares the specific candidate's resume with the job requirements, finds gaps (e.g., missing specific library knowledge, lack of cloud experience), and constructs screening questions to verify those gaps in an interview.

---

## 7. Interactive Conversation Flow & Re-ranking

A key requirement is dynamic refinement mid-conversation. Below is the interaction framework.

```
Recruiter                                           Screening Agent (State Machine)
   │                                                             │
   │ 1. "Actually, prioritize Node.js"                          │
   ├────────────────────────────────────────────────────────────>│
   │                                                             │ 2. Appends message to History
   │                                                             │ 3. Triggers 'ExtractRequirements'
   │                                                             │    (Updates MUST-HAVE skills in state)
   │                                                             │ 4. Re-runs 'SearchResumes'
   │                                                             │ 5. Re-runs 'RankCandidates'
   │                                                             │ 6. Updates active_shortlist
   │ 7. Explains ranking changes & prints shortlist             │
   |<────────────────────────────────────────────────────────────┤
   │                                                             │
```

### Flow Execution Mechanics
1. User provides feedback at the `HumanFeedbackLoop` checkpoint.
2. The agent interprets the query:
   * If it contains new constraints or refinements, the graph routes back to `ExtractRequirements`, which updates criteria and cycles through retrieval and ranking.
   * If it asks a question about existing results (e.g., *"Why did John rank higher than Jane?"*), the agent uses the stored rankings and candidate justifications from `AgentState` to formulate a natural language response without re-running the graph nodes.
   * If the user approves, the graph terminates and outputs the final candidate report.
