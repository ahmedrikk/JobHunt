# JOBHUNTER GUI ADDENDUM

## OVERVIEW

Add a web-based GUI to JobHunter for easier interaction. Two options:

| Option | Pros | Cons | Best For |
|--------|------|------|----------|
| **Streamlit** | Fast to build, Python-native, minimal frontend code | Less customizable, looks "Streamlit-y" | MVP, solo use |
| **React + FastAPI** | Full control, professional look, mobile-friendly | More work, separate frontend/backend | Production, sharing |

**Recommendation:** Start with Streamlit for MVP, migrate to React later if needed.

---

## TECH STACK (Streamlit Option)

```
jobhunter/
├── app.py                    # Streamlit GUI entry point
├── main.py                   # CLI (keep for power users)
├── api/
│   └── server.py             # FastAPI backend (shared by CLI + GUI)
├── gui/
│   ├── pages/
│   │   ├── 1_Dashboard.py
│   │   ├── 2_Search.py
│   │   ├── 3_Pipeline.py
│   │   ├── 4_Review.py
│   │   ├── 5_Analytics.py
│   │   └── 6_Settings.py
│   ├── components/
│   │   ├── job_card.py
│   │   ├── resume_preview.py
│   │   ├── email_editor.py
│   │   └── fit_score_badge.py
│   └── utils/
│       └── session.py
└── ... (existing structure)
```

**Dependencies:**
```
streamlit>=1.30.0
streamlit-aggrid  # Better tables
streamlit-pdf-viewer  # Resume preview
plotly  # Charts
```

---

## SCREENS

### 1. DASHBOARD (Home)

```
┌─────────────────────────────────────────────────────────────┐
│  JobHunter                              [Ahmed ▼] [⚙️]      │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  📊 Pipeline Overview                                       │
│  ┌─────────┬─────────┬─────────┬─────────┬─────────┐       │
│  │ Found   │ Ready   │ Applied │ Response│ Interview│       │
│  │   47    │   12    │    8    │    2    │    1    │       │
│  └─────────┴─────────┴─────────┴─────────┴─────────┘       │
│                                                             │
│  🔥 High Priority Jobs (Fit > 80%)                          │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ UChicago Video Director        85%  [Review] [Apply] │  │
│  │ Shuttlerock Creative           82%  [Review] [Apply] │  │
│  │ Cherry Pick Strategist         78%  [Review] [Apply] │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  📈 This Week                                               │
│  • 12 new jobs discovered                                   │
│  • 3 applications sent                                      │
│  • 1 response received                                      │
│  • Response rate: 33%                                       │
│                                                             │
│  [🔍 Run New Search]  [📄 Process Queue]                    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**Streamlit Code:**
```python
# gui/pages/1_Dashboard.py
import streamlit as st
from database import get_pipeline_stats, get_high_priority_jobs

st.set_page_config(page_title="JobHunter", page_icon="🎯", layout="wide")

st.title("🎯 JobHunter Dashboard")

# User selector
user = st.sidebar.selectbox("Active User", ["Ahmed", "Aashay"])

# Pipeline metrics
stats = get_pipeline_stats(user)
cols = st.columns(5)
cols[0].metric("Found", stats["discovered"])
cols[1].metric("Ready", stats["ready"])
cols[2].metric("Applied", stats["applied"])
cols[3].metric("Responses", stats["responses"])
cols[4].metric("Interviews", stats["interviews"])

# High priority jobs
st.subheader("🔥 High Priority Jobs")
jobs = get_high_priority_jobs(user, min_score=75)
for job in jobs:
    col1, col2, col3 = st.columns([4, 1, 2])
    col1.write(f"**{job.title}** at {job.company}")
    col2.write(f"{job.fit_score}%")
    if col3.button("Review", key=f"review_{job.id}"):
        st.session_state.review_job = job.id
        st.switch_page("pages/4_Review.py")

# Action buttons
col1, col2 = st.columns(2)
if col1.button("🔍 Run New Search", use_container_width=True):
    st.switch_page("pages/2_Search.py")
if col2.button("📄 Process Queue", use_container_width=True):
    with st.spinner("Processing jobs..."):
        process_queue(user)
    st.rerun()
