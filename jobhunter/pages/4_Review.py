import streamlit as st
import sys
import os
import re
import time
import json
import html as html_lib
from pathlib import Path

# Fix import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from jobhunter.gui_utils import apply_theme
from jobhunter.database import init_db, get_job, get_hiring_manager, update_job_status
from jobhunter.config import get_active_user, CAREER_OPS_DIR
from jobhunter.careerops_trigger import get_batch_status, get_log_tail, trigger_career_ops, parse_report_scores

st.set_page_config(page_title="Review Application", page_icon="⚡", layout="wide")
apply_theme()
init_db()

# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.markdown('<p class="jh-label">Active User</p>', unsafe_allow_html=True)
active_user = get_active_user() or "ahmed"
st.sidebar.info(f"**{active_user.capitalize()}**")

# ── Job Selection ────────────────────────────────────────────────────────────
if 'review_job' not in st.session_state:
    st.warning("No job selected for review.")
    if st.button("Go to Dashboard"):
        st.switch_page("pages/1_Dashboard.py")
    st.stop()

job_id = st.session_state.review_job
job = get_job(job_id)

if not job:
    st.error("Job not found in database.")
    if st.button("Go to Dashboard"):
        st.switch_page("pages/1_Dashboard.py")
    st.stop()

company = job['company'] if job['company'] else "Unknown Company"
title = job['title'] if job['title'] else "Unknown Role"
score = job['fit_score'] if job['fit_score'] is not None else "N/A"
positioning = job['positioning_used'] if job['positioning_used'] else "Standard"

# ── Title ────────────────────────────────────────────────────────────────────
st.title("Review Application")

# Fetch the career-ops batch status to pull scores for the header
_batch_status = get_batch_status(job_id)
_report_scores = {}
if _batch_status.get("report_num"):
    _report_scores = parse_report_scores(_batch_status["report_num"])

# ── Header metrics row ───────────────────────────────────────────────────────
col1, col2, col3 = st.columns([3, 1, 1])
col1.subheader(f"{title} — {company}")
col2.metric("Fit Score", f"{score}%" if isinstance(score, int) else score)
col3.write(f"**Positioning:** {positioning}")

# Career-Ops sub-scores row (only shown when report has been parsed)
if _report_scores:
    score_labels = {
        "global":     ("Career-Ops", "/5"),
        "match":      ("CV Match",   "/5"),
        "north_star": ("North Star", "/5"),
        "comp":       ("Comp",       "/5"),
        "culture":    ("Culture",    "/5"),
        "legitimacy": ("Legitimacy", "/5"),
    }
    # Show in a single row — only keys that exist in the parsed scores
    keys_present = [k for k in score_labels if k in _report_scores]
    if keys_present:
        score_cols = st.columns(len(keys_present))
        for col, key in zip(score_cols, keys_present):
            label, suffix = score_labels[key]
            val = _report_scores[key]
            col.metric(label, f"{val}{suffix}")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════
# ── Career-Ops Live Progress Panel ──────────────────────────────────────────
# ════════════════════════════════════════════════════════════════════════════



# --- Initialise session-state flags ---
if "career_ops_triggered" not in st.session_state:
    st.session_state.career_ops_triggered = False
if "career_ops_job_id" not in st.session_state:
    st.session_state.career_ops_job_id = None
if "career_ops_start_time" not in st.session_state:
    st.session_state.career_ops_start_time = None

# Check live status from disk every render
batch_status = get_batch_status(job_id)
is_triggered_for_this_job = (st.session_state.career_ops_job_id == job_id
                              and st.session_state.career_ops_triggered)

# ── Panel header ─────────────────────────────────────────────────────────────
st.markdown("### Career-Ops Pipeline")

_CAREER_OPS_DIR = CAREER_OPS_DIR

