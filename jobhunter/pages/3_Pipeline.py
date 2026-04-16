import streamlit as st
import sys
import os

# Fix import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from jobhunter.gui_utils import apply_theme, score_class, status_badge_html
from jobhunter.database import init_db, get_jobs_by_status, update_job_status
from jobhunter.config import get_active_user

st.set_page_config(page_title="Pipeline — JobHunter", page_icon="⚡", layout="wide")
apply_theme()
init_db()

# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.markdown('<p class="jh-label">Active User</p>', unsafe_allow_html=True)
active_user = get_active_user() or "ahmed"
st.sidebar.info(f"**{active_user.capitalize()}**")

# ── Title ────────────────────────────────────────────────────────────────────
st.title("Application Pipeline")
st.markdown('<p class="jh-label">Track jobs through your application workflow</p>', unsafe_allow_html=True)

# ── Pipeline Stages ──────────────────────────────────────────────────────────
stages = [
    ("Discovered", "discovered", "badge-blue"),
    ("Ready", "ready", "badge-amber"),
    ("Applied", "applied", "badge-green"),
    ("Responses", "response", "badge-purple"),
    ("Interview", "interview", "badge-purple"),
    ("Offer", "offer", "badge-green"),
    ("Rejected", "rejected", "badge-red"),
]

# Top row: main pipeline stages
st.markdown("### Main Pipeline")
col_disc, col_ready, col_applied = st.columns(3)

pipeline_cols = [
    (col_disc, "Discovered", "discovered"),
    (col_ready, "Ready", "ready"),
    (col_applied, "Applied", "applied"),
]

for col, label, status_key in pipeline_cols:
    with col:
        jobs = get_jobs_by_status(status_key)
        st.markdown(
            f'<div class="jh-pipeline-col">'
            f'<div class="jh-col-header">{label} ({len(jobs)})</div>',
            unsafe_allow_html=True,
        )

        if not jobs:
            st.caption("No jobs")
        else:
            for job in jobs[:10]:  # Show max 10 per column
                score = job["fit_score"]
                sc = score_class(score)
                score_str = f'<span class="jh-score {sc}" style="font-size:0.72rem">{score}%</span>' if score else ""

                st.markdown(
                    f'<div class="jh-card" style="padding:10px 12px;margin-bottom:6px">'
                    f'<div class="jh-card-title" style="font-size:0.82rem">{job["title"]}</div>'
                    f'<div class="jh-card-sub">{job["company"] or ""} {score_str}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                # Action buttons for this job
                bcol1, bcol2 = st.columns(2)
                if bcol1.button("Review", key=f"pipe_rev_{status_key}_{job['id']}", use_container_width=True):
                    st.session_state.review_job = job["id"]
                    st.switch_page("pages/4_Review.py")

                # Status progression button
                next_status = {"discovered": "ready", "ready": "applied", "applied": "response"}
                if status_key in next_status:
                    next_label = next_status[status_key].capitalize()
                    if bcol2.button(f"→ {next_label}", key=f"pipe_adv_{status_key}_{job['id']}", use_container_width=True):
                        update_job_status(job["id"], next_status[status_key])
                        st.rerun()

            if len(jobs) > 10:
                st.caption(f"... and {len(jobs) - 10} more")

        st.markdown("</div>", unsafe_allow_html=True)

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# Bottom row: later stages
st.markdown("### Outcomes")
col_resp, col_interview, col_offer, col_reject = st.columns(4)

outcome_cols = [
    (col_resp, "Responses", "response"),
    (col_interview, "Interview", "interview"),
    (col_offer, "Offer", "offer"),
    (col_reject, "Rejected", "rejected"),
]

for col, label, status_key in outcome_cols:
    with col:
        jobs = get_jobs_by_status(status_key)
        st.markdown(
            f'<div class="jh-pipeline-col" style="min-height:150px">'
            f'<div class="jh-col-header">{label} ({len(jobs)})</div>',
            unsafe_allow_html=True,
        )

        if not jobs:
            st.caption("None yet")
        else:
            for job in jobs[:5]:
                st.markdown(
                    f'<div class="jh-card" style="padding:8px 10px;margin-bottom:4px">'
                    f'<div class="jh-card-title" style="font-size:0.78rem">{job["title"]}</div>'
                    f'<div class="jh-card-sub">{job["company"] or ""}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if st.button("Review", key=f"out_rev_{status_key}_{job['id']}", use_container_width=True):
                    st.session_state.review_job = job["id"]
                    st.switch_page("pages/4_Review.py")

        st.markdown("</div>", unsafe_allow_html=True)
