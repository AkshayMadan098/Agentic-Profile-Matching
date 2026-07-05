import os
import sys
import argparse
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agent.state import AgentState
from src.agent.nodes import parse_jd_node, search_resumes_node, rank_candidates_node, generate_report_node

from langgraph.checkpoint.memory import MemorySaver

def build_graph():
    """
    Constructs and compiles the recruitment sourcing state graph with memory checkpointer.
    """
    workflow = StateGraph(AgentState)
    
    # Add workflow nodes
    workflow.add_node("parse_jd", parse_jd_node)
    workflow.add_node("search_resumes", search_resumes_node)
    workflow.add_node("rank_candidates", rank_candidates_node)
    workflow.add_node("generate_report", generate_report_node)
    
    # Establish edges defining workflow execution order
    workflow.add_edge(START, "parse_jd")
    workflow.add_edge("parse_jd", "search_resumes")
    workflow.add_edge("search_resumes", "rank_candidates")
    workflow.add_edge("rank_candidates", "generate_report")
    workflow.add_edge("generate_report", END)
    
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LangGraph Sourcing Pipeline Runner")
    parser.add_argument("--jd", type=str, help="Job Description raw text string")
    parser.add_argument("--jd-file", type=str, help="Path to JD file")
    
    args = parser.parse_args()
    
    jd_content = ""
    if args.jd:
        jd_content = args.jd
    elif args.jd_file:
        if os.path.exists(args.jd_file):
            with open(args.jd_file, "r", encoding="utf-8") as f:
                jd_content = f.read()
        else:
            print(f"Error: JD file not found at: {args.jd_file}")
            sys.exit(1)
    else:
        # Default fallback test JD
        jd_content = (
            "We are looking for a Senior Frontend Developer to lead our team. "
            "Required skills: React, TypeScript. You must have at least 3 years experience. "
            "Nice to have: Docker and containerization knowledge."
        )
        print(f"No job description input provided. Using default test JD:\n{jd_content}\n")
        
    # Compile graph
    app = build_graph()
    print("[Graph] Sourcing pipeline successfully compiled.")
    
    # Setup initial state contract
    initial_state = {
        "messages": [HumanMessage(content=jd_content)],
        "requirements": None,
        "candidates": {},
        "active_shortlist": [],
        "feedback_pending": False,
        "last_human_feedback": None,
        "report_path": None
    }
    
    # Execute workflow graph
    print("[Graph] Triggering compiled workflow execution...")
    config = {"configurable": {"thread_id": "test_sourcing_session"}}
    result_state = app.invoke(initial_state, config=config)
    
    print("\n==========================================")
    print("      Workflow Execution Completed        ")
    print("==========================================")
    print(f"Job Description length: {len(jd_content)} characters")
    print(f"Parsed Requirements:")
    req = result_state.get("requirements", {})
    if req:
        print(f"  - MUST-HAVE Skills: {req.get('must_have_skills')}")
        print(f"  - NICE-TO-HAVE Skills: {req.get('nice_to_have_skills')}")
        print(f"  - Experience Required: {req.get('minimum_experience_years')} years")
    print(f"Candidates Ranked: {len(result_state.get('candidates', {}))}")
    print(f"Top Shortlist Candidate IDs: {result_state.get('active_shortlist')}")
    
    print(f"\nReport Generated at: {result_state.get('report_path')}")
    print("==========================================")
