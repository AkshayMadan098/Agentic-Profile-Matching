import os
import re
from typing import Dict, List, Any
from langchain_core.messages import BaseMessage
from src.agent.state import AgentState, JobRequirements, CandidateEvaluation
from src.database.vector_store import get_vector_store
from src.tools.extraction import extract_requirements
from src.tools.evaluation import compare_candidates, generate_interview_questions

def extract_requirements_heuristically(jd_text: str) -> JobRequirements:
    """
    Heuristic parser to extract skills, experience and roles from JD text.
    Acts as a robust fallback and default schema engine.
    """
    sentences = re.split(r'[.!\n]+', jd_text)
    
    must_have_skills = []
    nice_to_have_skills = []
    minimum_experience_years = 0
    preferred_roles = []
    
    tech_keywords = [
        "React", "Vue", "Angular", "Python", "Django", "Flask", "FastAPI",
        "JavaScript", "TypeScript", "Node.js", "Express", "Kubernetes",
        "Docker", "AWS", "GCP", "Azure", "SQL", "PostgreSQL", "MongoDB",
        "Java", "Go", "Rust", "C++", "Terraform", "CI/CD", "Redux", "GraphQL"
    ]
    
    # Parse experience (e.g. "3+ years", "5 years")
    exp_match = re.search(r'\b(\d+)\+?\s*years?\b', jd_text, re.IGNORECASE)
    if exp_match:
        minimum_experience_years = int(exp_match.group(1))
        
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
            
        found_techs = []
        for tech in tech_keywords:
            if re.search(r'\b' + re.escape(tech) + r'\b', sentence, re.IGNORECASE):
                found_techs.append(tech)
                
        if not found_techs:
            continue
            
        # Check requirement sentences
        is_required = any(word in sentence.lower() for word in ["require", "must", "essential", "need", "minimum", "should have", "have experience in"])
        is_preferred = any(word in sentence.lower() for word in ["preferred", "nice to have", "plus", "bonus", "desired", "optional", "like"])
        
        for tech in found_techs:
            if is_required:
                if tech not in must_have_skills:
                    must_have_skills.append(tech)
            elif is_preferred:
                if tech not in nice_to_have_skills:
                    nice_to_have_skills.append(tech)
            else:
                # Default: if unspecified, add to must_have_skills
                if tech not in must_have_skills and tech not in nice_to_have_skills:
                    must_have_skills.append(tech)
                    
    # Clean duplicates
    nice_to_have_skills = [t for t in nice_to_have_skills if t not in must_have_skills]
    
    # If no requirements were extracted, sweep the entire text for tech terms
    if not must_have_skills and not nice_to_have_skills:
        for tech in tech_keywords:
            if re.search(r'\b' + re.escape(tech) + r'\b', jd_text, re.IGNORECASE):
                must_have_skills.append(tech)
                
    return {
        "must_have_skills": must_have_skills,
        "nice_to_have_skills": nice_to_have_skills,
        "minimum_experience_years": minimum_experience_years if minimum_experience_years > 0 else 3,
        "preferred_roles": [],
        "raw_jd": jd_text
    }


def parse_jd_node(state: AgentState) -> dict:
    """
    Node: Parse JD
    Reads the latest message content (Job Description) or refines requirements if feedback is active.
    """
    feedback = state.get("last_human_feedback")
    reqs = state.get("requirements")
    
    if reqs and feedback:
        from src.tools.extraction import refine_requirements
        print(f"[Node: Parse JD] Refining requirements based on human feedback: '{feedback}'")
        new_reqs = refine_requirements(reqs, feedback)
        return {"requirements": new_reqs, "last_human_feedback": None}
        
    print("[Node: Parse JD] Parsing Job Description...")
    # Get last message content containing JD
    last_message = state["messages"][-1]
    jd_text = last_message.content
    
    # Use structured extraction tool
    requirements = extract_requirements(jd_text)
    
    print(f"Parsed Requirements: Must-haves: {requirements['must_have_skills']}, Nice-to-haves: {requirements['nice_to_have_skills']}")
    return {"requirements": requirements}


