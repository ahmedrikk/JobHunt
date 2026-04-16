# JOBHUNTER ADDENDUM: User Profile System

## OVERVIEW

The JobHunter bot uses a **User Profile** file to personalize all resume tailoring, cover letter generation, and job matching. This allows multiple users (e.g., Ahmed, Aashay) to use the same system with their own profiles.

---

## FILE STRUCTURE

```
jobhunter/
├── data/
│   ├── profiles/
│   │   ├── USER_PROFILE_AHMED.md      # Ahmed's complete profile
│   │   ├── USER_PROFILE_AASHAY.md     # Aashay's profile (create from template)
│   │   └── USER_PROFILE_TEMPLATE.md   # Blank template for new users
│   ├── master_resume_ahmed.pdf
│   ├── master_resume_aashay.pdf
│   └── active_user.txt                 # Contains name of active profile
```

---

## CLI COMMANDS FOR USER MANAGEMENT

```bash
# Set active user
$ jobhunter user set ahmed
✅ Active user set to: Ahmed Bin Athar
   Profile: ./data/profiles/USER_PROFILE_AHMED.md
   Resume: ./data/master_resume_ahmed.pdf

# Show current user
$ jobhunter user show
👤 Active User: Ahmed Bin Athar
   Email: ahmedrikk@gmail.com
   Target Roles: Creative Strategist, Video Producer, AI Producer
   Salary Range: $70,000 - $130,000

# Create new user from template
$ jobhunter user create aashay
📝 Created new profile: ./data/profiles/USER_PROFILE_AASHAY.md
   Please edit this file with Aashay's information.

# List all users
$ jobhunter user list
   ahmed (active)
   aashay
```

---

## HOW THE SYSTEM USES THE PROFILE

### 1. Job Matching (Fit Scoring)

```python
def score_fit(job: Job, profile: UserProfile) -> FitScore:
    """
    Score how well a job matches the user's profile.
    
    Factors:
    - Title match to target_roles (weighted heavily)
    - Salary within range
    - Location match
    - Industry alignment
    - Required skills vs user skills
    - Deal breaker check (auto-reject if hit)
    """
    score = 0
    
    # Check deal breakers first
    for breaker in profile.deal_breakers:
        if breaker.lower() in job.description.lower():
            return FitScore(score=0, reject_reason=f"Deal breaker: {breaker}")
    
    # Title match (0-30 points)
    for i, target_role in enumerate(profile.target_roles):
        if fuzzy_match(target_role, job.title) > 0.8:
            score += 30 - (i * 5)  # Higher priority roles score higher
            break
    
    # Salary match (0-25 points)
    if job.salary_min and job.salary_max:
        if profile.salary_min <= job.salary_max and profile.salary_max >= job.salary_min:
            score += 25
        elif job.salary_min < profile.salary_min:
            score += 10  # Below target but not deal breaker
    
    # Location match (0-20 points)
    if job.location.lower() == "remote":
        score += 20
    elif profile.location.lower() in job.location.lower():
        score += 20
    
    # Skills match (0-25 points)
    required_skills = extract_skills(job.description)
    user_skills = profile.all_skills()
    match_rate = len(set(required_skills) & set(user_skills)) / len(required_skills)
    score += int(match_rate * 25)
    
    return FitScore(score=score, apply_recommendation=score >= 60)
```

### 2. Resume Tailoring

```python
def tailor_resume(job: Job, profile: UserProfile) -> TailoredResume:
    """
    Use the profile's master bullets and formatting rules to create a tailored resume.
    """
    
    # Determine which positioning to use based on job type
    job_category = categorize_job(job)  # "video", "marketing", "ai", "academic", "lgbtq"
    positioning = profile.get_positioning(job_category)
    
    # Select relevant bullets from master experience
    selected_bullets = []
    for experience in profile.work_experience:
        relevant_bullets = rank_bullets_by_relevance(
            experience.master_bullets, 
            job.description,
            job.keywords
        )
        selected_bullets.extend(relevant_bullets[:3])  # Top 3 per job
    
    # Apply formatting rules
    formatted_bullets = []
    for bullet in selected_bullets:
        formatted = apply_formatting_rules(bullet, profile.formatting_rules)
        formatted_bullets.append(formatted)
    
    # Build resume using profile's preferred structure
    return TailoredResume(
        contact=profile.contact,
        summary=generate_summary(job, positioning),
        experience=formatted_bullets,
        education=profile.education,
        skills=select_relevant_skills(profile.skills, job),
        certifications=profile.certifications,
        formatting=profile.resume_formatting
    )
```

### 3. Cover Letter Generation

