# PROJECT: JobHunter - Agentic Job Application Assistant

## OVERVIEW
Build an agentic Python bot that automates job discovery, hiring manager identification, and resume tailoring. The system should operate autonomously once given a target job search query.

**Key Files:**
- `JOBHUNTER_SPEC.md` (this file) - Technical implementation spec
- `USER_PROFILE_AHMED.md` - Complete user profile with experience, metrics, formatting rules
- `USER_PROFILE_TEMPLATE.md` - Blank template for additional users
- `JOBHUNTER_PROFILE_SYSTEM.md` - How the bot uses profiles

---

## TECH STACK
- Python 3.11+
- Playwright or Selenium (browser automation for LinkedIn)
- BeautifulSoup4 + requests (Indeed scraping)
- OpenAI/Anthropic API (for resume tailoring via Claude)
- SQLite (job tracking database)
- Rich (CLI output formatting)
- python-docx + pdfkit (resume generation)
- LaTeX (for PDF generation with Charter serif font)

---

## PROJECT STRUCTURE
```
jobhunter/
├── main.py                 # CLI entry point
├── config.py               # API keys, user preferences, target roles
├── database/
│   └── jobs.db             # SQLite: tracked jobs, applications, statuses
├── scrapers/
│   ├── indeed_scraper.py   # Indeed job scraping
│   ├── linkedin_scraper.py # LinkedIn job + hiring manager scraping
│   └── base_scraper.py     # Abstract base class
├── enrichment/
│   ├── hiring_manager.py   # Find hiring manager from LinkedIn/company page
│   └── company_research.py # Company context for resume tailoring
├── resume/
│   ├── parser.py           # Parse master resume (PDF/DOCX)
│   ├── tailor.py           # LLM-powered resume customization
│   ├── templates/          # LaTeX/DOCX templates
│   │   └── charter_serif.tex
│   └── generator.py        # Output final resume PDF
├── outreach/
│   ├── email_drafter.py    # Draft personalized outreach emails
│   └── linkedin_message.py # Draft LinkedIn connection requests
├── agents/
│   ├── orchestrator.py     # Main agentic loop
│   └── decision_engine.py  # Fit scoring, prioritization
└── data/
    ├── profiles/
    │   ├── USER_PROFILE_AHMED.md      # Ahmed's complete profile
    │   ├── USER_PROFILE_TEMPLATE.md   # Template for new users
    │   └── active_user.txt            # Current active user
    ├── master_resume_ahmed.pdf
    └── output/                         # Generated resumes go here
```

---

## USER PROFILE SYSTEM

### Loading User Profile
The bot reads from `data/profiles/USER_PROFILE_[NAME].md` which contains:
- Contact information
- Target roles (prioritized list)
- Salary requirements and deal breakers
- Complete work experience with master bullets
- Verified metrics (only use these, never fabricate)
- Skills inventory
- Resume formatting rules (NON-NEGOTIABLE)
- Cover letter style preferences
- Role-specific positioning strategies

### Multi-User Support
```bash
# Set active user
$ jobhunter user set ahmed

# Create new user from template
$ jobhunter user create aashay

# List all users
$ jobhunter user list
```

### Profile-Driven Tailoring
The system NEVER fabricates experience. It:
1. Reads master bullets from the user profile
2. Selects relevant bullets based on JD keywords
3. Rewords to match JD language (while keeping facts true)
4. Applies user's specific formatting rules

---

## CORE FUNCTIONALITY

### 1. CONFIGURATION (config.py + preferences.yaml)

```yaml
# preferences.yaml
user:
  profile_path: "./data/profiles/USER_PROFILE_AHMED.md"
  master_resume: "./data/master_resume_ahmed.pdf"

job_search:
  titles:
    - "Creative Strategist"
    - "Video Producer"
    - "AI Producer"
    - "Content Strategist"
    - "Marketing Manager"
  locations:
    - "Chicago, IL"
    - "Remote"
  salary_min: 70000
  salary_max: 130000
  job_types: ["full-time", "contract"]
  exclude_companies: ["Meta", "TekSystems"]  # Current employer
  
resume:
  output_format: "pdf"  # or "docx"
  template: "charter_serif"  # Match existing resume style
  
llm:
  provider: "anthropic"
  model: "claude-sonnet-4-20250514"
  api_key_env: "ANTHROPIC_API_KEY"
```

