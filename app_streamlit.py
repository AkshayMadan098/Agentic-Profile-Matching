"""
Agentic Profile Matching - Streamlit Web Application
"""
import os
import sys
import uuid
import re
from typing import List, Dict, Any, Optional

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import streamlit as st
from langchain_core.messages import HumanMessage
from src.database.vector_store import ingest_resumes
from src.agent.graph import build_graph
from src.tools.evaluation import generate_interview_questions

# Set Streamlit Page Configuration
st.set_page_config(
    page_title="Agentic Profile Matching",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load Compiled Agent Graph & Ingest resumes on startup
@st.cache_resource
def initialize_system():
    # Make sure mock resumes are indexed
    ingest_resumes()
    return build_graph()

graph_app = initialize_system()

# Define Custom Styling for Glassmorphic Dark UI Theme
st.markdown("""
<style>
    /* Styling general containers */
    .stApp {
        background-color: #080b11;
        color: #f3f4f6;
    }
    
    /* Pill style tags */
    .must-have-tag {
        background: rgba(0, 242, 254, 0.1);
        border: 1px solid rgba(0, 242, 254, 0.3);
        border-left: 3px solid #00f2fe;
        color: #00f2fe;
        padding: 4px 8px;
        border-radius: 6px;
        margin-right: 6px;
        margin-bottom: 6px;
        display: inline-block;
        font-size: 0.8rem;
        font-weight: 500;
    }
    
    .nice-have-tag {
        background: rgba(127, 0, 255, 0.1);
        border: 1px solid rgba(127, 0, 255, 0.3);
        border-left: 3px solid #7f00ff;
        color: #c084fc;
        padding: 4px 8px;
        border-radius: 6px;
        margin-right: 6px;
        margin-bottom: 6px;
        display: inline-block;
        font-size: 0.8rem;
        font-weight: 500;
    }
    
    /* Recommendation badges */
    .badge {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        padding: 3px 10px;
        border-radius: 12px;
        display: inline-block;
    }
    
    .strong-hire {
        color: #10b981;
        background: rgba(16, 185, 129, 0.15);
        border: 1px solid rgba(16, 185, 129, 0.25);
    }
    
    .hire {
        color: #06b6d4;
        background: rgba(6, 182, 212, 0.15);
        border: 1px solid rgba(6, 182, 212, 0.25);
    }
    
    .borderline {
        color: #f59e0b;
        background: rgba(245, 158, 11, 0.15);
        border: 1px solid rgba(245, 158, 11, 0.25);
    }
    
    .no-hire {
        color: #ef4444;
        background: rgba(239, 68, 68, 0.15);
        border: 1px solid rgba(239, 68, 68, 0.25);
    }
    
    /* Skills pills in candidate grids */
    .skill-pill-matched {
        font-size: 0.72rem;
        padding: 2px 6px;
        background: rgba(16, 185, 129, 0.08);
        border: 1px solid rgba(16, 185, 129, 0.20);
        color: #34d399;
        border-radius: 4px;
        margin-right: 4px;
        margin-bottom: 4px;
        display: inline-block;
    }
    
    .skill-pill-missing {
        font-size: 0.72rem;
        padding: 2px 6px;
        background: rgba(239, 68, 68, 0.05);
        border: 1px solid rgba(239, 68, 68, 0.15);
        color: #f87171;
        border-radius: 4px;
        margin-right: 4px;
        margin-bottom: 4px;
        display: inline-block;
    }
</style>
""", unsafe_allow_html=True)

# Helper Function: Explain comparison between two candidates
def explain_comparison(cand_a: str, cand_b: str, state_values: dict) -> str:
    candidates = state_values.get("candidates", {})
    reqs = state_values.get("requirements", {})
    must_haves = reqs.get("must_have_skills", [])
    nice_haves = reqs.get("nice_to_have_skills", [])
    
    cand_a_obj = None
    cand_b_obj = None
    
    # 1. Search in active pool
    for c in candidates.values():
        if cand_a.lower() in c["name"].lower():
            cand_a_obj = c.copy()
        if cand_b.lower() in c["name"].lower():
            cand_b_obj = c.copy()
            
    # 2. Database query fallback
    from src.database.vector_store import get_vector_store
    from src.utils.parser import extract_metadata
    
    store = get_vector_store()
    
    def fetch_fallback(name_query: str) -> Optional[dict]:
        matches = store.query(name_query, n_results=5)
        for m in matches:
            doc_text = m["document"]
            meta = m["metadata"]
            name = meta.get("name", "Unknown")
            if name_query.lower() in name.lower():
                parsed = extract_metadata(doc_text)
                cand_skills = parsed.get("skills", [])
                
                matched_must = [s for s in must_haves if re.search(r'\b' + re.escape(s) + r'\b', doc_text, re.IGNORECASE) or s in cand_skills]
                missing_must = [s for s in must_haves if s not in matched_must]
                matched_nice = [s for s in nice_haves if re.search(r'\b' + re.escape(s) + r'\b', doc_text, re.IGNORECASE) or s in cand_skills]
                missing_nice = [s for s in nice_haves if s not in matched_nice]
                
                must_score = (len(matched_must) / len(must_haves)) if must_haves else 1.0
                nice_score = (len(matched_nice) / len(nice_haves)) if nice_haves else 1.0
                score = round((must_score * 70.0) + (nice_score * 30.0), 1)
                
                return {
                    "name": name,
                    "match_score": score,
                    "matched_must_have": matched_must,
                    "missing_must_have": missing_must,
                    "matched_nice_to_have": matched_nice,
                    "missing_nice_to_have": missing_nice,
                    "status": "Filtered Out"
                }
        return None

    if not cand_a_obj:
        cand_a_obj = fetch_fallback(cand_a)
    if not cand_b_obj:
        cand_b_obj = fetch_fallback(cand_b)
        
    if not cand_a_obj or not cand_b_obj:
        err_name = cand_a if not cand_a_obj else cand_b
        return f"Candidate matching '{err_name}' not found."
        
    # Build markdown comparison response
    a_must = set(cand_a_obj.get("matched_must_have", []))
    b_must = set(cand_b_obj.get("matched_must_have", []))
    a_nice = set(cand_a_obj.get("matched_nice_to_have", []))
    b_nice = set(cand_b_obj.get("matched_nice_to_have", []))
    
    must_diff = a_must - b_must
    nice_diff = a_nice - b_nice
    
    md = f"### Comparative Analysis: {cand_a_obj['name']} vs. {cand_b_obj['name']}\n\n"
    md += f"- **{cand_a_obj['name']}** Score: **{cand_a_obj['match_score']}%** ({cand_a_obj.get('status', 'Sourced')})\n"
    md += f"- **{cand_b_obj['name']}** Score: **{cand_b_obj['match_score']}%** ({cand_b_obj.get('status', 'Sourced')})\n\n"
    
    md += "#### Key Differentiators:\n"
    diff_count = 0
    if must_diff:
        md += f"- **Required Skills**: {cand_a_obj['name']} matches the following required skills that {cand_b_obj['name']} lacks: **{', '.join(must_diff)}**\n"
        diff_count += 1
    if nice_diff:
        md += f"- **Preferred Skills**: {cand_a_obj['name']} matches the following preferred skills that {cand_b_obj['name']} lacks: **{', '.join(nice_diff)}**\n"
        diff_count += 1
        
    if diff_count == 0:
        md += f"- Both candidates have comparable skill sets relative to active parameters. Sourcing differences are driven by experience length or metadata weights.\n"
        
    md += f"\n#### Gaps / Unresolved criteria:\n"
    a_gaps = cand_a_obj.get("missing_must_have", []) + cand_a_obj.get("missing_nice_to_have", [])
    b_gaps = cand_b_obj.get("missing_must_have", []) + cand_b_obj.get("missing_nice_to_have", [])
    
    md += f"- **{cand_a_obj['name']} Gaps**: {', '.join(a_gaps) if a_gaps else 'None'}\n"
    md += f"- **{cand_b_obj['name']} Gaps**: {', '.join(b_gaps) if b_gaps else 'None'}\n"
    
    return md

# Helper Function: Parse name-based comparison queries in chat
def detect_comparison_query(text: str, candidates: dict) -> Optional[tuple]:
    lower_text = text.lower()
    compare_keywords = ["why", "compare", "vs", "versus", "higher", "lower", "better", "rank", "score", "differentiation", "differentiators"]
    is_compare = any(kw in lower_text for kw in compare_keywords)
    
    if not is_compare:
        return None
        
    found_names = []
    # Check in active shortlist first
    for cid, c in candidates.items():
        name = c["name"]
        parts = name.lower().split()
        if name.lower() in lower_text or any(len(p) > 2 and p in lower_text for p in parts):
            if name not in found_names:
                found_names.append(name)
                
    # Fallback checking general known mock candidate names
    general_names = ["Alex Rivera", "Bob Chen", "Charlie Davis", "Dana Lee", "Emma Watson", "Frank Miller"]
    for name in general_names:
        if name not in found_names:
            parts = name.lower().split()
            if name.lower() in lower_text or any(len(p) > 2 and p in lower_text for p in parts):
                found_names.append(name)
                
    if len(found_names) >= 2:
        return found_names[0], found_names[1]
    return None

# Helper Function: Answer general questions about candidates and files
def answer_general_query(question: str, state_values: dict) -> str:
    candidates = state_values.get("candidates") or {}
    requirements = state_values.get("requirements") or {}
    
    # 1. Search database for any names mentioned in the query
    from src.database.vector_store import get_vector_store
    store = get_vector_store()
    db_matches = []
    
    words = re.findall(r'[A-Z][a-z]+', question)
    for word in words:
        if word.lower() not in ["why", "who", "what", "how", "react", "docker", "node", "python", "aws", "gcp", "are", "is"]:
            matches = store.query(word, n_results=5)
            for m in matches:
                doc_text = m["document"]
                meta = m["metadata"]
                db_matches.append({
                    "id": m["id"],
                    "name": meta.get("name", "Unknown"),
                    "email": meta.get("email", "N/A"),
                    "skills": meta.get("skills", []),
                    "experience": meta.get("years_of_experience", 3)
                })
                
    # Remove duplicates from search matches
    seen_ids = set()
    unique_db_matches = []
    for m in db_matches:
        if m["id"] not in seen_ids:
            seen_ids.add(m["id"])
            unique_db_matches.append(m)
            
    # Check LLM Availability
    gemini_key = os.environ.get("GEMINI_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    
    if gemini_key or openai_key:
        try:
            prompt = (
                "You are an expert recruitment assistant for the 'Agentic Profile Matching' system.\n"
                "Answer the user's question accurately using the context below.\n\n"
                "CONTEXT:\n"
                f"- Active Requirements: {requirements}\n"
                f"- Shortlisted Candidates: {[{'id': cid, 'name': c.get('name'), 'score': c.get('match_score'), 'status': c.get('status'), 'reasoning': c.get('reasoning')} for cid, c in candidates.items()]}\n"
                f"- Database Files Found for Names in Query: {unique_db_matches}\n\n"
                f"USER QUESTION: {question}\n\n"
                "INSTRUCTIONS:\n"
                "- If the user asks why there are multiple candidates with the same name (e.g. 'two Alex Rivera'), explain that the vector database has duplicate resume files ingested (e.g. listing the IDs or filenames from the Database Files Found context).\n"
                "- If the user asks why candidate A scored higher than candidate B, contrast their matching skills, gaps, and experience years.\n"
                "- Keep the response concise, professional, and clear. Format output with clean markdown.\n"
            )
            
            if gemini_key:
                from langchain_google_genai import ChatGoogleGenerativeAI
                llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0.2)
                res = llm.invoke(prompt)
                return res.content
            elif openai_key:
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
                res = llm.invoke(prompt)
                return res.content
        except Exception as e:
            print(f"[ChatAssistant] LLM query failed: {e}. Falling back to heuristic answers.")
            
    # Fallback Heuristics Answering Engine
    lower_q = question.lower()
    
    # Case A: Duplicate candidates query (e.g. "two Alex Rivera", "duplicate")
    if "two" in lower_q or "duplicate" in lower_q or "multiple" in lower_q:
        names_found = {}
        for m in unique_db_matches:
            name = m["name"]
            names_found[name] = names_found.get(name, []) + [m["id"]]
            
        duplicates = {name: ids for name, ids in names_found.items() if len(ids) > 1}
        if duplicates:
            reply = "### Duplicate Candidate Records Detected\n\n"
            for name, ids in duplicates.items():
                reply += f"Yes, there are **{len(ids)}** separate records for **{name}** in the vector database:\n"
                for idx, record_id in enumerate(ids, 1):
                    reply += f"  {idx}. **Record ID**: `{record_id}` (ingested from separate resumes in `data/resumes/`)\n"
            reply += "\nThese multiple entries occur because duplicate resume files (e.g. `alex.txt` and `candidate_003.txt`) were present in the source folder during ingestion."
            return reply
        else:
            return "I checked the database and did not find any duplicate profiles matching the names mentioned in your query."
            
    # Case B: Comparison query (A vs B)
    names_in_q = []
    for m in unique_db_matches:
        if m["name"] not in names_in_q:
            names_in_q.append(m["name"])
    for c in candidates.values():
        if c["name"] not in names_in_q and c["name"].lower() in lower_q:
            names_in_q.append(c["name"])
            
    if len(names_in_q) >= 2:
        try:
            return explain_comparison(names_in_q[0], names_in_q[1], state_values)
        except Exception:
            pass
            
    # Default Fallback summary
    summary = "### Sourcing Status Summary\n\n"
    summary += f"- **Must-Haves**: {', '.join(requirements.get('must_have_skills', []))}\n"
    summary += f"- **Nice-to-Haves**: {', '.join(requirements.get('nice_to_have_skills', []))}\n"
    summary += f"- **Shortlisted Candidates**: {', '.join([c.get('name') for c in candidates.values()])}\n\n"
    summary += "Please ask a specific candidate comparison question or submit a requirements update (e.g., *'Node.js is now a Must-Have'*)."
    return summary

# State Variables Initialization
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant", 
            "content": "Welcome! Drop a job description to start candidate matching. Once sourced, you can request re-rankings (e.g. *\"Node.js is now a Must-Have\"*) or ask comparison questions (e.g. *\"Why did Alex score higher than Bob?\"*) directly in this chat."
        }
    ]
