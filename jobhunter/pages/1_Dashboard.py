import streamlit as st
import sys
import os

# Fix import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from jobhunter.gui_utils import apply_theme, score_class, status_badge_html
from jobhunter.database import init_db, get_pipeline_stats, get_high_priority_jobs, insert_job
from jobhunter.config import get_active_user, set_active_user, PROFILES_DIR
from jobhunter.careerops_trigger import get_recent_career_ops_runs, trigger_career_ops

st.set_page_config(page_title="JobHunter", page_icon="⚡", layout="wide")
apply_theme()
init_db()

# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.markdown('<p class="jh-label">Active User</p>', unsafe_allow_html=True)

current_user = get_active_user() or "ahmed"

# Discover available users from profiles directory
available_users = []
for f in PROFILES_DIR.glob("USER_PROFILE_*.md"):
    if "TEMPLATE" not in f.name:
        name = f.stem.replace("USER_PROFILE_", "").lower()
        available_users.append(name)

if not available_users:
    available_users = [current_user]
if current_user not in available_users:
    available_users.append(current_user)

user_display = sorted(set(u.capitalize() for u in available_users))

selected_user = st.sidebar.selectbox(
    "Active User",
    user_display,
    index=user_display.index(current_user.capitalize()) if current_user.capitalize() in user_display else 0,
    label_visibility="collapsed",
)

if selected_user.lower() != current_user:
    set_active_user(selected_user.lower())
    st.rerun()

user_key = selected_user.lower()

# ── Title ────────────────────────────────────────────────────────────────────
st.title("JobHunter Dashboard")

# ── Pipeline Overview ────────────────────────────────────────────────────────
st.markdown('<p class="jh-label">Pipeline overview</p>', unsafe_allow_html=True)

stats = get_pipeline_stats(user_key)
cols = st.columns(5)
metric_items = [
    ("Found", "discovered"),
    ("Ready", "ready"),
    ("Applied", "applied"),
    ("Responses", "responses"),
    ("Interviews", "interviews"),
]
for col, (label, key) in zip(cols, metric_items):
    col.metric(label, stats.get(key, 0))

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── High Priority Jobs ──────────────────────────────────────────────────────
st.subheader("High Priority Jobs (Fit > 75%)")
jobs = get_high_priority_jobs(user_key, min_score=75)

if not jobs:
    st.info("No high priority jobs found. Add jobs via **Search** or run the CLI scraper.")
else:
    for job in jobs:
        col1, col2, col3, col4 = st.columns([5, 1, 1, 1])
        title = job["title"] or "Untitled"
        company = job["company"] or "Unknown"
        score = job["fit_score"]

        sc = score_class(score)
        col1.markdown(
            f'<div class="jh-card-title">{title} <span style="color:#8a8a9a;font-weight:400">at</span> {company}</div>',
            unsafe_allow_html=True,
        )
        col2.markdown(
            f'<span class="jh-score {sc}">{score}%</span>' if score else "",
            unsafe_allow_html=True,
        )

        if col3.button("Review", key=f"review_{job['id']}", use_container_width=True):
            st.session_state.review_job = job["id"]
            st.switch_page("pages/4_Review.py")
        if col4.button("Apply", key=f"apply_{job['id']}", use_container_width=True):
            url = job["apply_url"]
            if url:
                st.markdown(f'<a href="{url}" target="_blank">🔗</a>', unsafe_allow_html=True)
            else:
                st.info("N/A")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Quick Actions ────────────────────────────────────────────────────────────
st.markdown('<p class="jh-label">Quick actions</p>', unsafe_allow_html=True)

col1, col2 = st.columns(2)
if col1.button("Run New Search", use_container_width=True, type="primary"):
    st.switch_page("pages/2_Search.py")
if col2.button("View Pipeline", use_container_width=True):
    st.switch_page("pages/3_Pipeline.py")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Manual JD Processing ───────────────────────────────────────────────────
st.subheader("Process Job Manually")
st.markdown('<p style="color:#8a8a9a;font-size:14px;margin-top:-10px;">Paste a JD here to run the Career-Ops agentic pipeline directly.</p>', unsafe_allow_html=True)

with st.form("manual_jd_form"):
    m_title = st.text_input("Job Title", placeholder="e.g. Senior Software Engineer")
    m_company = st.text_input("Company", placeholder="e.g. Acme Corp")
    m_jd = st.text_area("Job Description", placeholder="Paste the full job description here...", height=150)
    
    submitted = st.form_submit_button("Analyze Job", type="primary", use_container_width=True)
    if submitted:
        if not m_title or not m_company or not m_jd:
            st.error("Please fill out all fields.")
        else:
            with st.spinner("Saving job and triggering pipeline..."):
                job_data = {
                    "title": m_title,
                    "company": m_company,
                    "description": m_jd,
                    "source": "manual",
                }
                new_job_id = insert_job(job_data)
                success = trigger_career_ops(new_job_id)
            if success:
                st.success(f"Successfully queued Job #{new_job_id} for analysis!")
                st.session_state.review_job = new_job_id
                st.switch_page("pages/4_Review.py")
            else:
                st.error("Failed to trigger pipeline.")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Recent Career-Ops Reports ──────────────────────────────────────────────
st.subheader("Recent Career-Ops Reports")
recent_runs = get_recent_career_ops_runs(limit=10)

if not recent_runs:
    st.info("No recent pipeline runs found.")
else:
    for run in recent_runs:
        rcol1, rcol2, rcol3, rcol4 = st.columns([1, 4, 2, 2])
        rcol1.markdown(f"**#{run['job_id']}**")
        
        status = run["status"]
        if status == "processing":
            rcol2.markdown("🔄 **Processing...**")
        elif status == "failed":
            rcol2.markdown("❌ **Failed**")
        else:
            rcol2.markdown("✅ **Completed**")
            
        rcol3.markdown(f"Score: **{run['score']}/5**" if run['score'] else "-")
        
        if rcol4.button("Open Review", key=f"btn_run_{run['job_id']}", use_container_width=True):
            st.session_state.review_job = run['job_id']
            st.switch_page("pages/4_Review.py")
            
    st.markdown("<br><br>", unsafe_allow_html=True)
