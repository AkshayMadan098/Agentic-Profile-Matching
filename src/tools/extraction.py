import os
import sys
import re
import argparse
from typing import List, Dict, Any
from pydantic import BaseModel, Field

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

class JobRequirementsSchema(BaseModel):
    must_have_skills: List[str] = Field(description="Core mandatory skills required for the role.")
    nice_to_have_skills: List[str] = Field(description="Optional, preferred or bonus skills for the role.")
    minimum_experience_years: int = Field(description="Minimum years of experience required.")
    preferred_roles: List[str] = Field(description="Desired target job titles or backgrounds.")


def extract_requirements_heuristically(jd_text: str) -> dict:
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


def extract_requirements(jd: str) -> dict:
    """
    Structured extraction tool wrapper. Attempts LLM calls first and falls back to heuristics.
    """
    gemini_key = os.environ.get("GEMINI_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0.0)
            structured_llm = llm.with_structured_output(JobRequirementsSchema)
            res = structured_llm.invoke(jd)
            result = res.dict()
            result["raw_jd"] = jd
            print("[ExtractionTool] Structured requirements parsed via Gemini LLM.")
            return result
        except Exception as e:
            print(f"[ExtractionTool] Gemini extraction failure: {e}. Trying fallback...")
            
    if openai_key:
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
            structured_llm = llm.with_structured_output(JobRequirementsSchema)
            res = structured_llm.invoke(jd)
            result = res.dict()
            result["raw_jd"] = jd
            print("[ExtractionTool] Structured requirements parsed via OpenAI LLM.")
            return result
        except Exception as e:
            print(f"[ExtractionTool] OpenAI extraction failure: {e}. Trying fallback...")
            
    # Default local fallback parsing
    result = extract_requirements_heuristically(jd)
    print("[ExtractionTool] Structured requirements parsed via Local Heuristics engine.")
    return result


def refine_requirements(current_reqs: dict, feedback_text: str) -> dict:
    """
    Updates JobRequirements based on user feedback.
    Detects if a user wants to move a skill to MUST-HAVE or NICE-TO-HAVE.
    """
    new_reqs = current_reqs.copy()
    new_must = list(new_reqs.get("must_have_skills", []))
    new_nice = list(new_reqs.get("nice_to_have_skills", []))
    
    tech_keywords = [
        "React", "Vue", "Angular", "Python", "Django", "Flask", "FastAPI",
        "JavaScript", "TypeScript", "Node.js", "Express", "Kubernetes",
        "Docker", "AWS", "GCP", "Azure", "SQL", "PostgreSQL", "MongoDB",
        "Java", "Go", "Rust", "C++", "Terraform", "CI/CD", "Redux", "GraphQL"
    ]
    
    for tech in tech_keywords:
        pattern_must = r'\b' + re.escape(tech) + r'\b.*(must|required|priority|prioritize|mandatory)'
        pattern_must_alt = r'(must|required|priority|prioritize|mandatory).*\b' + re.escape(tech) + r'\b'
        
        pattern_nice = r'\b' + re.escape(tech) + r'\b.*(nice|preferred|optional|bonus|plus)'
        pattern_nice_alt = r'(nice|preferred|optional|bonus|plus).*\b' + re.escape(tech) + r'\b'
        
        if re.search(pattern_must, feedback_text, re.IGNORECASE) or re.search(pattern_must_alt, feedback_text, re.IGNORECASE):
            if tech not in new_must:
                new_must.append(tech)
            if tech in new_nice:
                new_nice.remove(tech)
            print(f"[ExtractionTool] Promoted {tech} to MUST-HAVE based on feedback.")
            
        elif re.search(pattern_nice, feedback_text, re.IGNORECASE) or re.search(pattern_nice_alt, feedback_text, re.IGNORECASE):
            if tech not in new_nice:
                new_nice.append(tech)
            if tech in new_must:
                new_must.remove(tech)
            print(f"[ExtractionTool] Demoted {tech} to NICE-TO-HAVE based on feedback.")
            
    new_reqs["must_have_skills"] = new_must
    new_reqs["nice_to_have_skills"] = new_nice
    return new_reqs



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Requirements Extractor Tool Testing CLI")
    parser.add_argument("--test-jd", type=str, help="Job description raw text")
    args = parser.parse_args()
    
    jd_text = args.test_jd or (
        "Frontend Developer needed immediately. Required stack: React, TypeScript. "
        "Minimum 5 years experience. Nice to have skills include AWS and Docker."
    )
    
    print(f"Parsing Job Description:\n---\n{jd_text}\n---\n")
    reqs = extract_requirements(jd_text)
    
    print("\nExtraction Output:")
    print(f"MUST-HAVE Skills  : {reqs['must_have_skills']}")
    print(f"NICE-TO-HAVE Skills: {reqs['nice_to_have_skills']}")
    print(f"Min Exp Years     : {reqs['minimum_experience_years']}")
    print(f"Preferred Roles   : {reqs['preferred_roles']}")
