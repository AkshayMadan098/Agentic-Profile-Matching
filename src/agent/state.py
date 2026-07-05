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
    match_score: float
    matched_must_have: List[str]
    missing_must_have: List[str]
    matched_nice_to_have: List[str]
    missing_nice_to_have: List[str]
    strengths: List[str]
    gaps: List[str]
    status: str  # 'Sourced' | 'Shortlisted' | 'Rejected' | 'Borderline'
    reasoning: str

class AgentState(TypedDict):
    messages: List[BaseMessage]
    requirements: Optional[JobRequirements]
    candidates: Dict[str, CandidateEvaluation]  # candidate_id -> evaluation details
    active_shortlist: List[str]                 # sorted list of candidate_ids
    feedback_pending: bool
    last_human_feedback: Optional[str]
    report_path: Optional[str]