```

---

### 2. SEARCH

```
┌─────────────────────────────────────────────────────────────┐
│  🔍 Job Search                                              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Search Terms        [Creative Strategist, Video Producer] │
│  Location            [Chicago, IL              ] [+ Remote]│
│  Salary Min          [$70,000    ]  Max [$130,000   ]      │
│  Sources             [✓] Indeed  [✓] LinkedIn              │
│                                                             │
│  [🔍 Search Now]                                            │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│                                                             │
│  Results: 47 jobs found                                     │
│                                                             │
│  [✓] Associate Director Video - UChicago          85%      │
│      Chicago, IL | $80K-$110K | Posted 2 days ago          │
│                                                             │
│  [✓] Creative Strategist - Shuttlerock            82%      │
│      Chicago (Hybrid) | $75K-$95K | Posted 1 week ago      │
│                                                             │
│  [ ] Video Producer - Random Corp                 45%      │
│      Chicago, IL | $45K-$55K | Posted 3 days ago           │
│      ⚠️ Below salary minimum                                │
│                                                             │
│  [Process Selected (2)]  [Select All Above 70%]            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**Features:**
- Pre-fill search from user profile's target roles
- Real-time fit scoring as results come in
- Filter by fit score, salary, date posted
- Bulk select for processing
- Show deal-breaker warnings

---

### 3. PIPELINE

```
┌─────────────────────────────────────────────────────────────┐
│  📋 Application Pipeline                    [Filter ▼]      │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ DISCOVERED (23)  │ READY (12)  │ APPLIED (8)       │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │                  │             │                    │   │
│  │ ○ Job A    72%  │ ● Job X 85% │ ✓ Job M   Applied │   │
│  │ ○ Job B    68%  │ ● Job Y 82% │   4/5/2026        │   │
│  │ ○ Job C    65%  │ ● Job Z 78% │                    │   │
│  │                  │             │ ✓ Job N   Applied │   │
│  │ [Process All]    │ [Apply All] │   4/3/2026        │   │
│  │                  │             │                    │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ RESPONSES (2)    │ INTERVIEWS (1)│ OFFERS (0)      │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │                  │               │                  │   │
│  │ 📧 Company X     │ 📅 UChicago   │                  │   │
│  │   "Thank you..." │   4/15 2pm    │   No offers yet  │   │
│  │                  │               │                  │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**Features:**
- Kanban-style drag-and-drop (use streamlit-sortables)
- Click job to open detail/review
- Bulk actions per column
- Color-coded by fit score
- Date tracking for each stage

---

### 4. REVIEW (Most Important Screen)

```
┌─────────────────────────────────────────────────────────────┐
│  📝 Review: Associate Director Video - UChicago             │
│  Fit Score: 85%  |  Positioning: Academic                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────┐  ┌─────────────────────────────┐  │
│  │                     │  │ JOB DESCRIPTION              │  │
│  │                     │  │                              │  │
│  │   TAILORED RESUME   │  │ The Associate Director...   │  │
│  │      (PDF Preview)  │  │                              │  │
│  │                     │  │ Requirements:                │  │
│  │                     │  │ • 5-7 years video...         │  │
│  │                     │  │ • Bachelor's degree...       │  │
│  │                     │  │                              │  │
│  │  [📥 Download]      │  │ [View Full JD]               │  │
│  │  [✏️ Edit Resume]   │  │                              │  │
│  └─────────────────────┘  └─────────────────────────────┘  │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│                                                             │
│  📧 OUTREACH EMAIL                    Hiring Manager:       │
│  ┌─────────────────────────────────┐  Jane Smith            │
│  │ [Direct] [Warm] [Formal]        │  Dir. of Communications│
│  ├─────────────────────────────────┤  jane@uchicago.edu     │
│  │                                 │                        │
│  │ Subject: Video Producer | 15+   │  [🔗 LinkedIn]         │
│  │ Festival Selections | Chicago   │                        │
│  │                                 │                        │
│  │ Dear Jane,                      │                        │
│  │                                 │                        │
│  │ I've spent six years making     │                        │
│  │ videos that help organizations  │                        │
│  │ explain themselves...           │                        │
│  │                                 │                        │
│  │ [Edit]                          │                        │
│  └─────────────────────────────────┘                        │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ [← Previous]  [Skip]  [✓ Mark Ready]  [🚀 Apply Now]│   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**Features:**
- Side-by-side resume preview and JD
- Toggle between email variants
- Inline email editing (with humanization check)
- One-click apply (opens application URL + marks as applied)
- Resume download for manual applications
- Edit resume button (regenerate with different bullets)

