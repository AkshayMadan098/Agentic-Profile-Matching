import os
import sys
import re
import argparse
from langchain_core.messages import HumanMessage

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.vector_store import get_vector_store, ingest_resumes
from src.agent.graph import build_graph

def explain_why_higher(candidate_a_name: str, candidate_b_name: str, state: dict):
    """
    Exposes conversational details explaining why candidate A ranked higher than candidate B.
    Queries the vector database if a candidate is not present in the active state pool.
    """
    candidates = state.get("candidates", {})
    reqs = state.get("requirements", {})
    must_haves = reqs.get("must_have_skills", [])
    nice_haves = reqs.get("nice_to_have_skills", [])
    
    cand_a = None
    cand_b = None
    
    # 1. Search in active pool
    for c in candidates.values():
        if candidate_a_name.lower() in c["name"].lower():
            cand_a = c.copy()
        if candidate_b_name.lower() in c["name"].lower():
            cand_b = c.copy()
            
    # 2. Database query fallback
    store = get_vector_store()
    
    def fetch_fallback(name_query: str) -> dict:
        matches = store.query(name_query, n_results=5)
        for m in matches:
            doc_text = m["document"]
            meta = m["metadata"]
            name = meta.get("name", "Unknown")
            if name_query.lower() in name.lower():
                # Heuristic evaluation against active requirements
                from src.utils.parser import extract_metadata
                parsed = extract_metadata(doc_text)
                cand_skills = parsed.get("skills", [])
                
                matched_must = [s for s in must_haves if re.search(r'\b' + re.escape(s) + r'\b', doc_text, re.IGNORECASE) or s in cand_skills]
                missing_must = [s for s in must_haves if s not in matched_must]
                matched_nice = [s for s in nice_haves if re.search(r'\b' + re.escape(s) + r'\b', doc_text, re.IGNORECASE) or s in cand_skills]
                missing_nice = [s for s in nice_haves if s not in matched_nice]
                
                # Fast score calculation
                must_score = (len(matched_must) / len(must_haves)) if must_haves else 1.0
                nice_score = (len(matched_nice) / len(nice_haves)) if nice_haves else 1.0
                score = round((must_score * 70.0) + (nice_score * 30.0), 1)
                
                return {
                    "candidate_id": m["id"],
                    "name": name,
                    "match_score": score,
                    "matched_must_have": matched_must,
                    "missing_must_have": missing_must,
                    "matched_nice_to_have": matched_nice,
                    "missing_nice_to_have": missing_nice,
                    "status": "Filtered Out (First Stage Sourcing)" if score < 50.0 else "Sourced (Not in Shortlist)"
                }
        return None

    if not cand_a:
        cand_a = fetch_fallback(candidate_a_name)
    if not cand_b:
        cand_b = fetch_fallback(candidate_b_name)
        
    if not cand_a or not cand_b:
        name_err = candidate_a_name if not cand_a else candidate_b_name
        print(f"[Explain] Error: Could not locate candidate matching name '{name_err}' in active pools or Vector DB.")
        return
        
    print(f"\n==================================================================")
    print(f" HEAD-TO-HEAD COMPARISON: {cand_a['name'].upper()} vs. {cand_b['name'].upper()}")
    print(f"==================================================================")
    print(f"1. {cand_a['name']} Match Score: {cand_a['match_score']}% ({cand_a['status']})")
    print(f"2. {cand_b['name']} Match Score: {cand_b['match_score']}% ({cand_b['status']})")
    
    a_must = set(cand_a.get("matched_must_have", []))
    b_must = set(cand_b.get("matched_must_have", []))
    a_nice = set(cand_a.get("matched_nice_to_have", []))
    b_nice = set(cand_b.get("matched_nice_to_have", []))
    
    must_diff = a_must - b_must
    nice_diff = a_nice - b_nice
    
    print(f"\nAnalysis:")
    if must_diff:
        print(f"  * {cand_a['name']} matched REQUIRED skills that {cand_b['name']} missed: {', '.join(must_diff)}")
    if nice_diff:
        print(f"  * {cand_a['name']} matched NICE-TO-HAVE skills that {cand_b['name']} missed: {', '.join(nice_diff)}")
        
    # Check gaps
    a_gaps = cand_a.get("missing_must_have", []) + cand_a.get("missing_nice_to_have", [])
    b_gaps = cand_b.get("missing_must_have", []) + cand_b.get("missing_nice_to_have", [])
    
    print(f"\nSummary of Gaps:")
    print(f"  - {cand_a['name']} Gaps: {', '.join(a_gaps) if a_gaps else 'None'}")
    print(f"  - {cand_b['name']} Gaps: {', '.join(b_gaps) if b_gaps else 'None'}")
    print(f"==================================================================\n")


