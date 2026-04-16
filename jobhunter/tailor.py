"""
Resume tailoring and cover letter generation.

Architecture:
  - Python handles 80%: header, structure, keyword-based bullet selection, skills, education
  - LLM handles 20%: rewrites pre-selected bullets in XYZ format for the target JD
  - This prevents small models (Gemma 4) from hallucinating generic templates
"""

import json
import re
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import markdown2

try:
    from weasyprint import HTML, CSS
    WEASYPRINT_AVAILABLE = True
except Exception as e:
    WEASYPRINT_AVAILABLE = False
    logging.warning(f"WeasyPrint not available, PDF will fall back to .md: {e}")

from jobhunter.database import get_job, get_connection
from jobhunter.config import PROFILES_DIR, OUTPUT_DIR
from jobhunter.llm_client import generate_completion
from jobhunter.profile_loader import load_profile, UserProfile

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

# ── Fast keyword scoring (no LLM — runs on every insert) ─────────────────────
# Role keywords Ahmed can credibly target
_ROLE_KWS = {
    'creative', 'strategist', 'strategy', 'content', 'marketing',
    'video', 'producer', 'director', 'media', 'social', 'digital',
    'brand', 'editorial', 'campaign', 'growth', 'copywriter',
    'storytelling', 'filmmaker', 'animation', 'motion', 'engagement',
    'analytics', 'seo', 'communications', 'writer', 'production',
    'visual', 'photography', 'podcast', 'broadcast', 'streaming',
    'influencer', 'community', 'audience', 'publishing', 'manager',
    'nonprofit', 'advocacy', 'diversity', 'inclusion',
}
_AI_KWS = {
    'artificial', 'intelligence', 'generative', 'prompt', 'annotation',
    'rlhf', 'multimodal', 'llm', 'agent', 'agentic',
}
_ANTI_KWS = {
    'regulatory', 'compliance', 'attorney', 'lawyer', 'nurse',
    'clinical', 'pharmacy', 'pharmaceutical', 'devops', 'infrastructure',
    'sysadmin', 'java', 'kotlin', 'golang', 'rust', 'insurance',
    'accounting', 'audit', 'clearance', 'defense', 'military',
    'warehouse', 'logistics', 'driver', 'delivery', 'hvac', 'plumber',
}


def quick_fit_score(title: str, description: str) -> int:
    """
    Fast Python-only fit score for Ahmed's profile. No LLM.
    Runs during scraping — returns 0-100.
    """
    title_lower = (title or '').lower()
    desc_lower = (description or '').lower()

    score = 35  # start below neutral — most scraped jobs won't be a fit

    # Title matches carry highest weight
    score += sum(12 for k in _ROLE_KWS if k in title_lower)
    score += sum(10 for k in _AI_KWS if k in title_lower)

    # Description keyword hits (capped)
    score += min(sum(2 for k in _ROLE_KWS if k in desc_lower), 18)

    # Anti-keyword penalties
    score -= sum(12 for k in _ANTI_KWS if k in title_lower + ' ' + desc_lower)

    # Bonuses
    if '$' in (description or '') or 'salary' in desc_lower:
        score += 5
    if 'remote' in title_lower + ' ' + desc_lower:
        score += 3

    return max(0, min(100, score))


def score_all_unscored() -> int:
    """
    Batch-score all jobs with NULL fit_score using quick_fit_score().
    Returns count of jobs scored.
    """
    from jobhunter.database import get_connection, update_fit_score

    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, description FROM jobs WHERE fit_score IS NULL"
        ).fetchall()

    count = 0
    for row in rows:
        score = quick_fit_score(row['title'] or '', row['description'] or '')
        update_fit_score(row['id'], score)
        count += 1

    return count


