# Streamlit Deployment Plan: Agentic Profile Matching

This plan outlines the architecture, code requirements, state management strategy, and step-by-step procedure for deploying the **Agentic Profile Matching** application to **Streamlit** (Streamlit Community Cloud or self-hosted Docker).

---

## 1. Streamlit Architecture Overview

Unlike the FastAPI + Vanilla JS stack which uses client-side rendering (SPA) interacting with a JSON API, Streamlit uses a server-side execution model. Every user interaction re-runs the entire Python script from top to bottom. 

To maintain the same high-fidelity, interactive, stateful sourcing capabilities, we will use Streamlit's native components and state management containers:

```mermaid
graph TD
    User([Recruiter / User]) <--> StreamlitApp[Streamlit App: app_streamlit.py]
    StreamlitApp <--> SessionState[st.session_state: thread_id, state_values]
    StreamlitApp <--> LangGraph[LangGraph Compiled Workflow]
    LangGraph <--> Checkpointer[MemorySaver / SQLite Checkpointer]
    LangGraph <--> VectorDB[(Chroma Vector DB)]
```

---

## 2. Key Migration Features

### 2.1 State Persistence & Checkpointing
* **Standard Checkpointer**: We will link our LangGraph `MemorySaver` to the active user session.
* **Session ID**: On first run, we generate a unique `st.session_state.thread_id = str(uuid.uuid4())`.
* **State Values**: We cache the current state response in `st.session_state.state_values` so that we do not trigger redundant vector searches or LLM scoring runs on basic page UI refreshes.

### 2.2 Dashboard Layout mapping
We will reconstruct our glassmorphic split layout using Streamlit's layout containers:
* **Left Panel (Sourcing & Chat)**:
  * **Job Description Input**: Managed via a card-like layout or collapsible container (`st.expander` or `st.text_area`).
  * **Chat Assistant**: Native `st.chat_input` and `st.chat_message` blocks.
* **Right Panel (Candidate Sourced Dashboard)**:
  * **Requirements Grid**: Display MUST-HAVE and NICE-TO-HAVE lists as custom styled pill containers using `st.markdown(..., unsafe_allow_html=True)`.
  * **Shortlist Cards**: Candidates are rendered as responsive cards. Instead of complex SVGs, we can draw beautiful HTML metric blocks or simple progress bars with custom colors corresponding to recommendation statuses (*Strong Hire*, *Hire*, *Borderline*, *No Hire*).
  * **Coaching Tip Box**: Rendered using Streamlit's native `st.info` or `st.warning` blocks with custom icons.
  * **Interview Questions Modal**: Triggered using the new `st.dialog` component (available in Streamlit 1.34+) or popover overlays.
  * **Comparison Matrix**: Rendered natively via `st.markdown` since Streamlit supports GitHub Flavored Markdown (GFM) tables out-of-the-box.

---

## 3. Implementation Code: `app_streamlit.py`

Below is the design implementation for the Streamlit file:

