# LangGraph-Based AI Candidate Sourcing & Screening Agent

An intelligent, stateful AI recruitment sourcing assistant designed with **LangGraph**. The system ingests resumes, matches candidates semantically against Job Descriptions (JDs), ranks matches with explainable scoring heuristics, and provides an interactive conversational interface with human-in-the-loop controls.

---

## 1. System Architecture & Workflow

The architecture transitions from raw job description inputs to structured candidate ranking reports through a 3-stage screening funnel.

```mermaid
graph TD
    %% Funnel Sourcing Steps
    START([START]) --> ParseJD[1. Parse JD Node]
    ParseJD --> SearchResumes[2. Search Resumes Node]
    SearchResumes --> RankCandidates[3. Rank Candidates Node]
    RankCandidates --> GenReport[4. Generate Report Node]
    GenReport --> HumanFeedback{Human Feedback Loop}
    
    %% Feedback adjustments
    HumanFeedback -- Refine Stack / Update Weight --> ParseJD
    HumanFeedback -- Approve / Complete Shortlist --> END([END])
```

### Funnel Stages
1. **Broad Retrieval (First Stage)**: The vector database parses and extracts up to 20 candidate matches based on Job Description requirements.
2. **Funnel Filtering (Second Stage)**: Compares matches using fast keyword scoring, filtering down to the top 5 candidates.
3. **Deep Evaluation (Third Stage)**: Computes weighted match scores (MUST-HAVE skills = 70% weight, NICE-TO-HAVE skills = 30% weight) and checks experience tie-breakers, outputting final shortlists and targeted interview questions.

---

## 2. Directory Layout

```
/Users/subu/Project3/
├── docs/
│   ├── problemStatement.md      # Core project requirements and assignment brief
│   ├── architecture.md          # Architectural specifications and state definitions
│   ├── implementationPlan.md    # Development milestones and timelines
│   ├── edgecase.md              # Encodings, RAG loops and state edge cases
│   └── eval.md                  # Test validations and phase criteria
├── src/
│   ├── main.py                  # CLI Conversation loop entrypoint
│   ├── agent/
│   │   ├── state.py             # AgentState TypedDict variables
│   │   ├── nodes.py             # LangGraph state workflow node logic
│   │   └── graph.py             # Orchestrates graph bindings and MemorySaver compile
│   ├── tools/
│   │   ├── extraction.py        # Requirements extraction and refinement tools
│   │   └── evaluation.py        # Candidate side-by-side matrices and screening questions
│   └── utils/
│       ├── parser.py            # Resume parser (PDF, MD, Text)
│       └── generate_mock_resumes.py  # Script writing 20 mock resumes for testing
├── data/
│   ├── resumes/                 # Uploaded candidate resumes folder
│   ├── db/                      # Persistent Chroma SQLite database storage
│   └── outputs/                 # Sourced reports (report.md)
└── requirements.txt             # Project library dependencies
```

---

## 3. Installation & Getting Started

### Prerequisites
* Python 3.9+
* pip

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Populate Mock Database
Generate the 20-candidate evaluation pool and populate the database:
```bash
python3 src/utils/generate_mock_resumes.py
```

---

## 4. Execution Scripts

### 1. Run Automated Test Validation
Executes the target verification sequence (parses default JD, ranks top candidates, compares Alex Rivera and Bob Chen, refines search parameter to promote Node.js to MUST-HAVE, and calculates explainable re-ranking):
```bash
python3 src/main.py --test-mode
```

### 2. Run Interactive Recruiter CLI
Launch the interactive command loop to process custom JDs:
```bash
python3 src/main.py
```

### 3. Run FastAPI Web UI Dashboard
Start the FastAPI server which exposes API endpoints and hosts the glassmorphic dark-theme frontend dashboard:
```bash
python3 -m uvicorn src.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your web browser.

### 4. Run Streamlit Application Dashboard
Launch the native Streamlit application in your local environment:
```bash
python3 -m streamlit run app_streamlit.py --server.port 8501 --server.address 127.0.0.1
```
Open `http://127.0.0.1:8501` in your web browser.

---

## 5. Streamlit Cloud & Docker Deployment

For detailed deployment blueprints, view [deploymentPlan.md](docs/deploymentPlan.md).

### Deploying to Streamlit Community Cloud
1. Commit all files and push to a GitHub repository.
2. Visit [share.streamlit.io](https://share.streamlit.io) and log in.
3. Deploy an app by choosing the repository, branch, and entry point file (`app_streamlit.py`).
4. Under **Advanced settings... -> Secrets (TOML)**, add credentials for LLM execution:
   ```toml
   GEMINI_API_KEY = "your-gemini-api-key"
   OPENAI_API_KEY = "your-openai-api-key"
   ```
5. Deploy. The vector store index self-seeds automatically on initial container boot.

---

## 6. Example Sourcing & Chat QA Test Cases

Use these scenarios in the CLI, Web UI, or Streamlit app to verify pipeline intelligence:

### Test Case 1: Initial Sourcing Funnel
* **Input (Paste JD)**: 
  ```text
  We are looking for a Senior Frontend Engineer to construct user interfaces. Required skills: React. Nice to have: Docker.
  ```
* **Trigger Sourcing**: Press *Source Candidates* in the UI or Enter on empty line in CLI.
* **Expected Output**:
  * The graph successfully extracts requirements (Must-Have: React, Nice-To-Have: Docker).
  * Funnel round 1 queries ChromaDB for 20 candidates, round 2 keyword filtering picks top 5, and round 3 scores/experience tie-breakers order the shortlist.
  * **Shortlist**: Alex Rivera is ranked #1 (lacks Docker but has 6 years experience), Hannah Abbott is ranked #2 (has React and Docker but 5 years experience).

### Test Case 2: Dynamic Criteria Refinement
* **Feedback Input**: 
  ```text
  Actually, change the requirements: Node.js is now a Must-Have.
  ```
* **Expected Output**:
  * Requirements are updated: Node.js becomes a Must-Have.
  * Re-ranking re-runs the funnel. Candidates who match Node.js and React rise to the top.
  * Hannah Abbott (React & Node.js, 5 yrs exp) and Ryan Howard (React & Node.js, 2 yrs exp) rise to Ranks #1 and #2. Alex Rivera falls to Rank #4 (since he misses Node.js).
  * Chat panel outputs details of exactly who rose/fell in ranks.

### Test Case 3: Duplicate Candidate Resolution QA
* **Chat Question**: 
  ```text
  Why are there two Alex Rivera?
  ```
* **Expected Output**:
  * The chat assistant intercepts the question, queries the database, finds multiple matching entries, and explains:
    * *"Duplicate candidate records found: candidate_003 (Charlie Miller - fallback check) and candidate_020 (Alex Rivera) due to multiple source resume files (alex.txt and candidate_003.txt) being present during database ingestion."*

### Test Case 4: Head-to-Head Explainability QA
* **Chat Question**: 
  ```text
  Why did Hannah Abbott rank higher than Alex Rivera?
  ```
* **Expected Output**:
  * Chat assistant queries active scores and returns a structured breakdown comparison:
    * Hannah Abbott matches: React (Must-Have), Node.js (Must-Have).
    * Alex Rivera Gaps: Missing required Node.js.