# ── Title mapping (from resume_style_guide.md) ───────────────────────────────
# Maps lowercase employer name fragment -> approved resume title
TITLE_MAP = {
    "meta reality labs":  "Digital Content Review Specialist (Contract)",
    "my otaku world":     "Senior Content and Marketing Manager",
    "rikovations":        "Senior Video Producer and Client Relations Manager",
    "cotton connection":  "Digital Marketing Manager",
    "concordia":          "AV and Technical Support Specialist",
    "abbvie":             "Technical Support Specialist",
}

# Common English stop words — excluded from JD keyword extraction
_STOP = {
    "the", "and", "for", "with", "this", "that", "have", "will", "from",
    "they", "been", "their", "more", "were", "your", "about", "which",
    "when", "what", "into", "also", "than", "other", "some", "would",
    "team", "work", "role", "must", "able", "skills", "experience",
    "working", "including", "ability", "strong", "ensure", "across",
    "within", "through", "these", "those", "each", "such", "well",
    "high", "make", "need", "help", "both", "them", "year", "time",
}

# Hardcoded freelance bullets (not in work_experience, kept in profile separately)
_FREELANCE_BULLETS = [
    "Directed, shot, and edited 4 short films across studio and on-location environments, "
    "earning 15+ international festival selections and broadcast distribution on Can 9 TV "
    "with 3 repeat airings, accumulating 120K+ views.",
    "Produced promotional and event coverage videos for Chicago nonprofits including Catalyst "
    "Maria and Chicago Public Schools, delivering content for donor stewardship and community outreach.",
    "Produced all projects end-to-end in Adobe Premiere Pro, DaVinci Resolve, and Final Cut Pro, "
    "delivering broadcast-ready finals across multiple aspect ratios and platform specs.",
    "Rekhta (2024) - Honorable Mention, Cine Pobre International Film Festival. "
    "Mann Ki Hastam (2021) - 15+ festival selections, Can 9 TV broadcast.",
]

# Skills inventory by category (sourced from Ahmed's profile)
_SKILLS = {
    "Video Production": "Directing, Cinematography, Studio and On-Location Production, Script Writing, Color Grading, Multi-Platform Delivery",
    "Editing and Design": "Adobe Premiere Pro, DaVinci Resolve (Certified), Final Cut Pro, After Effects, Photoshop, Canva, Figma",
    "Marketing and Analytics": "Google Analytics GA4, SEO Strategy, Ahrefs, SEMrush, Email Marketing, Social Media Campaigns, Mailchimp",
    "AI and Technical": "Prompt Engineering, Claude API, ChatGPT, MidJourney, DALL-E, LLM Evaluation, Python, React, TypeScript, Supabase",
    "Communication": "Stakeholder Presentations, Editorial Planning, Cross-functional Collaboration, Brand Storytelling, Donor Stewardship",
}


# ── Keyword utilities ─────────────────────────────────────────────────────────

def _extract_keywords(text: str) -> set:
    """Extract meaningful 4+ char words from text, excluding stop words."""
    words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
    return {w for w in words if w not in _STOP}


def _score_text(text: str, keywords: set) -> int:
    """Count how many JD keywords appear in the given text."""
    text_words = _extract_keywords(text)
    return len(text_words & keywords)


def _select_bullets(bullets: List[str], keywords: set, top_n: int = 3) -> List[str]:
    """Return top N bullets ranked by keyword overlap with the JD."""
    if not bullets:
        return []
    scored = sorted(bullets, key=lambda b: _score_text(b, keywords), reverse=True)
    return scored[:top_n]


# ── Profile parsing helpers ───────────────────────────────────────────────────

def _split_company_date(company_and_dates: str) -> Tuple[str, str]:
    """Split 'Company Name (via X) | MM/YYYY - MM/YYYY' into (company, dates)."""
    if '|' in company_and_dates:
        parts = company_and_dates.split('|', 1)
        return parts[0].strip(), parts[1].strip()
    return company_and_dates.strip(), ""