**Streamlit Code:**
```python
# gui/pages/4_Review.py
import streamlit as st
from streamlit_pdf_viewer import pdf_viewer

st.title("📝 Review Application")

job = get_job(st.session_state.review_job)

# Header
col1, col2, col3 = st.columns([3, 1, 1])
col1.subheader(f"{job.title} - {job.company}")
col2.metric("Fit Score", f"{job.fit_score}%")
col3.write(f"Positioning: {job.positioning}")

# Two columns: Resume | JD
left, right = st.columns(2)

with left:
    st.write("**Tailored Resume**")
    pdf_viewer(job.tailored_resume_path)
    col1, col2 = st.columns(2)
    with open(job.tailored_resume_path, "rb") as f:
        col1.download_button("📥 Download", f, file_name=f"{job.company}_resume.pdf")
    if col2.button("✏️ Edit"):
        st.session_state.edit_mode = True

with right:
    st.write("**Job Description**")
    with st.expander("View Full JD", expanded=False):
        st.write(job.description)
    
    # Key requirements highlighted
    st.write("**Key Requirements:**")
    for req in job.requirements[:5]:
        st.write(f"• {req}")

st.divider()

# Outreach section
st.write("**📧 Outreach Email**")

# Email variant tabs
tab1, tab2, tab3 = st.tabs(["Direct", "Warm", "Formal"])

with tab1:
    email = st.text_area("Email", job.outreach_direct, height=300)
    
# Hiring manager info
if job.hiring_manager:
    st.sidebar.write("**Hiring Manager**")
    st.sidebar.write(job.hiring_manager.name)
    st.sidebar.write(job.hiring_manager.title)
    if job.hiring_manager.email:
        st.sidebar.write(job.hiring_manager.email)
    st.sidebar.link_button("LinkedIn", job.hiring_manager.linkedin_url)

# Action buttons
col1, col2, col3, col4 = st.columns(4)
if col1.button("← Previous"):
    go_previous()
if col2.button("Skip"):
    go_next()
if col3.button("✓ Mark Ready"):
    mark_ready(job.id)
    go_next()
if col4.button("🚀 Apply Now", type="primary"):
    import webbrowser
    webbrowser.open(job.apply_url)
    mark_applied(job.id)
    st.success("Opened application page. Marked as applied.")
```

---

### 5. ANALYTICS

```
┌─────────────────────────────────────────────────────────────┐
│  📈 Analytics                          [This Month ▼]       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Application Funnel                                         │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Discovered ████████████████████████████████ 47     │   │
│  │  Processed  ██████████████████               23     │   │
│  │  Applied    ████████                          8     │   │
│  │  Responses  ██                                2     │   │
│  │  Interviews █                                 1     │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  Response Rate by Fit Score                                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │         │                                           │   │
│  │   40%   │                              ●            │   │
│  │         │                    ●                      │   │
│  │   20%   │          ●                                │   │
│  │         │  ●                                        │   │
│  │    0%   └───────────────────────────────────────    │   │
│  │         60%      70%      80%      90%              │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  Top Companies Applied To        Avg Response Time          │
│  1. UChicago (3)                 4.2 days                   │
│  2. Grindr (2)                                              │
│  3. Shuttlerock (1)              Best: UChicago (2 days)    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

### 6. SETTINGS

```
┌─────────────────────────────────────────────────────────────┐
│  ⚙️ Settings                                                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  👤 USER PROFILE                                            │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Active User: [Ahmed Bin Athar ▼]                    │   │
│  │                                                     │   │
│  │ [View Profile] [Edit Profile] [Create New User]    │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  🔍 SEARCH SETTINGS                                         │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Target Roles:                                       │   │
│  │ [Creative Strategist] [Video Producer] [+]          │   │
│  │                                                     │   │
│  │ Locations:                                          │   │
│  │ [Chicago, IL] [Remote] [+]                          │   │
│  │                                                     │   │
│  │ Salary Range: $[70,000] - $[130,000]               │   │
│  │                                                     │   │
│  │ Exclude Companies:                                  │   │
│  │ [Meta] [TekSystems] [+]                             │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  🔑 API KEYS                                                │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Anthropic API Key: [••••••••••••••••] [Test]       │   │
│  │ LinkedIn Email:    [••••••••••••••••]              │   │
│  │ LinkedIn Password: [••••••••••••••••]              │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  [Save Settings]                                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## REACT OPTION (If You Want More Control Later)