---

### 2. INDEED SCRAPER (scrapers/indeed_scraper.py)

```python
"""
Indeed Job Scraper

Responsibilities:
1. Search Indeed for jobs matching criteria from user profile
2. Extract: job_id, title, company, location, salary, description, posted_date, apply_url
3. Handle pagination (scrape up to N pages)
4. Rate limiting (2-3 second delays between requests)
5. Store results in SQLite

Key functions:
- search_jobs(query: str, location: str, pages: int = 5) -> List[Job]
- get_job_details(job_id: str) -> JobDetails
- parse_salary(salary_text: str) -> Tuple[int, int]  # min, max

Notes:
- Indeed has anti-bot measures. Use rotating user agents.
- If blocked, fall back to Indeed RSS feeds or API alternatives.
- Store raw HTML for debugging.
"""
```

---

### 3. LINKEDIN SCRAPER (scrapers/linkedin_scraper.py)

```python
"""
LinkedIn Job + Profile Scraper

Responsibilities:
1. Authenticate via browser automation (Playwright)
2. Search LinkedIn Jobs matching criteria
3. Extract job details including "Posted by" information
4. Navigate to poster's profile to get hiring manager details
5. Search company page for likely hiring managers if not shown

Key functions:
- login(email: str, password: str) -> Session
- search_jobs(query: str, location: str) -> List[LinkedInJob]
- get_job_poster(job_url: str) -> Optional[HiringManager]
- find_hiring_manager(company: str, department: str) -> List[HiringManager]
- get_profile_details(profile_url: str) -> ProfileData

HiringManager schema:
{
    "name": str,
    "title": str,
    "linkedin_url": str,
    "email": Optional[str],  # If discoverable
    "company": str,
    "department": str,
    "connection_degree": int  # 1st, 2nd, 3rd
}

Anti-detection measures:
- Random delays (3-7 seconds between actions)
- Human-like scrolling
- Session persistence (don't re-login every run)
- Respect rate limits (max 100 profiles/day)

IMPORTANT: LinkedIn scraping violates ToS. Implement:
- Headless browser with realistic fingerprint
- Proxy rotation (optional)
- Session cookies caching
- Graceful degradation if blocked
"""
```

---

### 4. HIRING MANAGER FINDER (enrichment/hiring_manager.py)

```python
"""
Hiring Manager Discovery

Strategy hierarchy:
1. LinkedIn job post "Posted by" field (most accurate)
2. LinkedIn company page -> filter by department + "Manager/Director/Head"
3. Company website -> About/Team page scraping
4. Hunter.io or similar API for email patterns
5. Google search: "{company} {department} hiring manager linkedin"

Key functions:
- find_from_job_post(job: Job) -> Optional[HiringManager]
- find_from_company_page(company: str, role_department: str) -> List[HiringManager]
- find_email(name: str, company: str, domain: str) -> Optional[str]
- rank_candidates(managers: List[HiringManager], job: Job) -> List[HiringManager]

Ranking logic:
- Title contains "Hiring" or "Talent" = +3
- Title contains target department (e.g., "Marketing") = +2
- Title is "Director" or "VP" = +1
- 1st degree connection = +2
- Recently posted jobs = +1
"""
```

---

### 5. RESUME PARSER (resume/parser.py)

```python
"""
Master Resume Parser

NOTE: For users with USER_PROFILE_[NAME].md, skip PDF parsing and load directly
from the profile's structured data. The profile contains pre-parsed master bullets.

Responsibilities:
1. Load user profile from markdown
2. Parse master bullets and categorize by job
3. Tag bullets with keywords for matching

Key functions:
- load_profile(profile_path: str) -> UserProfile
- get_master_bullets(profile: UserProfile) -> List[TaggedBullet]
- get_verified_metrics(profile: UserProfile) -> Dict[str, Any]

Output schema (from profile):
{
    "contact": {...},
    "experience": [
        {
            "company": str,
            "title": str,
            "location": str,
            "dates": str,
            "master_bullets": [str],
            "verified_metrics": [str],
            "tags": ["marketing", "video", "ai"]
        }
    ],
    "education": [...],
    "skills": {...},
    "certifications": [...],
    "formatting_rules": {...}
}
"""
```

