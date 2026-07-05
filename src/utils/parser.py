import os
import re
import pdfplumber

def parse_resume(file_path: str) -> str:
    """
    Parses a resume file based on its extension and returns the plain text content.
    Supported extensions: .txt, .md, .pdf
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Resume file not found at: {file_path}")
        
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == ".pdf":
        text_content = []
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
            return "\n".join(text_content)
        except Exception as e:
            raise RuntimeError(f"Error parsing PDF file {file_path}: {str(e)}")
            
    elif ext in [".txt", ".md"]:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            raise RuntimeError(f"Error reading text file {file_path}: {str(e)}")
            
    else:
        raise ValueError(f"Unsupported file extension: {ext}. Only .pdf, .txt, and .md are supported.")

def extract_metadata(text: str) -> dict:
    """
    Extracts basic candidate metadata (Name, Email, Phone, Skills) from resume text
    using regular expressions and simple heuristics.
    """
    metadata = {
        "name": "Unknown Candidate",
        "email": "",
        "phone": "",
        "skills": []
    }
    
    # 1. Extract Email
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    email_match = re.search(email_pattern, text)
    if email_match:
        metadata["email"] = email_match.group(0)
        
    # 2. Extract Phone (various formats: +1-555-555-5555, (555) 555-5555, etc.)
    phone_pattern = r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
    phone_match = re.search(phone_pattern, text)
    if phone_match:
        metadata["phone"] = phone_match.group(0)
        
    # 3. Extract Name (Heuristic: usually the first non-empty line of the resume,
    # or the first 2-3 words on that line, unless it's a heading like 'Resume' or 'CV')
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if lines:
        for line in lines[:3]:
            # Clean header patterns
            if re.search(r'(resume|cv|curriculum vitae|candidate|profile)', line, re.IGNORECASE):
                continue
            # Words count: standard names are 2-3 words
            words = line.split()
            if 1 <= len(words) <= 4:
                # Clean punctuation if line is name
                cleaned_name = re.sub(r'[^\w\s-]', '', line).strip()
                if cleaned_name:
                    metadata["name"] = cleaned_name
                    break
                
    # 4. Extract Skills (Check presence of common programming/technical skills)
    common_skills = [
        "Python", "JavaScript", "TypeScript", "React", "Vue", "Angular", "Node.js", 
        "Django", "Flask", "FastAPI", "Express", "Kubernetes", "Docker", "AWS", 
        "GCP", "Azure", "SQL", "PostgreSQL", "MongoDB", "HTML", "CSS", "Java", 
        "Go", "Rust", "C++", "Git", "CI/CD", "Terraform", "Redux", "GraphQL"
    ]
    
    found_skills = []
    for skill in common_skills:
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text, re.IGNORECASE):
            found_skills.append(skill)
            
    metadata["skills"] = found_skills
    return metadata