def _get_title(company_and_dates: str, default_title: str) -> str:
    """Return the approved resume title for this employer."""
    key = company_and_dates.lower()
    for fragment, mapped in TITLE_MAP.items():
        if fragment in key:
            return mapped
    return default_title


# ── Section builders (Python, zero hallucination risk) ───────────────────────

def _build_header(profile: UserProfile) -> str:
    name = profile.name.get("full", "")
    c = profile.contact
    o = profile.online_presence
    contact_line = " | ".join(filter(None, [
        c.get("location", ""),
        c.get("email", ""),
        c.get("phone", ""),
        o.get("linkedin", ""),
        o.get("portfolio", ""),
    ]))
    return f"# {name}\n{contact_line}\n\n---\n\n"


def _build_skills(jd_keywords: set) -> str:
    """Reorder skill categories by JD relevance, output as bold-label lines."""
    scored = sorted(
        _SKILLS.items(),
        key=lambda kv: _score_text(kv[1], jd_keywords),
        reverse=True,
    )
    lines = ["## SKILLS\n"]
    for cat, skills_str in scored:
        lines.append(f"**{cat}:** {skills_str}")
    lines.append("")
    return "\n".join(lines)


def _build_education(profile: UserProfile) -> str:
    lines = ["## EDUCATION\n"]
    for edu in profile.education:
        school = edu.get("school", "")
        location = edu.get("location", "")
        dates = edu.get("dates", "")
        degree = edu.get("degree", "")
        major = edu.get("major", "")

        school_line = f"**{school}**, {location}"
        if dates:
            school_line += f"   {dates}"
        lines.append(school_line)

        degree_line = f"*{degree}, {major}*" if major else f"*{degree}*"
        lines.append(degree_line)
        lines.append("")
    return "\n".join(lines)


def _build_freelance(jd_keywords: set) -> str:
    top = _select_bullets(_FREELANCE_BULLETS, jd_keywords, top_n=2)
    lines = ["## FREELANCE / CREATIVE WORK\n"]
    lines.append("**Independent Video Producer**, Chicago, IL   2018 -- Present")
    for b in top:
        lines.append(f"- {b}")
    lines.append("")
    return "\n".join(lines)


# ── LLM bullet rewriter ───────────────────────────────────────────────────────

def _rewrite_bullets(
    roles: List[Dict],
    jd_title: str,
    jd_company: str,
    jd_snippet: str,
) -> Dict[str, List[str]]:
    """
    Ask the LLM to rewrite pre-selected bullets in XYZ format for the target JD.
    Only the rewriting step — company names, dates, metrics are never touched.
    Falls back to original bullets if LLM fails or response is malformed.
    """
    if not roles:
        return {}

    roles_text = ""
    for role in roles:
        roles_text += f"\n[{role['key']}]\n"
        for i, b in enumerate(role["bullets"], 1):
            roles_text += f"{i}. {b}\n"

    system_prompt = (
        "You are a resume writer. Rewrite each bullet to better match the target job description.\n\n"
        "STRICT RULES:\n"
        "- XYZ format: Action verb + quantifiable result + specific tool/method\n"
        "- Start every bullet with a strong action verb\n"
        "- Keep ALL numbers, %, $ amounts EXACTLY as given — never change metrics\n"
        "- Keep ALL company names, tools, platforms EXACTLY as given\n"
        "- No em dashes — use commas or 'and' instead\n"
        "- Use % symbol, never write 'percent'\n"
        "- No clichés: never use 'dynamic', 'passionate', 'results-driven', 'leverage', 'synergy', 'innovative'\n"
        "- Max 2.5 lines per bullet\n\n"
        "Output ONLY the rewritten bullets in this exact format:\n"
        "[key]\n1. rewritten bullet\n2. rewritten bullet\n\n"
        "Do not output any other text."
    )

    user_prompt = (
        f"TARGET JOB: {jd_title} at {jd_company}\n\n"
        f"JOB REQUIREMENTS (key context):\n{jd_snippet[:700]}\n\n"
        f"BULLETS TO REWRITE:\n{roles_text}\n\n"
        "Rewrite each bullet to emphasize relevance to this job. "
        "Preserve all metrics exactly."
    )

    result = generate_completion(system_prompt, user_prompt)
    if not result:
        return {r["key"]: r["bullets"] for r in roles}

    # Parse response
    rewritten: Dict[str, List[str]] = {}
    current_key = None
    for line in result.splitlines():
        line = line.strip()
        bracket_match = re.match(r'^\[(.+?)\]$', line)
        if bracket_match:
            current_key = bracket_match.group(1)
            rewritten[current_key] = []
        elif current_key and re.match(r'^\d+\.', line):
            bullet = re.sub(r'^\d+\.\s*', '', line).strip()
            if bullet:
                rewritten[current_key].append(bullet)

    # Fallback: use originals for any role not in LLM output
    for r in roles:
        if r["key"] not in rewritten or not rewritten[r["key"]]:
            rewritten[r["key"]] = r["bullets"]

    return rewritten