def search_resumes_node(state: AgentState) -> dict:
    """
    Node: Search Resumes
    Formulates a search query and retrieves matching resumes from the vector store.
    Uses a multi-round screening funnel:
      1. Broad Retrieval: Retrieve up to 20 matching profiles from Vector DB.
      2. Funnel Filter: Perform fast keyword-matching heuristics to filter down to the top 5 candidates.
    """
    print("[Node: Search Resumes] Sourcing candidates from vector database...")
    requirements = state["requirements"]
    
    # Formulate query from requirements
    must_haves = requirements.get("must_have_skills", [])
    nice_haves = requirements.get("nice_to_have_skills", [])
    query = " ".join(must_haves + nice_haves)
    
    if not query:
        query = "Software Engineer developer"
        
    store = get_vector_store()
    # Broad retrieval: query up to 20 candidate matches
    matches = store.query(query, n_results=20)
    print(f"Sourced {len(matches)} initial match(es) from Vector DB. Applying first-stage funnel filter...")
    
    # Fast filtering step (Funnel Round 1)
    scored_matches = []
    for match in matches:
        text = match["document"].lower()
        score = 0
        for skill in must_haves:
            if re.search(r'\b' + re.escape(skill.lower()) + r'\b', text):
                score += 10
        for skill in nice_haves:
            if re.search(r'\b' + re.escape(skill.lower()) + r'\b', text):
                score += 3
        scored_matches.append((match, score))
        
    # Sort by fast score descending
    scored_matches.sort(key=lambda x: x[1], reverse=True)
    top_matches = [m[0] for m in scored_matches[:5]]
    
    candidates = {}
    for match in top_matches:
        cand_id = match["id"]
        meta = match["metadata"]
        
        skills = meta.get("skills", [])
        if isinstance(skills, str):
            skills = [s.strip() for s in skills.split(",") if s.strip()]
            
        candidates[cand_id] = {
            "candidate_id": cand_id,
            "name": meta.get("name", "Unknown Candidate"),
            "skills": skills,
            "match_score": 0.0,
            "matched_must_have": [],
            "missing_must_have": [],
            "matched_nice_to_have": [],
            "missing_nice_to_have": [],
            "strengths": [],
            "gaps": [],
            "status": "Sourced",
            "reasoning": f"Retrieved via vector similarity search. Score: {match['score']:.4f}"
        }
        
    print(f"Funnel selected top {len(candidates)} candidate(s) for deep evaluation.")
    return {"candidates": candidates}