---

### 6. RESUME TAILOR (resume/tailor.py) - CRITICAL COMPONENT

```python
"""
LLM-Powered Resume Tailoring

This is the brain of the system. Uses Claude to:
1. Analyze JD for key requirements, keywords, priorities
2. Score fit between user profile and JD (check deal breakers first)
3. Select most relevant bullets from master bullets bank
4. Rewrite bullets to match JD language (without fabricating)
5. Adjust skills section to prioritize JD keywords
6. Apply user's specific formatting rules

Key functions:
- analyze_jd(job_description: str) -> JDAnalysis
- score_fit(profile: UserProfile, jd: JDAnalysis) -> FitScore
- select_bullets(profile: UserProfile, jd: JDAnalysis) -> List[Bullet]
- tailor_bullet(bullet: str, jd: JDAnalysis, profile: UserProfile) -> str
- generate_tailored_resume(profile: UserProfile, jd: JDAnalysis) -> TailoredResume

JDAnalysis schema:
{
    "title": str,
    "company": str,
    "department": str,
    "required_skills": List[str],
    "preferred_skills": List[str],
    "years_experience": int,
    "keywords": List[str],  # Exact phrases to mirror
    "tone": str,  # "corporate", "startup", "creative", "academic"
    "deal_breakers": List[str],
    "fit_score": int,  # 0-100
    "apply_recommendation": bool,
    "positioning": str  # "video", "marketing", "ai", "academic", "lgbtq"
}
"""

TAILORING_PROMPT = '''
You are a resume optimization expert. Your task is to tailor a resume for a specific job.

## JOB DESCRIPTION
{job_description}

## USER PROFILE
{user_profile_json}

## FORMATTING RULES (NON-NEGOTIABLE)
{formatting_rules}

Key rules:
- No em dashes (--), use regular dashes (-)
- Use % symbol, never write "percent"
- XYZ format for bullets: Action + Quantifiable Result + Tools/Skills
- Match exact job title from JD
- One page unless 10+ years experience
- Charter serif font

## INSTRUCTIONS
1. Determine the job category: video, marketing, ai, academic, or lgbtq
2. Use the positioning strategy from the profile for that category
3. Select the most relevant master bullets (DO NOT fabricate new ones)
4. Reword bullets to incorporate JD keywords while keeping facts accurate
5. Use ONLY verified metrics from the profile - never invent statistics
6. Apply all formatting rules exactly

## OUTPUT
Return a JSON object with:
{
    "tailored_title": str,  # Match JD title exactly
    "tailored_experience": [
        {
            "company": str,
            "title": str,
            "dates": str,
            "bullets": [str]  # Max 3-4 per job
        }
    ],
    "tailored_skills": [str],
    "keywords_incorporated": [str],
    "fit_score": int,
    "gaps": [str],  # Skills/experience not covered
    "positioning_used": str,
    "notes": str
}
'''
```

---

### 7. RESUME GENERATOR (resume/generator.py)

```python
"""
Resume PDF/DOCX Generator

Responsibilities:
1. Take tailored resume JSON
2. Apply to LaTeX template (Charter serif font)
3. Generate final PDF
4. Validate: 1 page, correct formatting, ATS-parseable

Key functions:
- generate_pdf(tailored: TailoredResume, profile: UserProfile) -> Path
- generate_docx(tailored: TailoredResume, profile: UserProfile) -> Path
- validate_length(pdf_path: Path) -> bool  # Check if 1 page
- validate_formatting(pdf_path: Path, rules: FormattingRules) -> List[str]

Template requirements (from user profile):
- Charter serif font
- No tables, simple formatting (ATS-friendly)
- Consistent spacing
- Output to ./data/output/{company}_{role}_{date}.pdf

LaTeX template location: ./resume/templates/charter_serif.tex
"""
```

---

### 8. OUTREACH DRAFTER (outreach/email_drafter.py)