# ── Work Experience section ───────────────────────────────────────────────────

def _build_work_experience(
    profile: UserProfile,
    jd_keywords: set,
    jd_title: str,
    jd_company: str,
    jd_text: str,
) -> str:
    # Detect role category to decide which jobs to include
    is_it_role = bool(jd_keywords & {"security", "cisco", "helpdesk", "infrastructure", "sysadmin", "network"})
    is_academic = bool(jd_keywords & {"university", "academic", "faculty", "campus", "research", "classroom"})

    # Select bullets per role using keyword scoring
    roles_for_llm = []
    exp_lookup = {}

    for exp in profile.work_experience:
        key = exp.company_and_dates
        company_name, _ = _split_company_date(key)
        key_lower = key.lower()

        # Conditional inclusion
        if "abbvie" in key_lower and not is_it_role:
            continue
        if "concordia" in key_lower and not is_academic and len(profile.work_experience) > 4:
            continue
        if not exp.master_bullets:
            continue

        # More bullets for anchor roles
        top_n = 3 if any(x in key_lower for x in ("otaku", "rikovation")) else 2
        selected = _select_bullets(exp.master_bullets, jd_keywords, top_n=top_n)

        if selected:
            roles_for_llm.append({"key": company_name, "bullets": selected})
            exp_lookup[company_name] = exp

    # Ask LLM to rewrite (small, bounded task)
    rewritten = _rewrite_bullets(roles_for_llm, jd_title, jd_company, jd_text)

    # Assemble markdown
    lines = ["## WORK EXPERIENCE\n"]
    for role_info in roles_for_llm:
        company_name = role_info["key"]
        exp = exp_lookup.get(company_name)
        if not exp:
            continue

        _, date_range = _split_company_date(exp.company_and_dates)
        title = _get_title(exp.company_and_dates, exp.title)

        lines.append(f"**{company_name}**   {date_range}")
        lines.append(f"*{title}*")

        bullets = rewritten.get(company_name, role_info["bullets"])
        for b in bullets:
            lines.append(f"- {b}")
        lines.append("")

    return "\n".join(lines)


# ── Fit score ─────────────────────────────────────────────────────────────────

def calculate_fit_score(job_id: int, user_name: str) -> Optional[int]:
    """Return 0-100 fit score via LLM (single integer output)."""
    job = get_job(job_id)
    if not job:
        return None

    try:
        profile = load_profile(user_name)
    except Exception:
        return None

    name = profile.name.get("full", user_name)
    roles = ", ".join(profile.target_roles[:3])

    system_prompt = (
        "You are a senior recruiter. Score the fit between the candidate and job description.\n"
        "Output ONLY a single integer from 0 to 100. No explanation, no text, just the number."
    )
    user_prompt = (
        f"JOB: {job['title'] or ''} at {job['company'] or ''}\n\n"
        f"{(job['description'] or '')[:2000]}\n\n"
        f"CANDIDATE: {name}\nTarget roles: {roles}\n"
        f"Background: Creative strategist, content marketing, video production, AI tools."
    )

    result = generate_completion(system_prompt, user_prompt)
    if result:
        try:
            numbers = re.findall(r'\b\d{1,3}\b', result)
            if numbers:
                return max(0, min(100, int(numbers[0])))
        except (ValueError, TypeError):
            pass
    return None