```
jobhunter/
├── backend/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── jobs.py
│   │   │   ├── users.py
│   │   │   └── search.py
│   │   └── server.py          # FastAPI
│   └── ... (existing code)
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── JobCard.tsx
    │   │   ├── ResumePreview.tsx
    │   │   ├── EmailEditor.tsx
    │   │   └── FitScoreBadge.tsx
    │   ├── pages/
    │   │   ├── Dashboard.tsx
    │   │   ├── Search.tsx
    │   │   ├── Pipeline.tsx
    │   │   ├── Review.tsx
    │   │   ├── Analytics.tsx
    │   │   └── Settings.tsx
    │   ├── hooks/
    │   ├── services/
    │   │   └── api.ts
    │   └── App.tsx
    ├── package.json
    └── tailwind.config.js
```

**Tech Stack:**
- React 18 + TypeScript
- Tailwind CSS + shadcn/ui
- React Query for API calls
- React Router for navigation
- FastAPI backend (Python)

---

## API LAYER (Shared by CLI + GUI)

```python
# api/server.py
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="JobHunter API")

# Jobs
@app.get("/api/jobs")
async def get_jobs(user: str, status: str = None, min_score: int = 0):
    """Get all jobs with optional filters."""
    pass

@app.get("/api/jobs/{job_id}")
async def get_job(job_id: int):
    """Get single job with all details."""
    pass

@app.post("/api/jobs/{job_id}/status")
async def update_job_status(job_id: int, status: str):
    """Update job status (applied, rejected, etc.)."""
    pass

# Search
@app.post("/api/search")
async def search_jobs(query: SearchQuery):
    """Run job search on Indeed/LinkedIn."""
    pass

@app.post("/api/process")
async def process_jobs(job_ids: List[int]):
    """Process jobs (tailor resume, find manager, draft outreach)."""
    pass

# Users
@app.get("/api/users")
async def list_users():
    """List all user profiles."""
    pass

@app.get("/api/users/{name}")
async def get_user(name: str):
    """Get user profile."""
    pass

@app.put("/api/users/{name}")
async def update_user(name: str, profile: UserProfile):
    """Update user profile."""
    pass

# Analytics
@app.get("/api/analytics")
async def get_analytics(user: str, period: str = "month"):
    """Get application analytics."""
    pass
```

---

## QUICK START (Streamlit)

```bash
# Install dependencies
pip install streamlit streamlit-aggrid streamlit-pdf-viewer plotly

# Run the app
streamlit run app.py

# Opens browser at http://localhost:8501
```

**app.py:**
```python
import streamlit as st

st.set_page_config(
    page_title="JobHunter",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Redirect to dashboard
st.switch_page("pages/1_Dashboard.py")
```

---

## MOBILE CONSIDERATIONS

Streamlit is responsive but not mobile-first. If mobile is important:

1. **Streamlit:** Use `st.columns` carefully, test on phone
2. **React:** Use Tailwind's responsive classes, test thoroughly
3. **PWA:** Add manifest.json for "Add to Home Screen"

---

## IMPLEMENTATION ORDER

1. **Phase 1: Basic Streamlit**
   - [ ] Dashboard with pipeline stats
   - [ ] Search page with results
   - [ ] Review page (most important)
   - [ ] Settings page

2. **Phase 2: Polish**
   - [ ] PDF preview in review
   - [ ] Email variant tabs
   - [ ] Kanban pipeline view
   - [ ] Analytics charts

3. **Phase 3: API Layer**
   - [ ] FastAPI backend
   - [ ] Refactor CLI to use API
   - [ ] Refactor Streamlit to use API

4. **Phase 4: React (Optional)**
   - [ ] Migrate to React if needed
   - [ ] Better mobile support
   - [ ] More custom interactions

---

## START HERE

Add this to your Claude Code prompt:

```
Read JOBHUNTER_GUI.md and implement the Streamlit GUI.

Start with:
1. app.py entry point
2. Dashboard page with pipeline stats
3. Review page (most important - PDF preview, email variants, apply button)

Use the existing database and profile system from Phase 1.
```
