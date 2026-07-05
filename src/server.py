import os
import sys
import uuid
import re
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.vector_store import get_vector_store, ingest_resumes
from src.agent.graph import build_graph
from src.utils.parser import extract_metadata

app = FastAPI(title="Agentic Profile Matching API")

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Compile LangGraph app globally
graph_app = build_graph()

# Ingest resumes on startup if DB is missing
@app.on_event("startup")
def startup_event():
    print("[Server] Checking and initializing database...")
    ingest_resumes()

# Request schemas
class StartRequest(BaseModel):
    jd: str

class RefineRequest(BaseModel):
    feedback: str
    thread_id: str


def format_state_response(state_values: dict, thread_id: str, rank_changes: List[str] = None) -> dict:
    """
    Formats the raw graph state into a structured JSON API response.
    """
    reqs = state_values.get("requirements") or {}
    candidates = state_values.get("candidates") or {}
    shortlist = state_values.get("active_shortlist") or []
    
    # Compile candidate objects in ranked order
    ranked_candidates = []
    for cid in shortlist:
        if cid in candidates:
            c = candidates[cid]
            # Formulate recommendation
            rec = "Strong Hire" if c["match_score"] >= 75.0 and len(c["missing_must_have"]) == 0 else \
                  "Hire" if c["match_score"] >= 60.0 and len(c["missing_must_have"]) == 0 else \
                  "Borderline / Evaluate Gaps" if c["status"] == "Borderline" else \
                  "No Hire"
                  
            # Interview tip
            tip = ""
            if c["status"] == "Borderline":
                missing = c["missing_must_have"] + c["missing_nice_to_have"]
                if missing:
                    tip = f"This candidate is borderline. Focus technical interview screening questions heavily on validating practical experience with: {', '.join(missing)}."
                else:
                    tip = "This candidate is borderline due to minor gaps. Validate their project architectural decision-making and stack migration strategies."
                    
            ranked_candidates.append({
                "candidate_id": cid,
                "name": c.get("name", "Unknown"),
                "email": c.get("email", "N/A"),
                "phone": c.get("phone", "N/A"),
                "match_score": c.get("match_score", 0.0),
                "status": c.get("status", "Sourced"),
                "recommendation": rec,
                "coaching_tip": tip,
                "matched_must_have": c.get("matched_must_have", []),
                "missing_must_have": c.get("missing_must_have", []),
                "matched_nice_to_have": c.get("matched_nice_to_have", []),
                "missing_nice_to_have": c.get("missing_nice_to_have", []),
                "strengths": c.get("strengths", []),
                "gaps": c.get("gaps", []),
                "reasoning": c.get("reasoning", ""),
                "experience": c.get("experience", 3)
            })
            
    # Load raw report markdown if exists
    report_md = ""
    report_path = state_values.get("report_path")
    if report_path and os.path.exists(report_path):
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                report_md = f.read()
        except Exception:
            pass
            
    return {
        "thread_id": thread_id,
        "requirements": {
            "must_have_skills": reqs.get("must_have_skills", []),
            "nice_to_have_skills": reqs.get("nice_to_have_skills", []),
            "minimum_experience_years": reqs.get("minimum_experience_years", 3),
            "raw_jd": reqs.get("raw_jd", "")
        },
        "candidates": ranked_candidates,
        "active_shortlist": shortlist,
        "report_markdown": report_md,
        "rank_changes": rank_changes or []
    }