```python
"""
Personalized Outreach Message Generator

Uses the user profile's cover letter style preferences to generate messages.

Responsibilities:
1. Draft cold emails to hiring managers
2. Draft LinkedIn connection requests
3. Apply user's cover letter style rules (avoid certain phrases, tone, etc.)
4. Humanize output (no AI-speak)

Key functions:
- draft_email(job: Job, manager: HiringManager, profile: UserProfile) -> Email
- draft_linkedin_message(job: Job, manager: HiringManager, profile: UserProfile) -> str
- humanize_text(text: str, avoid_phrases: List[str]) -> str

Email structure (from profile preferences):
- Subject: Specific (e.g., "Video Producer | 15+ Festival Selections | Chicago-Based")
- Opening: Personalized hook (no "I'm excited to apply")
- Value prop: 2-3 sentences with specific examples
- Closing: Portfolio link, availability, no fluff

AVOID (from profile):
- "I'm excited to apply"
- "Passionate about"
- "Translating X into compelling Y"
- "In today's rapidly evolving landscape"
- Generic enthusiasm about company mission

Generate 2-3 variants for user review: direct, warm, formal
"""
```

---

### 9. ORCHESTRATOR (agents/orchestrator.py)

```python
"""
Main Agentic Loop

This is the autonomous agent that coordinates all components.

Workflow:
1. Load active user profile
2. Search Indeed + LinkedIn for jobs matching profile targets
3. Deduplicate (same job on both platforms)
4. For each job:
   a. Check deal breakers (auto-reject if hit)
   b. Score fit (skip if < 60%)
   c. Find hiring manager
   d. Research company context
   e. Tailor resume using profile's master bullets
   f. Generate PDF with profile's formatting rules
   g. Draft outreach using profile's cover letter style
   h. Store in database with status "READY"
5. Present results to user for review
6. User approves -> Mark as applied

Key functions:
- run_daily_search() -> List[ProcessedJob]
- process_job(job: Job, profile: UserProfile) -> ProcessedJob
- present_results(jobs: List[ProcessedJob]) -> None
- mark_applied(job_id: str) -> None

State machine for each job:
DISCOVERED -> SCORED -> MANAGER_FOUND -> RESUME_TAILORED -> OUTREACH_DRAFTED -> READY -> APPLIED -> RESPONSE_RECEIVED -> INTERVIEWING -> OFFER/REJECTED

Database schema:
jobs:
  - id (primary key)
  - source (indeed/linkedin)
  - external_id
  - title
  - company
  - location
  - salary_min
  - salary_max
  - description
  - apply_url
  - posted_date
  - discovered_date
  - status
  - fit_score
  - positioning_used
  - hiring_manager_id (foreign key)
  - tailored_resume_path
  - outreach_email
  - outreach_linkedin
  - notes

hiring_managers:
  - id
  - name
  - title
  - company
  - linkedin_url
  - email
  - connection_degree

applications:
  - id
  - job_id
  - user_id
  - applied_date
  - method (portal/email/linkedin)
  - response_date
  - response_type
  - notes
"""
```

---

### 10. CLI INTERFACE (main.py)

```python
"""
Command Line Interface

Commands:
# User management
- jobhunter user set [name]      # Set active user
- jobhunter user show            # Show current user profile summary
- jobhunter user create [name]   # Create new user from template
- jobhunter user list            # List all users

# Job search
- jobhunter search               # Run job search for active user
- jobhunter process              # Process discovered jobs
- jobhunter status               # Show pipeline status
- jobhunter review [job_id]      # Review tailored resume + outreach
- jobhunter apply [job_id]       # Mark as applied
- jobhunter stats                # Show application stats

Flags:
--dry-run          # Don't save to database
--limit N          # Process only N jobs
--min-score N      # Only process jobs with fit >= N
--skip-linkedin    # Only scrape Indeed (if LinkedIn blocked)
--verbose          # Detailed logging
--user [name]      # Override active user for this command
"""
```

---

## IMPLEMENTATION ORDER

1. **Phase 1: Foundation**
   - [ ] Project structure + config
   - [ ] User profile loader (parse USER_PROFILE_*.md)
   - [ ] Database schema + migrations
   - [ ] Basic CLI with user management

2. **Phase 2: Scraping**
   - [ ] Indeed scraper (easier, start here)
   - [ ] LinkedIn scraper (harder, needs auth)
   - [ ] Job deduplication

