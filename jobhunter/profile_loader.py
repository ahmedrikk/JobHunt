import re
import yaml
from dataclasses import dataclass, field
from typing import List, Dict, Any
from pathlib import Path
from jobhunter.config import PROFILES_DIR

@dataclass
class JobExperience:
    company_and_dates: str
    title: str = ""
    job_type: str = ""
    verified_metrics: List[str] = field(default_factory=list)
    master_bullets: List[str] = field(default_factory=list)

@dataclass
class UserProfile:
    name: Dict[str, str] = field(default_factory=dict)
    contact: Dict[str, str] = field(default_factory=dict)
    online_presence: Dict[str, str] = field(default_factory=dict)
    education: List[Dict[str, str]] = field(default_factory=list)
    certifications: List[Dict[str, Any]] = field(default_factory=list)
    formatting: Dict[str, Any] = field(default_factory=dict)
    style_rules: List[str] = field(default_factory=list)
    bullet_format: Dict[str, Any] = field(default_factory=dict)
    formatting_avoid: List[str] = field(default_factory=list)
    cover_letter_style: Dict[str, Any] = field(default_factory=dict)
    target_roles: List[str] = field(default_factory=list)
    industries: List[str] = field(default_factory=list)
    locations: List[str] = field(default_factory=list)
    deal_breakers: List[str] = field(default_factory=list)
    salary_requirements: Dict[str, Any] = field(default_factory=dict)
    work_experience: List[JobExperience] = field(default_factory=list)
    employers_verification: List[Dict[str, Any]] = field(default_factory=list)
    raw_data: Dict[str, Any] = field(default_factory=dict)

def extract_yaml_blocks(markdown_text: str) -> Dict[str, Any]:
    """Extracts all ```yaml ... ``` blocks from markdown and parses them."""
    yaml_blocks = re.findall(r'```yaml(.*?)```', markdown_text, re.DOTALL)
    parsed_data = {}
    for block in yaml_blocks:
        try:
            # Quick fix for common invalid YAML strings like: - "String" (comment)
            clean_block = re.sub(r'(\s*-\s*"[^"]+")\s*\(([^)]+)\)', r'\1 # (\2)', block)
            
            data = yaml.safe_load(clean_block.strip())
            if isinstance(data, dict):
                parsed_data.update(data)
        except yaml.YAMLError as e:
            print(f"Error parsing YAML block: {e}")
    return parsed_data

def extract_list_under_heading(markdown_text: str, heading: str) -> List[str]:
    """Finds a heading like '### Target Roles' and extracts the bullet list immediately under it."""
    pattern = rf'### (?:{heading})\s*(.*?)(?=\n###|\n---|\n## |\Z)'
    match = re.search(pattern, markdown_text, re.IGNORECASE | re.DOTALL)
    if not match:
        return []
    
    content = match.group(1).strip() if match.group(1) else ""
    items = []
    for line in content.split('\n'):
        line = line.strip()
        # Matches `- `, `* `, `1. `, etc.
        item_match = re.match(r'^[-*0-9]+\.?\s+(.*)', line)
        if item_match:
            items.append(item_match.group(1).strip())
    return items