@app.post("/api/sourcing/start")
def start_sourcing(req: StartRequest):
    """
    Initializes sourcing session for the job description.
    """
    if not req.jd.strip():
        raise HTTPException(status_code=400, detail="Job description cannot be empty.")
        
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    initial_state = {
        "messages": [HumanMessage(content=req.jd)],
        "requirements": None,
        "candidates": {},
        "active_shortlist": [],
        "feedback_pending": False,
        "last_human_feedback": None,
        "report_path": None
    }
    
    try:
        # Run graph
        result_state = graph_app.invoke(initial_state, config=config)
        return format_state_response(result_state, thread_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Graph execution failed: {str(e)}")


@app.post("/api/sourcing/refine")
def refine_sourcing(req: RefineRequest):
    """
    Submits recruiter refinement feedback to update requirements and shortlist.
    """
    if not req.feedback.strip():
        raise HTTPException(status_code=400, detail="Feedback cannot be empty.")
        
    config = {"configurable": {"thread_id": req.thread_id}}
    
    # 1. Fetch current state to compare rankings before/after
    try:
        current_state = graph_app.get_state(config)
        if not current_state or not current_state.values:
            raise HTTPException(status_code=404, detail="Sourcing session not found.")
        old_shortlist = current_state.values.get("active_shortlist", [])
        old_candidates = current_state.values.get("candidates", {})
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Failed retrieving session state: {str(e)}")
        
    try:
        # 2. Invoke graph with feedback refinement
        updated_state = graph_app.invoke(
            {"last_human_feedback": req.feedback},
            config=config
        )
        
        # 3. Calculate rank changes
        new_shortlist = updated_state.get("active_shortlist", [])
        new_candidates = updated_state.get("candidates", {})
        rank_changes = []
        
        if old_shortlist:
            for index, cid in enumerate(new_shortlist, 1):
                name = new_candidates.get(cid, {}).get("name", "Candidate")
                if cid in old_shortlist:
                    old_index = old_shortlist.index(cid) + 1
                    if old_index != index:
                        diff = old_index - index
                        direction = "rose" if diff > 0 else "fell"
                        reason = ""
                        if direction == "rose":
                            matched_skills = new_candidates[cid].get("matched_must_have", []) + new_candidates[cid].get("matched_nice_to_have", [])
                            reason = f" due to match with requirements ({', '.join(matched_skills[:2])})"
                        rank_changes.append(
                            f"**{name}** {direction} to Rank #{index} (previously #{old_index}){reason}."
                        )
                else:
                    rank_changes.append(f"**{name}** entered the shortlist at Rank #{index}.")
                    
        return format_state_response(updated_state, req.thread_id, rank_changes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sourcing refinement failed: {str(e)}")


@app.get("/api/sourcing/explain")
def explain_comparison(cand_a: str, cand_b: str, thread_id: str):
    """
    Exposes direct comparative details between two candidates.
    """
    config = {"configurable": {"thread_id": thread_id}}
    try:
        current_state = graph_app.get_state(config)
        if not current_state or not current_state.values:
            raise HTTPException(status_code=404, detail="Sourcing session not found.")
        state_values = current_state.values
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Session not found: {str(e)}")
        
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
            
    # 2. Database query fallback if filtered out by funnel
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
        raise HTTPException(status_code=400, detail=f"Candidate matching '{err_name}' not found.")
        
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
        
    md += f"\n#### Unresolved Gaps:\n"
    a_gaps = cand_a_obj.get("missing_must_have", []) + cand_a_obj.get("missing_nice_to_have", [])
    b_gaps = cand_b_obj.get("missing_must_have", []) + cand_b_obj.get("missing_nice_to_have", [])
    
    md += f"- **{cand_a_obj['name']} Gaps**: {', '.join(a_gaps) if a_gaps else 'None'}\n"
    md += f"- **{cand_b_obj['name']} Gaps**: {', '.join(b_gaps) if b_gaps else 'None'}\n"
    
    return {"comparison_markdown": md}


@app.get("/api/sourcing/questions")
def get_screening_questions(candidate_id: str, thread_id: str):
    """
    Generates tailored interview screening questions for a candidate based on active JD.
    """
    config = {"configurable": {"thread_id": thread_id}}
    try:
        current_state = graph_app.get_state(config)
        jd_text = None
        if current_state and current_state.values:
            reqs = current_state.values.get("requirements") or {}
            jd_text = reqs.get("raw_jd")
            
        from src.tools.evaluation import generate_interview_questions
        questions = generate_interview_questions(candidate_id, jd_text=jd_text)
        return {"questions": questions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate screening questions: {str(e)}")


class ChatRequest(BaseModel):
    question: str
    thread_id: str


@app.post("/api/sourcing/chat")
def chat_assistant(req: ChatRequest):
    """
    Evaluates conversational recruitment questions using candidate and vector DB context.
    """
    question = req.question.strip()
    thread_id = req.thread_id
    
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
        
    config = {"configurable": {"thread_id": thread_id}}
    try:
        current_state = graph_app.get_state(config)
        if not current_state or not current_state.values:
            raise HTTPException(status_code=404, detail="Sourcing session not found.")
        state_values = current_state.values
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Failed to retrieve session state: {str(e)}")
        
    candidates = state_values.get("candidates") or {}
    requirements = state_values.get("requirements") or {}
    
    # 1. Search database for any names mentioned in the query
    store = get_vector_store()
    db_matches = []
    
    # Identify capitalized words (potential candidate names)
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
                return {"answer": res.content}
            elif openai_key:
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
                res = llm.invoke(prompt)
                return {"answer": res.content}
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
            return {"answer": reply}
        else:
            return {"answer": "I checked the database and did not find any duplicate profiles matching the names mentioned in your query."}
            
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
            # Re-use our explain endpoint logic
            explain_res = explain_comparison(names_in_q[0], names_in_q[1], thread_id)
            return {"answer": explain_res["comparison_markdown"]}
        except Exception:
            pass
            
    # Default Fallback summary
    summary = "### Sourcing Status Summary\n\n"
    summary += f"- **Must-Haves**: {', '.join(requirements.get('must_have_skills', []))}\n"
    summary += f"- **Nice-to-Haves**: {', '.join(requirements.get('nice_to_have_skills', []))}\n"
    summary += f"- **Shortlisted Candidates**: {', '.join([c.get('name') for c in candidates.values()])}\n\n"
    summary += "Please ask a specific candidate comparison question or submit a requirements update (e.g., *'Node.js is now a Must-Have'*)."
    return {"answer": summary}


# Mount the static frontend directory (created in next steps)


# Checked: frontend folder must exist before uvicorn startup.
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
os.makedirs(frontend_path, exist_ok=True)
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="static")