if "sourcing_completed" not in st.session_state:
    st.session_state.sourcing_completed = False
if "state_values" not in st.session_state:
    st.session_state.state_values = None

# ----------------- SIDEBAR CONTROLS -----------------
with st.sidebar:
    st.markdown('<div class="header-logo"><h1>🧠 Agentic Profile Matching</h1></div>', unsafe_allow_html=True)
    st.caption("Stateful LangGraph Recruiter Sourcing Agent")
    st.divider()
    
    st.subheader("Job Specifications")
    jd_input = st.text_area(
        "Paste Job Description text here...",
        placeholder="e.g. We need a React Developer with 3+ years experience. Nice to have: Docker.",
        height=180,
        disabled=st.session_state.sourcing_completed
    )
    
    source_btn = st.button(
        "Source & Evaluate Candidates",
        type="primary",
        disabled=st.session_state.sourcing_completed or not jd_input.strip()
    )
    
    if st.session_state.sourcing_completed:
        st.divider()
        if st.button("Reset Session & Clear Cache", type="secondary"):
            st.session_state.clear()
            st.rerun()

# ----------------- PIPELINE EXECUTION -----------------
if source_btn and not st.session_state.sourcing_completed:
    with st.spinner("Analyzing requirements & executing multi-stage screening funnel..."):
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
        
        try:
            # Run LangGraph pipeline
            result_state = graph_app.invoke(initial_state, config=config)
            st.session_state.state_values = result_state
            st.session_state.sourcing_completed = True
            
            # Post success notification
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": f"🎉 **Sourcing Complete!** Found **{len(result_state.get('active_shortlist', []))}** candidate matches. Sourced details and recommendation scorecards are updated on the dashboard."
            })
            st.rerun()
        except Exception as e:
            st.error(f"Sourcing Pipeline failed: {str(e)}")