def rank_candidates_node(state: AgentState) -> dict:
    """
    Node: Rank Candidates
    Evaluates each candidate's resume content against must-have and nice-to-have requirements,
    calculates a match score, and updates the shortlist rankings.
    """
    print("[Node: Rank Candidates] Ranking and scoring candidates...")
    reqs = state["requirements"]
    candidates = state["candidates"].copy()
    
    must_haves = reqs["must_have_skills"]
    nice_haves = reqs["nice_to_have_skills"]
    min_exp = reqs["minimum_experience_years"]
    
    store = get_vector_store()
    
    for cand_id, eval_info in candidates.items():
        # Retrieve candidate raw document to search skills in detail
        matches = store.query(eval_info["name"], n_results=5)
        doc_text = ""
        for m in matches:
            if m["id"] == cand_id:
                doc_text = m["document"]
                break
                
        # Parse candidate skills
        cand_skills = eval_info.get("skills", [])
        if not cand_skills:
            # Fallback: extract using parser logic on the raw text
            from src.utils.parser import extract_metadata
            extracted = extract_metadata(doc_text)
            cand_skills = extracted.get("skills", [])
            
        # Match Must-Haves
        matched_must = []
        missing_must = []
        for skill in must_haves:
            pattern = r'\b' + re.escape(skill) + r'\b'
            if re.search(pattern, doc_text, re.IGNORECASE) or skill in cand_skills:
                matched_must.append(skill)
            else:
                missing_must.append(skill)
                
        # Match Nice-to-Haves
        matched_nice = []
        missing_nice = []
        for skill in nice_haves:
            pattern = r'\b' + re.escape(skill) + r'\b'
            if re.search(pattern, doc_text, re.IGNORECASE) or skill in cand_skills:
                matched_nice.append(skill)
            else:
                missing_nice.append(skill)
                
        # Scored Formula
        # MUST-HAVE represents 70% weight, NICE-TO-HAVE represents 30% weight
        must_score = (len(matched_must) / len(must_haves)) if must_haves else 1.0
        nice_score = (len(matched_nice) / len(nice_haves)) if nice_haves else 1.0
        
        final_score = (must_score * 70.0) + (nice_score * 30.0)
        
        # Calculate experience years if mentioned in text
        exp_match = re.search(r'\b(\d+)\+?\s*years?(?:\s+of)?\s*experience\b', doc_text, re.IGNORECASE)
        cand_exp = int(exp_match.group(1)) if exp_match else min_exp
        
        # Penalyze if experience is below required
        if cand_exp < min_exp:
            final_score = max(0.0, final_score - 15.0)
            
        # Status assignment
        if final_score >= 70.0 and len(missing_must) == 0:
            status = "Shortlisted"
        elif final_score >= 50.0:
            status = "Borderline"
        else:
            status = "Rejected"
            
        # Formulate reasoning, strengths and gaps
        strengths = [f"Matches MUST-HAVE: {skill}" for skill in matched_must] + \
                    [f"Matches NICE-TO-HAVE: {skill}" for skill in matched_nice]
        
        gaps = [f"Missing REQUIRED: {skill}" for skill in missing_must] + \
               [f"Missing PREFERRED: {skill}" for skill in missing_nice]
               
        if cand_exp < min_exp:
            gaps.append(f"Has {cand_exp} years of experience (Role requires {min_exp})")
            
        reasoning = f"Matched {len(matched_must)}/{len(must_haves)} required skills and {len(matched_nice)}/{len(nice_haves)} preferred skills."
        
        candidates[cand_id].update({
            "match_score": round(final_score, 1),
            "matched_must_have": matched_must,
            "missing_must_have": missing_must,
            "matched_nice_to_have": matched_nice,
            "missing_nice_to_have": missing_nice,
            "strengths": strengths,
            "gaps": gaps,
            "status": status,
            "reasoning": reasoning,
            "experience": cand_exp
        })
        
    # Sort candidates by score descending, with years of experience as a tie-breaker
    sorted_shortlist = sorted(
        candidates.keys(),
        key=lambda k: (candidates[k]["match_score"], candidates[k].get("experience", 0)),
        reverse=True
    )
    
    # Calculate explainability rank changes
    old_shortlist = state.get("active_shortlist", [])
    rank_explanations = []
    
    if old_shortlist:
        for index, cand_id in enumerate(sorted_shortlist, 1):
            name = candidates[cand_id]["name"]
            if cand_id in old_shortlist:
                old_index = old_shortlist.index(cand_id) + 1
                if old_index != index:
                    diff = old_index - index
                    direction = "rose" if diff > 0 else "fell"
                    reason = ""
                    if direction == "rose":
                        matched_skills = candidates[cand_id]["matched_must_have"] + candidates[cand_id]["matched_nice_to_have"]
                        reason = f" due to strong match with requirements ({', '.join(matched_skills[:2])})"
                    rank_explanations.append(
                        f"Candidate {name} {direction} to Rank #{index} (previously #{old_index}){reason}."
                    )
            else:
                rank_explanations.append(f"Candidate {name} entered the shortlist at Rank #{index}.")
                
    if rank_explanations:
        print("\n--- Rank Changes & Explainability ---")
        for exp in rank_explanations:
            print(exp)
        print("-------------------------------------\n")
        
    print(f"Ranking complete. Shortlist: {sorted_shortlist}")
    return {
        "candidates": candidates,
        "active_shortlist": sorted_shortlist,
        "last_human_feedback": None
    }