3. **Phase 3: Enrichment**
   - [ ] Hiring manager finder
   - [ ] Company research

4. **Phase 4: Resume Engine**
   - [ ] JD analyzer (LLM)
   - [ ] Resume tailor (LLM) with profile integration
   - [ ] PDF generator (LaTeX with Charter font)

5. **Phase 5: Outreach**
   - [ ] Email drafter with humanization
   - [ ] LinkedIn message drafter

6. **Phase 6: Orchestration**
   - [ ] Main agent loop
   - [ ] Status tracking
   - [ ] Daily automation (cron/scheduler)

---

## LEGAL/ETHICAL NOTES

- LinkedIn scraping violates ToS. Use at your own risk.
- Indeed is more permissive but still rate-limit aggressively.
- Never auto-send applications without user review.
- Store credentials securely (environment variables, not in code).
- Implement kill switch if detection suspected.
- Never fabricate experience or metrics - only reframe existing bullets.

---

## TESTING

- Unit tests for each scraper (mock responses)
- Integration test with real Indeed search (rate-limited)
- LLM output validation (ensure JSON parseable)
- Resume PDF validation (1 page, correct formatting)
- Profile validation (required fields present)

---

## EXAMPLE RUN

```bash
$ jobhunter user set ahmed
Active user: Ahmed Bin Athar
   Target roles: Creative Strategist, Video Producer, AI Producer
   Salary range: $70,000 - $130,000

$ jobhunter search
Searching Indeed for "Creative Strategist" in Chicago, IL...
Searching Indeed for "Video Producer" in Chicago, IL...
Searching LinkedIn...
Found 58 unique jobs (after deduplication)
Scored 58 jobs (12 above 70% fit threshold)
Rejected 3 jobs (deal breakers: security clearance, under $60K)

$ jobhunter process --min-score 70
Processing: Associate Director Video - UChicago (Fit: 85%)
  Positioning: academic
  Hiring manager found: Jane Smith, Director of Communications
  Resume tailored -> ./output/uchicago_video_director_2026-04-09.pdf
  Outreach drafted (3 variants)
  
Processing: Creative Strategist - Cherry Pick (Fit: 78%)
  Positioning: video
  No hiring manager found
  Resume tailored -> ./output/cherrypick_creative_2026-04-09.pdf
  Outreach drafted (2 variants)

$ jobhunter review 1
[Opens resume PDF]
[Shows outreach email variants]

Variant 1 (Direct):
---
Subject: Video Producer | 15+ Festival Selections | Chicago-Based

Dear Jane,

I've spent six years making videos that help organizations explain themselves...
---

Variant 2 (Warm):
---
...
---

Select variant (1/2/3) or 'e' to edit: 1
Mark as ready to apply? (y/n): y
Job #1 marked as READY

$ jobhunter stats
Pipeline Status (Ahmed Bin Athar):
   Discovered: 58
   Processed: 12
   Ready to Apply: 8
   Applied: 3
   Responses: 1
   Interviews: 0
   
   Top fit scores:
   - UChicago Video Director: 85%
   - Cherry Pick Creative: 78%
   - Shuttlerock Creative: 76%
```

---

## START HERE

1. Read all three files:
   - `JOBHUNTER_SPEC.md` (this file)
   - `USER_PROFILE_AHMED.md` (complete user data)
   - `JOBHUNTER_PROFILE_SYSTEM.md` (how profiles work)

2. Begin with Phase 1:
   - Create project structure
   - Implement user profile loader
   - Set up SQLite database
   - Build basic CLI

3. Test with Indeed scraping (simpler than LinkedIn)

4. Get end-to-end flow working before adding complexity

---

## PROFILE REFERENCE

Ahmed's profile contains:
- 7 work experiences with 3-8 master bullets each
- 30+ verified metrics
- 15+ formatting rules
- 5 role-specific positioning strategies
- Cover letter style guide
- Complete skills inventory
- Interview defense scripts for sensitive titles

The bot should NEVER invent experience. It should ONLY:
- Select relevant bullets from the profile
- Reword to match JD keywords
- Apply the user's exact formatting rules