# ----------------- MAIN LAYOUT PANELS -----------------
if st.session_state.sourcing_completed:
    col_chat, col_dash = st.columns([420, 780]) # Approximates our 420px left panel split
    
    # ------------------ LEFT COLUMN: CHAT REFINE ------------------
    with col_chat:
        st.subheader("Sourcing Refinement Assistant")
        
        # Chat History Container
        chat_container = st.container(height=450)
        with chat_container:
            for msg in st.session_state.chat_history:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"], unsafe_allow_html=True)
                    
        # Chat Feedback Input
        feedback = st.chat_input("Ask ranking questions or submit changes...")
        if feedback:
            # Append user message
            st.session_state.chat_history.append({"role": "user", "content": feedback})
            
            # Check for candidate comparison queries first
            current_candidates = st.session_state.state_values.get("candidates") or {}
            comparison_match = detect_comparison_query(feedback, current_candidates)
            
            if comparison_match:
                candA, candB = comparison_match
                with st.spinner(f"Analyzing differentiators between {candA} and {candB}..."):
                    explanation_md = explain_comparison(candA, candB, st.session_state.state_values)
                    st.session_state.chat_history.append({"role": "assistant", "content": explanation_md})
                st.rerun()
            elif "?" in feedback or any(feedback.lower().startswith(q) for q in ["why", "who", "what", "how", "where", "is", "are", "can", "explain", "compare", "describe", "list", "show", "does"]):
                with st.spinner("Reasoning about your question..."):
                    answer_md = answer_general_query(feedback, st.session_state.state_values)
                    st.session_state.chat_history.append({"role": "assistant", "content": answer_md})
                st.rerun()
            else:
                # Execute feedback refinement node
                config = {"configurable": {"thread_id": st.session_state.thread_id}}
                with st.spinner("Re-evaluating requirements & re-ranking candidates..."):
                    try:
                        # Grab old shortlist
                        old_shortlist = st.session_state.state_values.get("active_shortlist", [])
                        
                        # Run graph
                        updated_state = graph_app.invoke(
                            {"last_human_feedback": feedback},
                            config=config
                        )
                        st.session_state.state_values = updated_state
                        
                        # Generate rank change feedback message
                        new_shortlist = updated_state.get("active_shortlist", [])
                        new_candidates = updated_state.get("candidates", {})
                        
                        agent_reply = "⚙️ **Requirements Refined & Candidates Re-ranked.**"
                        
                        # Calculate updates
                        rank_changes = []
                        if old_shortlist:
                            for idx, cid in enumerate(new_shortlist, 1):
                                name = new_candidates.get(cid, {}).get("name", "Candidate")
                                if cid in old_shortlist:
                                    old_idx = old_shortlist.index(cid) + 1
                                    if old_idx != idx:
                                        direction = "rose" if old_idx > idx else "fell"
                                        icon = "⬆️" if direction == "rose" else "⬇️"
                                        rank_changes.append(f"- {icon} **{name}** {direction} to Rank #{idx} (previously #{old_idx})")
                                else:
                                    rank_changes.append(f"- 🆕 **{name}** entered the shortlist at Rank #{idx}")
                                    
                        if rank_changes:
                            agent_reply += "<br><br>" + "<br>".join(rank_changes)
                        else:
                            agent_reply += "<br><br>Candidate scores were updated, but the ranking order of the shortlist remains unchanged."
                            
                        st.session_state.chat_history.append({"role": "assistant", "content": agent_reply})
                    except Exception as e:
                        st.session_state.chat_history.append({"role": "assistant", "content": f"⚠️ Sourcing refinement failed: {str(e)}"})
                st.rerun()
                
    # ------------------ RIGHT COLUMN: DASHBOARD ------------------
    with col_dash:
        st.subheader("Sourced Candidates Dashboard")
        
        state_values = st.session_state.state_values
        requirements = state_values.get("requirements") or {}
        candidates = state_values.get("candidates") or {}
        shortlist = state_values.get("active_shortlist") or []
        
        # 1. Active Requirements expander card
        with st.container(border=True):
            st.markdown("### <i class='fa-solid fa-list-check'></i> Active Job Requirements", unsafe_allow_html=True)
            cols_req = st.columns([2, 2, 1])
            with cols_req[0]:
                st.markdown("**Must-Haves**")
                must_skills = requirements.get("must_have_skills", [])
                if must_skills:
                    tags_html = "".join([f"<span class='must-have-tag'>{s}</span>" for s in must_skills])
                    st.markdown(tags_html, unsafe_allow_html=True)
                else:
                    st.markdown("*None extracted*")
            with cols_req[1]:
                st.markdown("**Nice-to-Haves**")
                nice_skills = requirements.get("nice_to_have_skills", [])
                if nice_skills:
                    tags_html = "".join([f"<span class='nice-have-tag'>{s}</span>" for s in nice_skills])
                    st.markdown(tags_html, unsafe_allow_html=True)
                else:
                    st.markdown("*None extracted*")
            with cols_req[2]:
                st.metric("Min Experience", f"{requirements.get('minimum_experience_years', 3)}+ Years")
                
        st.write("")
        
        # 2. Candidate shortlist grid
        st.markdown("### <i class='fa-solid fa-users'></i> Ranked Shortlist", unsafe_allow_html=True)
        if not shortlist:
            st.info("No candidates fit the specified active requirements.")
        else:
            for index, cid in enumerate(shortlist, 1):
                c = candidates[cid]
                
                # Fetch contact details from ChromaDB metadata safely
                email = "N/A"
                phone = "N/A"
                experience = c.get("experience", 3)
                
                try:
                    from src.database.vector_store import get_vector_store
                    store = get_vector_store()
                    matches = store.query(c.get("name", cid), n_results=5)
                    for m in matches:
                        if m["id"] == cid:
                            meta = m["metadata"]
                            email = meta.get("email", "N/A")
                            phone = meta.get("phone", "N/A")
                            experience = meta.get("years_of_experience", experience)
                            break
                    if email == "N/A" and matches:
                        meta = matches[0]["metadata"]
                        email = meta.get("email", "N/A")
                        phone = meta.get("phone", "N/A")
                        experience = meta.get("years_of_experience", experience)
                except Exception:
                    pass
                
                # recommendation class badge mapping
                rec = "Strong Hire" if c["match_score"] >= 75.0 and len(c["missing_must_have"]) == 0 else \
                      "Hire" if c["match_score"] >= 60.0 and len(c["missing_must_have"]) == 0 else \
                      "Borderline / Evaluate Gaps" if c["status"] == "Borderline" else \
                      "No Hire"
                      
                badge_class = "no-hire"
                if rec == "Strong Hire": badge_class = "strong-hire"
                elif rec == "Hire": badge_class = "hire"
                elif rec == "Borderline / Evaluate Gaps": badge_class = "borderline"
                
                with st.container(border=True):
                    # Header row
                    col_det, col_score = st.columns([4, 1])
                    with col_det:
                        st.markdown(f"#### Rank #{index}: {c['name']} <span class='badge {badge_class}'>{rec}</span>", unsafe_allow_html=True)
                        st.markdown(f"📧 `{email}` | 📱 `{phone}` | 💼 **{experience} Yrs Experience**")
                    with col_score:
                        st.markdown(f"<div style='text-align:center;'><h2 style='margin:0;color:#00f2fe;'>{c['match_score']}%</h2><small style='color:#9ca3af;'>Match Score</small></div>", unsafe_allow_html=True)
                    
                    st.markdown(f"**Evaluation**: {c['reasoning']}")
                    
                    # Skills breakdown pills
                    cols_skills = st.columns(2)
                    with cols_skills[0]:
                        st.markdown("**Must-Haves Matching**")
                        matched_html = "".join([f"<span class='skill-pill-matched'>{s}</span>" for s in c['matched_must_have']])
                        missing_html = "".join([f"<span class='skill-pill-missing'>{s}</span>" for s in c['missing_must_have']])
                        st.markdown(matched_html + missing_html if (matched_html or missing_html) else "*None*", unsafe_allow_html=True)
                    with cols_skills[1]:
                        st.markdown("**Nice-to-Haves Matching**")
                        matched_nice = "".join([f"<span class='skill-pill-matched'>{s}</span>" for s in c['matched_nice_to_have']])
                        missing_nice = "".join([f"<span class='skill-pill-missing'>{s}</span>" for s in c['missing_nice_to_have']])
                        st.markdown(matched_nice + missing_nice if (matched_nice or missing_nice) else "*None*", unsafe_allow_html=True)
                    
                    # Borderline coaching tip boxes
                    if c["status"] == "Borderline":
                        missing_skills = c.get("missing_must_have", []) + c.get("missing_nice_to_have", [])
                        if missing_skills:
                            coaching_tip = f"This candidate is borderline. Focus technical interview screening questions heavily on validating practical experience with: {', '.join(missing_skills)}."
                        else:
                            coaching_tip = "This candidate is borderline due to minor gaps. Validate their project architectural decision-making and stack migration strategies."
                        st.warning(f"💡 **Coaching Interview Tip**: {coaching_tip}")
                        
                    # Screening questions inside custom drop-down expander drawer
                    with st.expander("📝 View Screening Interview Questions"):
                        with st.spinner("Retrieving tailored screening questions..."):
                            questions = generate_interview_questions(cid, jd_text=requirements.get("raw_jd"))
                            for idx, q in enumerate(questions, 1):
                                q_clean = q.lstrip(" -1234567890.")
                                st.markdown(f"**Question {idx}**: {q_clean}")
                                
        st.write("")
        
        # 3. Sourced Comparison Matrix
        st.markdown("### <i class='fa-solid fa-table-columns'></i> Sourced Comparison Matrix", unsafe_allow_html=True)
        report_md = ""
        report_path = state_values.get("report_path")
        if report_path and os.path.exists(report_path):
            try:
                with open(report_path, "r", encoding="utf-8") as f:
                    report_md = f.read()
            except Exception:
                pass
                
        if report_md:
            # Parse matrix markdown segment
            matrix_md = ""
            header_pattern = "## 4. Side-by-Side Candidate Comparison Matrix"
            start_index = report_md.find(header_pattern)
            
            if start_index != -1:
                next_index = report_md.find("## 5.", start_index + len(header_pattern))
                if next_index != -1:
                    matrix_md = report_md[start_index + len(header_pattern):next_index].strip()
                else:
                    matrix_md = report_md[start_index + len(header_pattern):].strip()
            else:
                # Fallback scan table lines
                table_start = report_md.find("| Candidate ID |")
                if table_start != -1:
                    next_hdr = report_md.find("##", table_start)
                    matrix_md = report_md[table_start:next_hdr].strip() if next_hdr != -1 else report_md[table_start:].strip()
            
            if matrix_md:
                st.markdown(matrix_md)
            else:
                st.info("Generating candidate matrix table...")
        else:
            st.info("Compare candidates to update grid.")
            
else:
    # Empty Sourcing dashboard state
    st.info("👈 Enter a Job Description in the sidebar specifications panel and click **Source & Evaluate Candidates** to display evaluations.")