if is_triggered_for_this_job or batch_status["status"] in ("processing", "completed", "failed"):
    elapsed_str = ""
    if st.session_state.career_ops_start_time:
        elapsed = int(time.time() - st.session_state.career_ops_start_time)
        elapsed_str = f"  •  ⏱ {elapsed // 60}m {elapsed % 60}s"

    status = batch_status["status"]

    # ── STATUS BADGE ─────────────────────────────────────────────────────────
    if status == "processing" or (batch_status["is_running"] and status not in ("completed", "failed")):
        badge_col, _ = st.columns([3, 1])
        badge_col.markdown(
            f'<div style="display:flex;align-items:center;gap:12px;">'
            f'<span style="background:#f0b429;color:#1a1a2e;padding:4px 14px;border-radius:20px;font-weight:700;font-size:13px;">RUNNING</span>'
            f'<span style="color:#8a8a9a;font-size:13px;">{company}{elapsed_str}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)

        # Live log stream
        with st.container():
            log_text = get_log_tail(35)
            st.code(log_text, language=None)

        # Auto-refresh every 4 seconds while running
        time.sleep(4)
        st.rerun()

    elif status == "completed":
        score_str = f"**Score: {batch_status['score']}/5**  •  " if batch_status["score"] else ""
        report_num = batch_status.get("report_num")

        # Find the latest PDF for this job (by company slug in output/)
        output_dir = _CAREER_OPS_DIR / "output"
        company_slug = company.lower().replace(" ", "-")
        matching_pdfs = sorted(output_dir.glob(f"*{company_slug}*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)

        result_col, dl_col = st.columns([4, 1])
        result_col.markdown(
            f'<div style="display:flex;align-items:center;gap:12px;">'
            f'<span style="background:#10b981;color:#fff;padding:4px 14px;border-radius:20px;font-weight:700;font-size:13px;">COMPLETE</span>'
            f'<span style="color:#d4d4e8;font-size:14px;">{score_str}Tailored CV + report ready</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)

        # Result columns: PDF download | Report link | Log expander
        r1, r2, r3 = st.columns(3)

        if matching_pdfs:
            pdf_path = matching_pdfs[0]
            with open(pdf_path, "rb") as f:
                r1.download_button(
                    "📥 Download Tailored CV",
                    f,
                    file_name=pdf_path.name,
                    mime="application/pdf",
                    use_container_width=True,
                )
        else:
            r1.info("PDF not found yet — check career-ops/output/")

        if report_num:
            reports_dir = _CAREER_OPS_DIR / "reports"
            report_matches = list(reports_dir.glob(f"{report_num}-*.md"))
            if report_matches:
                report_md = report_matches[0].read_text(encoding="utf-8")
                r2.download_button(
                    "📄 Download Report",
                    report_md.encode(),
                    file_name=report_matches[0].name,
                    mime="text/markdown",
                    use_container_width=True,
                )
            else:
                r2.info(f"Report {report_num} not found")

        if r3.button("📋 View Log", use_container_width=True):
            st.session_state.career_ops_show_log = not st.session_state.get("career_ops_show_log", False)

        if st.session_state.get("career_ops_show_log"):
            with st.expander("📜 Full Run Log", expanded=True):
                st.code(get_log_tail(60), language=None)

    elif status == "failed":
        st.markdown(
            '<span style="background:#ef4444;color:#fff;padding:4px 14px;border-radius:20px;font-weight:700;font-size:13px;">❌ FAILED</span>',
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        with st.expander("📜 Error Log", expanded=True):
            st.code(get_log_tail(40), language=None)
        if st.button("🔄 Retry Pipeline", type="primary"):
            st.session_state.career_ops_triggered = True
            st.session_state.career_ops_job_id = job_id
            st.session_state.career_ops_start_time = time.time()
            with st.spinner("Re-queueing..."):
                trigger_career_ops(job_id)
            st.rerun()

    # "Run again" option when not running
    if status in ("completed", "failed") and not batch_status["is_running"]:
        if st.button("↩️ Re-run Pipeline", key="rerun_pipeline"):
            st.session_state.career_ops_triggered = True
            st.session_state.career_ops_job_id = job_id
            st.session_state.career_ops_start_time = time.time()
            with st.spinner("Cleaning JD and queueing..."):
                trigger_career_ops(job_id)
            st.rerun()

else:
    # ── Not yet triggered — show the launch button ────────────────────────────
    btn_col, info_col = st.columns([1, 3])
    if btn_col.button("✨ Send to Career-Ops Pipeline", type="primary", use_container_width=True):
        st.session_state.career_ops_triggered = True
        st.session_state.career_ops_job_id = job_id
        st.session_state.career_ops_start_time = time.time()
        with st.spinner("Cleaning JD with local AI and queueing..."):
            success = trigger_career_ops(job_id)
        if success:
            st.rerun()
        else:
            st.error("Failed to trigger Career-Ops pipeline. Check `careerops_last_run.log`.")

    info_col.markdown(
        '<span style="color:#8a8a9a;font-size:13px;">Generates an ATS-optimised tailored CV + evaluation report. '
        'Runs Claude AI in the background — progress shows here automatically.</span>',
        unsafe_allow_html=True,
    )

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)


# ── Two columns: Resume | JD ────────────────────────────────────────────────
left, right = st.columns(2)

with left:
    st.write("**Tailored Resume**")
    st.markdown("<br>", unsafe_allow_html=True)
    pdf_path = job['tailored_resume_path']
    if pdf_path and os.path.exists(pdf_path):
        try:
            from streamlit_pdf_viewer import pdf_viewer
            pdf_viewer(pdf_path)
            with open(pdf_path, "rb") as f:
                st.download_button("📥 Download Resume", f, file_name=f"{company}_resume.pdf", use_container_width=True)
        except ImportError:
            st.info("Install `streamlit-pdf-viewer` for inline PDF preview.")
            st.write(f"Resume file: `{pdf_path}`")
    else:
        st.info("No tailored resume generated yet. Run Career-Ops above to generate one!")

with right:
    st.write("**Job Description**")

    raw_desc = job['description'] if job['description'] else "No description available."
    clean_desc = re.sub(r'<[^>]+>', ' ', raw_desc)
    clean_desc = html_lib.unescape(clean_desc)
    clean_desc = re.sub(r'\s{3,}', '\n\n', clean_desc).strip()

    with st.expander("View Full JD", expanded=True):
        st.write(clean_desc[:3000])
        if len(clean_desc) > 3000:
            with st.expander("... show full description"):
                st.write(clean_desc)

    st.write("**Key Details:**")
    st.write(f"• **Location:** {job['location'] or 'N/A'}")

    salary_str = ""
    if job['salary_min']:
        salary_str += f"${job['salary_min']:,}"
    if job['salary_max']:
        salary_str += f" — ${job['salary_max']:,}"
    st.write(f"• **Salary:** {salary_str if salary_str else 'Undisclosed'}")

    posted = job['posted_date'] or ''
    if posted and posted.lower() not in ('nan', 'nat', ''):
        st.write(f"• **Posted:** {posted}")

    source_map = {"indeed": "Indeed", "linkedin": "LinkedIn", "google": "Google Jobs", "manual": "Manual"}
    source_label = source_map.get((job['source'] or '').lower(), job['source'] or 'Unknown')
    st.write(f"• **Platform:** {source_label}")

    if job['apply_url']:
        st.link_button("🔗 Open Application", job['apply_url'])

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Outreach section ─────────────────────────────────────────────────────────
st.write("**📧 Outreach Email**")

tab1, tab2, tab3 = st.tabs(["Direct", "Warm", "Formal"])

outreach_raw = job['outreach_email'] or "{}"
try:
    outreach = json.loads(outreach_raw)
except (json.JSONDecodeError, TypeError):
    outreach = {"direct": outreach_raw, "warm": outreach_raw, "formal": outreach_raw}

with tab1:
    st.text_area("Direct Email", outreach.get("direct", ""), height=250, key="email_direct")
with tab2:
    st.text_area("Warm Email", outreach.get("warm", ""), height=250, key="email_warm")
with tab3:
    st.text_area("Formal Email", outreach.get("formal", ""), height=250, key="email_formal")

# ── Hiring manager info ──────────────────────────────────────────────────────
st.sidebar.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
st.sidebar.write("**Hiring Manager**")
manager_id = job['hiring_manager_id']
if manager_id:
    manager = get_hiring_manager(manager_id)
    if manager:
        st.sidebar.write(f"**{manager['name']}**")
        if manager['title']:
            st.sidebar.write(manager['title'])
        if manager['email']:
            st.sidebar.write(f"📧 {manager['email']}")
        if manager['linkedin_url']:
            st.sidebar.link_button("🔗 LinkedIn", manager['linkedin_url'])
    else:
        st.sidebar.write(f"Manager ID: {manager_id}")
else:
    st.sidebar.write("No hiring manager found.")
    st.sidebar.caption(
        "Run `python -m jobhunter.main search` from terminal "
        "to discover hiring managers for LinkedIn jobs."
    )

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Action buttons ───────────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)

if col1.button("← Dashboard"):
    st.switch_page("pages/1_Dashboard.py")

if col2.button("Skip"):
    st.switch_page("pages/1_Dashboard.py")

if col3.button("✓ Mark Ready"):
    update_job_status(job_id, "ready")
    st.success("Marked as Ready!")
    st.rerun()

if col4.button("🚀 Apply Now", type="primary"):
    apply_url = job['apply_url']
    if apply_url:
        st.markdown(f'<a href="{apply_url}" target="_blank">🔗 Click here to apply</a>', unsafe_allow_html=True)
    update_job_status(job_id, "applied")
    st.success("Job marked as Applied!")