def print_active_shortlist(state: dict):
    """
    Utility print helper for shortlist rankings in console.
    """
    candidates = state.get("candidates", {})
    shortlist = state.get("active_shortlist", [])
    
    print("\n--- Current Shortlist Rankings ---")
    if not shortlist:
        print("No candidates shortlisted.")
        return
        
    for idx, cid in enumerate(shortlist, 1):
        cand = candidates[cid]
        print(f"{idx}. {cand['name']} (ID: {cid}) - Score: {cand['match_score']}% | Status: {cand['status']}")
    print("----------------------------------\n")


def main():
    parser = argparse.ArgumentParser(description="Interactive AI Recruiter Sourcing CLI")
    parser.add_argument("--jd-file", type=str, help="Load Job Description from txt file path")
    parser.add_argument("--test-mode", action="store_true", help="Automated validation run mode")
    args = parser.parse_args()
    
    print("=====================================================")
    print("     LangGraph AI Candidate Screening CLI System     ")
    print("=====================================================")
    
    # 1. Ingest Mock Resumes if empty
    print("[Ingestion] Checking Database...")
    ingest_resumes()
    
    # 2. Compile Graph
    app = build_graph()
    config = {"configurable": {"thread_id": "recruiter_interactive_session"}}
    
    # 3. Job Description Sourcing
    jd_text = ""
    if args.jd_file and os.path.exists(args.jd_file):
        with open(args.jd_file, "r", encoding="utf-8") as f:
            jd_text = f.read()
        print(f"[CLI] Loaded job description from {args.jd_file}")
    elif args.test_mode:
        # Strict validation test JD
        jd_text = (
            "We are searching for a Frontend Developer to construct user interfaces. "
            "Required skills: React. Nice to have skills include Node.js."
        )
        print(f"[CLI] Test Mode active. Sourcing default test JD:\n{jd_text}")
    else:
        print("\nPlease enter the Job Description (press Enter on empty line to submit):")
        lines = []
        while True:
            try:
                line = input()
                if line == "" and lines:
                    break
                lines.append(line)
            except KeyboardInterrupt:
                print("\nExiting CLI.")
                sys.exit(0)
        jd_text = "\n".join(lines).strip()
        
    if not jd_text:
        print("Job Description cannot be empty. Exiting.")
        sys.exit(1)
        
    # 4. Trigger Initial Sourcing Graph
    print("\n[Orchestrator] Invoking LangGraph screening workflow...")
    state = app.invoke(
        {"messages": [HumanMessage(content=jd_text)]},
        config=config
    )
    print_active_shortlist(state)
    
    # 5. Interactive Conversation Loop
    if args.test_mode:
        print("\n--- Automated Test Mode Execution ---")
        
        # Test Query A: Explain rankings
        print("\nTest User Action: Why did Alex rank higher than Bob?")
        explain_why_higher("Alex", "Bob", state)
        
        # Test Action B: Feed refinement inputs to state checkpointer
        feedback = "Actually, change the requirements: Node.js is now a Must-Have."
        print(f"Test User Action: Refining search criteria: '{feedback}'")
        
        state = app.invoke(
            {"last_human_feedback": feedback},
            config=config
        )
        
        print_active_shortlist(state)
        print(f"Evaluation report written successfully to: {state.get('report_path')}")
        print("--- Automated Test Mode Completed successfully ---")
        sys.exit(0)
        
    # Interactive Prompts Loop
    while True:
        try:
            user_input = input("Recruiter > ").strip()
            if not user_input:
                continue
                
            if user_input.lower() in ["approve", "exit", "done", "quit"]:
                print(f"\nFinal Shortlist approved! Evaluation report exported to: {state.get('report_path')}")
                print("Thank you for using the AI Recruiter Sourcing System.")
                break
                
            # Pattern: why did A rank higher than B
            match_why = re.search(
                r'why\s+did\s+(\w+)\s+(?:rank|score)\s+higher\s+than\s+(\w+)',
                user_input,
                re.IGNORECASE
            )
            if match_why:
                explain_why_higher(match_why.group(1), match_why.group(2), state)
                continue
                
            # Otherwise treat as refinement query
            print(f"\n[Orchestrator] Sending feedback: '{user_input}'...")
            state = app.invoke(
                {"last_human_feedback": user_input},
                config=config
            )
            print_active_shortlist(state)
            
        except KeyboardInterrupt:
            print(f"\nSession terminated. Evaluation report exported to: {state.get('report_path')}")
            break
        except Exception as e:
            print(f"An error occurred during interactive execution: {e}")


if __name__ == "__main__":
    main()