def extract_work_experience(markdown_text: str) -> List[JobExperience]:
    """Extracts the work experience chunks based on '### Company | Dates' headers under '## WORK EXPERIENCE'"""
    # Extract the full work experience section first
    we_pattern = r'## WORK EXPERIENCE[^\n]*(.*?)(?=\n## |\Z)'
    we_match = re.search(we_pattern, markdown_text, re.DOTALL | re.IGNORECASE)
    
    if not we_match:
        return []
    
    we_content = we_match.group(1)
    
    # Split by '### '
    jobs = []
    job_chunks = re.split(r'\n### (?=[A-Za-z])', we_content)
    
    for chunk in job_chunks:
        if not chunk.strip():
            continue
            
        lines = chunk.split('\n')
        company_dates = lines[0].strip()
        if not company_dates or '|' not in company_dates:
            continue
            
        exp = JobExperience(company_and_dates=company_dates)
        
        # Extract title and type
        title_match = re.search(r'\*\*Title:\*\* (.*)', chunk)
        if title_match:
            exp.title = title_match.group(1).strip()
            
        type_match = re.search(r'\*\*Type:\*\* (.*)', chunk)
        if type_match:
            exp.job_type = type_match.group(1).strip()
            
        # Extract verified metrics
        metrics_match = re.search(r'\*\*Verified Metrics:\*\*\s*(.*?)(?=\n\*\*|\n\n|\Z)', chunk, re.DOTALL)
        if metrics_match:
            metrics_text = metrics_match.group(1).strip()
            exp.verified_metrics = [line.strip('- ').strip() for line in metrics_text.split('\n') if line.strip().startswith('-')]
            
        # Extract master bullets (usually in a ``` block)
        bullets_match = re.search(r'\*\*Master Bullets.*?\*\*\s*```(.*?)```', chunk, re.DOTALL | re.IGNORECASE)
        if bullets_match:
            bullets_text = bullets_match.group(1).strip()
            exp.master_bullets = [line.strip('- ').strip() for line in bullets_text.split('\n') if line.strip().startswith('-')]
            
        jobs.append(exp)
        
    return jobs

def load_profile(user_name: str) -> UserProfile:
    """Loads a user profile from the profiles directory."""
    profile_path = PROFILES_DIR / f"USER_PROFILE_{user_name.upper()}.md"
    if not profile_path.exists():
        raise FileNotFoundError(f"Profile not found for user: {user_name} at {profile_path}")
        
    md_content = profile_path.read_text()
    
    # 1. Extract YAML configs
    yaml_data = extract_yaml_blocks(md_content)
    
    # 2. Extract lists
    target_roles = extract_list_under_heading(md_content, "Target Roles \\(Priority Order\\)|Target Roles")
    industries = extract_list_under_heading(md_content, "Target Industries")
    locations = extract_list_under_heading(md_content, "Location Preferences")
    deal_breakers = extract_list_under_heading(md_content, "Deal Breakers")
    salary_reqs_list = extract_list_under_heading(md_content, "Salary Requirements")
    
    salary_reqs = {}
    for req in salary_reqs_list:
        if ':' in req:
            key, val = req.split(':', 1)
            salary_reqs[key.strip()] = val.strip()

    # 3. Extract work experience
    work_exps = extract_work_experience(md_content)

    # 4. Assemble profile
    profile = UserProfile(
        name=yaml_data.get('name', {}),
        contact=yaml_data.get('contact', {}),
        online_presence=yaml_data.get('online_presence', {}),
        education=yaml_data.get('education', []),
        certifications=yaml_data.get('certifications', []),
        formatting=yaml_data.get('formatting', {}),
        style_rules=yaml_data.get('style_rules', []),
        bullet_format=yaml_data.get('bullet_format', {}),
        formatting_avoid=yaml_data.get('avoid', []),
        cover_letter_style=yaml_data.get('cover_letter_style', {}),
        employers_verification=yaml_data.get('employers', []),
        target_roles=target_roles,
        industries=industries,
        locations=locations,
        deal_breakers=deal_breakers,
        salary_requirements=salary_reqs,
        work_experience=work_exps,
        raw_data=yaml_data
    )
    
    # Optional cover letter structure parsing, Ahmed uses a dictionary under 'structure'
    if 'structure' in yaml_data and isinstance(yaml_data['structure'], list) and not profile.cover_letter_style:
        # If it wasn't nested properly, try to pull it
        pass

    return profile

if __name__ == "__main__":
    # Test loading ahmed's profile
    try:
        profile = load_profile("ahmed")
        print(f"Loaded profile for: {profile.name.get('full')}")
        print(f"Roles: {len(profile.target_roles)}")
        print(f"Experiences: {len(profile.work_experience)}")
        if profile.work_experience:
            print(f"First job bullets: {len(profile.work_experience[0].master_bullets)}")
    except Exception as e:
        print(f"Error: {e}")
