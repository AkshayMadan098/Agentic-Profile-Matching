# Edge Cases & Mitigation Strategies

This document defines key system edge cases for the Candidate Matching and Screening Agent, outlining how the system handles errors, system constraints, and unexpected inputs.

---

## 1. Resume Parsing & Processing Edge Cases

| Edge Case | Risk | Mitigation Strategy |
| :--- | :--- | :--- |
| **Malformed or Protected PDFs** | System crashes during parsing; empty text extracted. | Implement format validation checks. Detect locked/encrypted files, returning a structured error message indicating the file needs manual decryption before processing. |
| **Scanned Images (No Text Layer)** | `pdfplumber` or text parsers extract zero bytes. | Fallback check: If character count extracted is below a minimum threshold (e.g. 50 characters) but file size is large, log a warning and prompt the user to run OCR (Optical Character Recognition) processing. |
| **Extremely Long Resumes / Academic CVs** | Context window overflow or token exhaustion during LLM screening. | Truncation & Summarization: If text exceeds a token limit (e.g., 4000 tokens), run a preprocessing summarization step to compress core sections (Experience, Projects, Education) before state storage. |
| **Non-Standard Character Encodings** | Mojibake (garbled characters) indexes wrong keywords in the Vector DB. | Enforce standard UTF-8 parsing with fallback encodings (`latin1`, `utf-16`) during resume decoding steps. |

---

## 2. Job Description (JD) Extraction Edge Cases

| Edge Case | Risk | Mitigation Strategy |
| :--- | :--- | :--- |
| **Vague or Contradictory JDs** | Extractor fails to parse skills or creates impossible constraints (e.g., "10 years experience in React"). | Parser LLM schema returns a confidence score. If criteria extraction yields zero MUST-HAVE elements, default to a fallback validation node that queries the user to clarify. |
| **JD Overload (Too Many Requirements)** | Searches fail to find any matches due to over-constraining criteria. | Allow the extractor to score the relative weights of requirements. If candidate retrieval yields zero hits, relax nice-to-have parameters first, followed by soft must-haves. |

---

## 3. RAG Retrieval & Scoring Edge Cases

| Edge Case | Risk | Mitigation Strategy |
| :--- | :--- | :--- |
| **Zero Retrieval Results** | Search query returns no matches because no candidates meet stack criteria. | Fallback retrieval expansion: Gradually broaden query parameters (e.g., query for "JavaScript" instead of "TypeScript + Svelte"). Alert user: *"No exact matches found. Expanding search criteria..."* |
| **Semantic Drift / Keyword Halo** | A candidate mentions "Python" once under "Interests" and is ranked as a Python expert. | Weighted scoring: Segment candidate resume sections. Matches found in "Work Experience" or "Core Skills" carry higher coefficient multipliers than matches in "Interests" or "Introduction". |
| **Multi-Candidate Score Ties** | Multiple candidates receive identical match percentages (e.g., three candidates tie at 85%). | Tie-breaker logic: Implement secondary sorting criteria, such as direct years of experience, or flag the candidates for a manual side-by-side LLM comparative check. |

---

## 4. Graph Workflow & Loop Edge Cases

| Edge Case | Risk | Mitigation Strategy |
| :--- | :--- | :--- |
| **Infinite Re-ranking Loops** | User submits feedback that creates circular state re-ranking loops. | Introduce a search-depth counter in `AgentState`. If a user repeats feedback loops more than 5 times without finalization, flag a review prompt requesting direct parameters adjustments. |
| **Stale State on Abrupt JD Changes** | Recruiter changes the JD completely mid-conversation, retaining outdated candidates. | Reset protocol: If the user provides a completely new JD, purge the previous `candidates` list and reset the `active_shortlist` state properties, keeping only message history. |
| **Session Disconnects Mid-Checkpoint** | State is locked or corruption occurs. | Persistent state checkpointing via local SQLite db (`SqliteSaver`). Session states are flushed to disk after every node completion, allowing clean resumes upon restarts. |