```python
def generate_cover_letter(job: Job, profile: UserProfile, hiring_manager: HiringManager) -> CoverLetter:
    """
    Generate a humanized cover letter following the profile's style preferences.
    """
    
    prompt = f"""
    Write a cover letter for this job application.
    
    ## JOB
    Title: {job.title}
    Company: {job.company}
    Description: {job.description}
    
    ## HIRING MANAGER (if known)
    Name: {hiring_manager.name if hiring_manager else "Hiring Manager"}
    Title: {hiring_manager.title if hiring_manager else "Unknown"}
    
    ## USER PROFILE
    {profile.to_prompt_format()}
    
    ## COVER LETTER STYLE RULES
    Tone: {profile.cover_letter_style.tone}
    Length: {profile.cover_letter_style.length}
    
    AVOID these phrases:
    {profile.cover_letter_style.avoid}
    
    ALWAYS include:
    {profile.cover_letter_style.always_include}
    
    ## RELEVANT EXPERIENCE TO HIGHLIGHT
    {profile.get_relevant_experience(job)}
    
    ## OUTPUT
    Write a {profile.cover_letter_style.length} cover letter.
    Sound human, not AI-generated.
    Use specific examples from the profile.
    End with portfolio link: {profile.online_presence.portfolio}
    """
    
    # Generate and humanize
    draft = llm.generate(prompt)
    humanized = humanize(draft, profile.cover_letter_style.avoid)
    
    return CoverLetter(body=humanized)
```

### 4. Keyword Matching

```python
def incorporate_keywords(bullet: str, job_keywords: List[str], profile: UserProfile) -> str:
    """
    Rewrite a bullet to incorporate job description keywords while maintaining truth.
    
    Example:
    Original: "Managed client relationships and communications"
    JD Keyword: "stakeholder management"
    Rewritten: "Managed stakeholder relationships and communications"
    """
    
    prompt = f"""
    Rewrite this resume bullet to incorporate relevant keywords from the job description.
    
    ORIGINAL BULLET: {bullet}
    
    JD KEYWORDS TO INCORPORATE (if naturally applicable):
    {job_keywords}
    
    RULES:
    1. Only use keywords that accurately describe what the person did
    2. Don't fabricate or exaggerate
    3. Maintain the XYZ format: Action + Result + Method
    4. Follow these formatting rules: {profile.formatting_rules}
    
    If no keywords naturally fit, return the original bullet unchanged.
    """
    
    return llm.generate(prompt)
```

---

## PROFILE SECTIONS EXPLAINED

### Target Roles
The system prioritizes jobs matching these titles (in order). First match = highest priority.

### Deal Breakers
Jobs containing these keywords are auto-rejected with score 0.

### Master Bullets
Pre-written, verified resume bullets. The system selects and rewords these - it never fabricates new achievements.

### Verified Metrics
Numbers the user can defend in an interview. The system only uses these metrics, never invents statistics.

### Formatting Rules
Specific style preferences (font, em dashes, % symbols, etc.) that override defaults.

### Positioning by Role Type
Different roles need different framing. The profile specifies which experience to emphasize for each category.

---

## CREATING A NEW USER PROFILE

### Step 1: Copy Template
```bash
cp data/profiles/USER_PROFILE_TEMPLATE.md data/profiles/USER_PROFILE_AASHAY.md
```

### Step 2: Fill Out All Sections
Edit the file with complete information. Pay special attention to:
- **Master Bullets**: Write 3-6 bullets per job in XYZ format
- **Verified Metrics**: Only include numbers you can prove
- **Formatting Rules**: Match your existing resume style

### Step 3: Add Master Resume PDF
```bash
cp /path/to/aashay_resume.pdf data/master_resume_aashay.pdf
```

### Step 4: Set as Active User
```bash
jobhunter user set aashay
```

---

## PROFILE VALIDATION

When loading a profile, the system validates:

```python
def validate_profile(profile_path: str) -> ValidationResult:
    """Check that profile has all required fields."""
    
    required_fields = [
        "name.full",
        "contact.email",
        "contact.phone",
        "contact.location",
        "target_roles",  # At least 1
        "salary_requirements.minimum",
        "education",  # At least 1
        "work_experience",  # At least 1 with master_bullets
        "skills",  # At least 1 category
    ]
    
    warnings = []
    errors = []
    
    for field in required_fields:
        if not get_nested_field(profile, field):
            errors.append(f"Missing required field: {field}")
    
    # Warnings for optional but recommended
    if not profile.get("online_presence.portfolio"):
        warnings.append("No portfolio URL - consider adding one")
    
    if not profile.get("certifications"):
        warnings.append("No certifications listed")
    
    if len(profile.work_experience) < 2:
        warnings.append("Only 1 job listed - consider adding more experience")
    
    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings
    )
```

---

## SECURITY NOTES

- Profiles contain personal information (phone, email, address)
- Store in local directory only, not in cloud/git
- Add `data/profiles/` to `.gitignore`
- Consider encrypting profiles at rest for shared machines