def generate_report_node(state: AgentState) -> dict:
    """
    Node: Generate Report
    Compiles JobRequirements and CandidateEvaluations into a markdown file report.
    Also leverages comparison and interview tools to enrich output.
    """
    print("[Node: Generate Report] Generating markdown report...")
    reqs = state["requirements"]
    candidates = state["candidates"]
    shortlist = state["active_shortlist"]
    
    os.makedirs("data/outputs", exist_ok=True)
    report_path = "data/outputs/report.md"
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Candidate Evaluation & Sourcing Report\n\n")
        
        f.write("## 1. Job Description Requirements Overview\n")
        f.write(f"- **MUST-HAVE Skills**: {', '.join(reqs['must_have_skills']) if reqs['must_have_skills'] else 'None'}\n")
        f.write(f"- **NICE-TO-HAVE Skills**: {', '.join(reqs['nice_to_have_skills']) if reqs['nice_to_have_skills'] else 'None'}\n")
        f.write(f"- **Min Experience Required**: {reqs['minimum_experience_years']} years\n\n")
        
        f.write("## 2. Shortlisted Candidates Ranking\n\n")
        f.write("| Rank | ID | Name | Match Score | Status | Key Matches |\n")
        f.write("| :--- | :--- | :--- | :--- | :--- | :--- |\n")
        
        for rank, cand_id in enumerate(shortlist, 1):
            cand = candidates[cand_id]
            matched = cand["matched_must_have"] + cand["matched_nice_to_have"]
            f.write(f"| {rank} | {cand_id} | {cand['name']} | {cand['match_score']}% | **{cand['status']}** | {', '.join(matched)} |\n")
            
        f.write("\n## 3. Detailed Evaluations\n\n")
        for cand_id in shortlist:
            cand = candidates[cand_id]
            f.write(f"### {cand['name']} ({cand_id})\n")
            f.write(f"- **Match Score**: {cand['match_score']}%\n")
            f.write(f"- **Status**: {cand['status']}\n")
            
            # Phase 5: Structured Recommendation
            rec = "Strong Hire" if cand["match_score"] >= 75.0 and len(cand["missing_must_have"]) == 0 else \
                  "Hire" if cand["match_score"] >= 60.0 and len(cand["missing_must_have"]) == 0 else \
                  "Borderline / Evaluate Gaps" if cand["status"] == "Borderline" else \
                  "No Hire"
            f.write(f"- **Recommendation**: **{rec}**\n")
            f.write(f"- **Evaluation Details**: {cand['reasoning']}\n\n")
            
            f.write("#### Strengths\n")
            if cand["strengths"]:
                for s in cand["strengths"]:
                    f.write(f"- {s}\n")
            else:
                f.write("- No specific strengths matching the requirements.\n")
                
            f.write("\n#### Gaps / Areas to Validate\n")
            if cand["gaps"]:
                for g in cand["gaps"]:
                    f.write(f"- {g}\n")
            else:
                f.write("- Fully matches requirements. No significant gaps.\n")
                
            # Phase 5: Borderline Coaching tips
            if cand["status"] == "Borderline":
                f.write("\n> [!TIP]\n")
                f.write(f"> **Interview Coaching Tip for {cand['name']}**:\n")
                missing_skills = cand["missing_must_have"] + cand["missing_nice_to_have"]
                if missing_skills:
                    f.write(f"> This candidate is borderline. Focus technical interview screening questions heavily on validating their practical experience with **{', '.join(missing_skills)}**.\n")
                else:
                    f.write("> This candidate is borderline due to minor gaps. Validate their project architectural decision-making and stack migration strategies.\n")
            f.write("\n---\n\n")
            
        # Bind compare candidates tool
        if len(shortlist) > 1:
            f.write("## 4. Side-by-Side Candidate Comparison Matrix\n\n")
            comparison_md = compare_candidates(shortlist)
            f.write(comparison_md)
            f.write("\n\n---\n\n")
            
        # Bind interview questions generator tool
        f.write("## 5. Tailored Interview Screening Questions\n\n")
        for cand_id in shortlist:
            cand = candidates[cand_id]
            f.write(f"### Screening Questions for {cand['name']} ({cand_id})\n")
            questions = generate_interview_questions(cand_id, jd_text=reqs.get("raw_jd"))
            for idx, q in enumerate(questions, 1):
                q_clean = q.lstrip(" -1234567890.")
                f.write(f"{idx}. {q_clean}\n")
            f.write("\n")
            
    print(f"Report successfully saved to: {report_path}")
    return {"report_path": report_path}