# ── Cover letter ──────────────────────────────────────────────────────────────

def generate_cover_letter(job_id: int, user_name: str, tailored_resume_md: str) -> Optional[dict]:
    """Generate 3 cover letter variants (direct, warm, formal) as a JSON dict."""
    job = get_job(job_id)
    if not job:
        return None

    system_prompt = (
        "You are an expert career coach and copywriter. Write a targeted cover letter to the Hiring Manager.\n"
        "Rules:\n"
        "1. Do not invent facts. Reference experiences strictly from the resume provided.\n"
        "2. Do NOT open with 'I am writing to express my interest'. Hook the reader immediately.\n"
        "3. No clichés: no 'passionate', 'dynamic', 'excited to apply', 'innovative', 'synergy'.\n"
        "4. Speak directly to the core requirements in the job description.\n"
        "5. Output ONLY a JSON object with exactly 3 keys:\n"
        '   - "direct": Punchy, no-fluff. Open with strongest quantified result. Under 200 words.\n'
        '   - "warm": Conversational, name-drops shared context if available. Under 250 words.\n'
        '   - "formal": Professional letter format. Under 300 words.\n'
        "6. Do not wrap in markdown code blocks. Raw JSON only."
    )

    user_prompt = (
        f"### JOB DESCRIPTION\n"
        f"Title: {job['title'] or ''}\n"
        f"Company: {job['company'] or ''}\n\n"
        f"{(job['description'] or '')[:2000]}\n\n"
        f"### MY TAILORED RESUME\n"
        f"{tailored_resume_md[:3000]}\n\n"
        "Write the 3 cover letter variants as JSON now."
    )

    cl_json = generate_completion(system_prompt, user_prompt)
    if not cl_json:
        return None

    # Clean up common LLM JSON wrapping
    cl_json = cl_json.strip()
    if "```json" in cl_json:
        cl_json = cl_json.split("```json")[1].split("```")[0].strip()
    elif cl_json.startswith("```"):
        cl_json = cl_json.split("```")[1].split("```")[0].strip()

    # Fix trailing commas (common with small models)
    cl_json = re.sub(r',\s*}', '}', cl_json)
    cl_json = re.sub(r',\s*]', ']', cl_json)

    try:
        parsed = json.loads(cl_json)
        return parsed
    except Exception as e:
        logger.error(f"Cover letter JSON parse failed: {e}")
        return {"direct": cl_json, "warm": cl_json, "formal": cl_json}


# ── PDF export ────────────────────────────────────────────────────────────────