```python
import os
import uuid
import streamlit as st
from langchain_core.messages import HumanMessage
from src.database.vector_store import ingest_resumes
from src.agent.graph import build_graph
from src.tools.evaluation import generate_interview_questions

# Page Config
st.set_page_config(
    page_title="Agentic Profile Matching",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Dark Theme CSS Override
st.markdown("""
<style>
    .reportview-container {
        background: #080b11;
    }
    .stTag {
        background-color: rgba(0, 242, 254, 0.1);
        border: 1px solid rgba(0, 242, 254, 0.3);
        color: #00f2fe;
        padding: 2px 6px;
        border-radius: 4px;
        margin-right: 5px;
    }
    .status-badge-strong {
        color: #10b981;
        background: rgba(16, 185, 129, 0.15);
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 0.8rem;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# Compile Graph globally
@st.cache_resource
def get_graph():
    # Automatically verify database setup
    ingest_resumes()
    return build_graph()

graph_app = get_graph()

# Session State Setup
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {"role": "assistant", "content": "Welcome! Drop a job description to start candidate matching."}
    ]
if "sourcing_completed" not in st.session_state:
    st.session_state.sourcing_completed = False
if "state_values" not in st.session_state:
    st.session_state.state_values = None

# Sidebar Sourcing Control
with st.sidebar:
    st.title("🧠 Agentic Profile Matching")
    st.subheader("Job Specifications")
    
    jd_input = st.text_area(
        "Job Description Text",
        placeholder="Paste JD details here...",
        height=200,
        disabled=st.session_state.sourcing_completed
    )
    
    source_btn = st.button(
        "Source & Evaluate",
        type="primary",
        disabled=st.session_state.sourcing_completed or not jd_input.strip()
    )
    
    if st.session_state.sourcing_completed:
        if st.button("Reset Session"):
            st.session_state.clear()
            st.rerun()

# Sourcing Execution
if source_btn and not st.session_state.sourcing_completed:
    with st.spinner("Analyzing Job Description and Sourcing Candidates..."):
        config = {"configurable": {"thread_id": st.session_state.thread_id}}
        initial_state = {
            "messages": [HumanMessage(content=jd_input)],
            "requirements": None,
            "candidates": {},
            "active_shortlist": [],
            "feedback_pending": False,
            "last_human_feedback": None,
            "report_path": None
        }
        # Run graph
        result = graph_app.invoke(initial_state, config=config)
        st.session_state.state_values = result
        st.session_state.sourcing_completed = True
        
        # Append completion notification
        st.session_state.chat_history.append({
            "role": "assistant", 
            "content": f"🎉 **Sourcing Complete!** Found {len(result.get('active_shortlist', []))} candidate matches. Check the dashboard panel on the right."
        })
        st.rerun()

# Workspace Layout
if st.session_state.sourcing_completed:
    col_chat, col_dash = st.columns([1, 2])
    
    # ------------------ LEFT COLUMN: CHAT REFINE ------------------
    with col_chat:
        st.header("Sourcing Refinement Chat")
        
        # Render Chat History
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                
        # Chat Input
        feedback = st.chat_input("Enter refinement instructions or ask comparisons...")
        if feedback:
            # Append User message
            st.session_state.chat_history.append({"role": "user", "content": feedback})
            
            # Check for comparative analysis requests
            # (Simple name scanning helper omitted here for brevity)
            
            # Refine Graph Sourcing State
            config = {"configurable": {"thread_id": st.session_state.thread_id}}
            with st.spinner("Processing refinement request..."):
                updated_state = graph_app.invoke(
                    {"last_human_feedback": feedback},
                    config=config
                )
                st.session_state.state_values = updated_state
                
                # Append Agent confirmation & list rank changes
                # ... Add rank change explanations ...
                
            st.rerun()

    # ------------------ RIGHT COLUMN: DASHBOARD ------------------
    with col_dash:
        st.header("Sourcing Dashboard")
        res = st.session_state.state_values
        reqs = res.get("requirements") or {}
        candidates = res.get("candidates") or {}
        shortlist = res.get("active_shortlist") or []
        
        # 1. Extracted Requirements
        with st.expander("Extracted Job Requirements", expanded=True):
            cols_req = st.columns(3)
            with cols_req[0]:
                st.markdown("**Must-Haves**")
                for s in reqs.get("must_have_skills", []):
                    st.markdown(f"<span class='stTag'>{s}</span>", unsafe_allow_html=True)
            with cols_req[1]:
                st.markdown("**Nice-to-Haves**")
                for s in reqs.get("nice_to_have_skills", []):
                    st.markdown(f"<span class='stTag'>{s}</span>", unsafe_allow_html=True)
            with cols_req[2]:
                st.metric("Experience Required", f"{reqs.get('minimum_experience_years', 3)}+ Years")
                
        # 2. Shortlisted Candidates
        st.subheader("Ranked Candidates Shortlist")
        for rank, cid in enumerate(shortlist, 1):
            c = candidates[cid]
            with st.container(border=True):
                col_name, col_score = st.columns([3, 1])
                with col_name:
                    st.markdown(f"### Rank #{rank}: {c['name']}")
                    st.caption(f"📧 {c['email']} | 📱 {c['phone']} | 💼 {c['experience']} Yrs Exp")
                with col_score:
                    # Draw Score
                    st.metric("Match Score", f"{c['match_score']}%")
                    
                st.markdown(f"**Reasoning**: {c['reasoning']}")
                
                # Coaching Tip for Borderline candidates
                if c.get("status") == "Borderline":
                    st.warning(f"💡 **Coaching Tip**: Focus technical validation on missing stack items.")
                
                # Screening Questions Dialog
                @st.dialog(f"Interview Questions: {c['name']}")
                def show_questions(cand_id):
                    questions = generate_interview_questions(cand_id, jd_text=reqs.get("raw_jd"))
                    for i, q in enumerate(questions, 1):
                        st.markdown(f"**Q{i}**: {q}")
                        
                if st.button("Generate Screening Questions", key=f"btn_q_{cid}"):
                    show_questions(cid)
                    
        # 3. Comparison Matrix
        st.subheader("Comparison Matrix")
        # Load compiled report comparison section directly or render table
        # st.markdown(matrix_table_markdown)
else:
    # Empty State Dashboard
    st.info("👈 Enter a Job Description in the sidebar and click **Source & Evaluate** to start.")
```

---

## 4. Pre-Deployment Configuration Updates

### 4.1 Update `requirements.txt`
We need to append `streamlit` to the environment file.
```
streamlit>=1.30.0
```

### 4.2 Seed Data & Chroma Database Path
* ChromaDB storage uses a local database path at `data/db/`.
* When deploying to Streamlit Community Cloud (which uses ephemeral containers), the database folder must either be built on startup or checked into Git.
* Since our startup pipeline automatically runs `ingest_resumes()` (which parses the text/PDF files in `data/resumes/` and populates the database if it doesn't exist), the Streamlit container will self-build the vector index in under 10 seconds. No manual ingestion step is required.

---

## 5. Deployment Step-by-Step Instructions

### Option A: Streamlit Community Cloud (Recommended)
1. **Prepare Code**:
   * Commit all code modifications including `app_streamlit.py` and updated `requirements.txt` to your GitHub repository.
2. **Log In to Streamlit**:
   * Go to [share.streamlit.io](https://share.streamlit.io/) and log in with your GitHub account.
3. **Deploy App**:
   * Click **New App**.
   * Choose the Repository, Branch, and Main file path (`app_streamlit.py`).
4. **Set API Key Secrets**:
   * Before hitting deploy, click **Advanced settings...**.
   * Under **Secrets (TOML)**, add your API key credentials:
     ```toml
     GEMINI_API_KEY = "your-gemini-api-key"
     OPENAI_API_KEY = "your-openai-api-key"
     ```
   * Save and click **Deploy!**.

### Option B: Self-Hosted Docker Container
Create a `Dockerfile` at the project root:

```dockerfile
FROM python:3.9-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    software-properties-common \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health

ENTRYPOINT ["streamlit", "run", "app_streamlit.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

Build and run commands:
```bash
# Build
docker build -t agentic-profile-matching:latest .

# Run locally
docker run -p 8501:8501 -e GEMINI_API_KEY="your-api-key" agentic-profile-matching:latest
```