def export_resume_to_pdf(markdown_content: str, output_path: str) -> bool:
    """Convert markdown resume to PDF via WeasyPrint."""
    if not WEASYPRINT_AVAILABLE:
        logger.error("WeasyPrint not available — saving as .md only.")
        return False

    try:
        html_body = markdown2.markdown(
            markdown_content,
            extras=["tables", "fenced-code-blocks", "cuddled-lists"],
        )
        css = CSS(string="""
            @page { size: Letter; margin: 0.45in 0.65in; }
            @page { @top-left {} @top-right {} @bottom-center {} }
            body {
                font-family: "Charter", "Georgia", serif;
                font-size: 10pt;
                line-height: 1.35;
                color: #111;
                border: 0.8pt solid #111;
                padding: 6pt;
            }
            h1 {
                font-size: 13pt;
                text-align: center;
                margin: 0 0 2pt 0;
                letter-spacing: 0.5pt;
            }
            p:first-of-type {
                text-align: center;
                font-size: 9pt;
                margin: 0 0 6pt 0;
            }
            hr { border: 0; border-top: 0.5pt solid #999; margin: 4pt 0; }
            h2 {
                font-size: 10pt;
                font-weight: bold;
                text-transform: uppercase;
                letter-spacing: 0.3pt;
                border-bottom: 0.6pt solid #111;
                margin: 10pt 0 2pt 0;
                padding-bottom: 1pt;
            }
            h3 { font-size: 10pt; margin: 6pt 0 1pt 0; }
            p { margin: 2pt 0; font-size: 9.5pt; }
            ul { margin: 2pt 0 4pt 1em; padding-left: 1em; }
            li { margin-bottom: 2pt; font-size: 9.5pt; }
            strong { font-weight: bold; }
            em { font-style: italic; }
        """)
        full_html = f"<html><head><meta charset='utf-8'></head><body>{html_body}</body></html>"
        HTML(string=full_html).write_pdf(output_path, stylesheets=[css])
        return True
    except Exception as e:
        logger.error(f"PDF export failed: {e}")
        return False


# ── Main entry point ──────────────────────────────────────────────────────────

def generate_tailored_resume(job_id: int, user_name: str) -> Optional[str]:
    """
    Build a tailored resume using hybrid Python + LLM approach.
    Python handles all structure and data; LLM only rewrites bullets.
    """
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found.")
        return None

    try:
        profile = load_profile(user_name)
    except Exception as e:
        logger.error(f"Profile load failed for {user_name}: {e}")
        return None

    jd_text = job["description"] or ""
    jd_title = job["title"] or ""
    jd_company = job["company"] or ""
    jd_keywords = _extract_keywords(jd_text + " " + jd_title)

    header   = _build_header(profile)
    work_exp = _build_work_experience(profile, jd_keywords, jd_title, jd_company, jd_text)
    skills   = _build_skills(jd_keywords)
    freelance = _build_freelance(jd_keywords)
    education = _build_education(profile)

    return header + work_exp + "\n" + skills + "\n" + freelance + "\n" + education


def run_tailoring_flow(job_id: int, user_name: str) -> Tuple[bool, str]:
    """Full flow: tailor resume, generate cover letters, score fit, export PDF, update DB."""
    logger.info(f"Tailoring flow: job={job_id}, user={user_name}")

    # 1. Resume
    tailored_md = generate_tailored_resume(job_id, user_name)
    if not tailored_md:
        return False, "Failed to generate tailored resume."

    # 2. Cover letter variants
    cover_letter_dict = generate_cover_letter(job_id, user_name, tailored_md)
    if not cover_letter_dict:
        cover_letter_dict = {"direct": "", "warm": "", "formal": ""}

    # 3. Fit score
    fit_score = calculate_fit_score(job_id, user_name)

    # 4. Export
    job = get_job(job_id)
    company_clean = re.sub(r'[^a-z0-9]', '_', (job["company"] or "company").lower()).strip('_')
    pdf_filename = f"{user_name}_{company_clean}_resume.pdf"
    pdf_path = OUTPUT_DIR / pdf_filename

    pdf_ok = export_resume_to_pdf(tailored_md, str(pdf_path))

    md_path = OUTPUT_DIR / pdf_filename.replace(".pdf", ".md")
    md_path.write_text(tailored_md)

    final_path = str(pdf_path) if pdf_ok else str(md_path)

    # 5. Persist to DB
    with get_connection() as conn:
        conn.execute(
            "UPDATE jobs SET tailored_resume_path=?, outreach_email=?, fit_score=? WHERE id=?",
            (final_path, json.dumps(cover_letter_dict), fit_score, job_id),
        )
        conn.commit()

    logger.info(f"Tailoring complete: {final_path}, fit={fit_score}")
    return True, f"Resume, cover letters, and fit score generated successfully."
