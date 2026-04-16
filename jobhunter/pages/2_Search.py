import streamlit as st
import sys
import os
from datetime import datetime, timedelta

# Fix import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from jobhunter.gui_utils import apply_theme, score_class, status_badge_html
from jobhunter.database import init_db, insert_job, get_all_jobs, delete_job, delete_jobs_bulk
from jobhunter.config import get_active_user
from jobhunter.profile_loader import load_profile

st.set_page_config(page_title="Search — JobHunter", page_icon="⚡", layout="wide")
apply_theme()
init_db()

# ── Session State ──────────────────────────────────────────────────────────────
if "selected_jobs" not in st.session_state:
    st.session_state.selected_jobs = set()
if "toast_message" not in st.session_state:
    st.session_state.toast_message = None

# ── Sidebar ────────────────────────────────────────────────────────────────────
st.sidebar.markdown('<p class="jh-label">Active User</p>', unsafe_allow_html=True)
active_user = get_active_user() or "ahmed"
st.sidebar.info(f"**{active_user.capitalize()}**")

import re
def _clean(t): return re.sub(r'\s*\([^)]*\)', '', t).strip()

try:
    profile = load_profile(active_user)
    cleaned_roles = [_clean(r) for r in profile.target_roles[:3]] if profile.target_roles else ["Creative Strategist", "Video Producer"]
    default_roles = ", ".join(cleaned_roles)
    default_location = _clean(profile.locations[0]) if profile.locations else "Chicago, IL"
    default_sal_min = 70000
    default_sal_max = 130000
    deal_breakers = profile.deal_breakers
except Exception:
    default_roles = "Creative Strategist, Video Producer, AI Producer"
    default_location = "Chicago, IL"
    default_sal_min = 70000
    default_sal_max = 130000
    deal_breakers = []

# ── Title ──────────────────────────────────────────────────────────────────────
st.title("Job Search")
st.markdown('<p class="jh-label">Search for new opportunities or add jobs manually</p>', unsafe_allow_html=True)

# ── Tabs ───────────────────────────────────────────────────────────────────────
tab_scrape, tab_manual, tab_database = st.tabs(["Auto Search", "Add Manually", "Job Database"])

# ── TAB 1: Auto Search ─────────────────────────────────────────────────────────
with tab_scrape:
    st.markdown("### Search Parameters")
    st.caption("Parameters pre-filled from your active profile. Scrapers connect to Indeed and LinkedIn.")

    col1, col2 = st.columns(2)
    with col1:
        roles_input = st.text_input("Job Titles (comma-separated)", value=default_roles)
        location_input = st.text_input("Location", value=default_location)
        include_remote = st.checkbox("Include Remote", value=True)
    with col2:
        sal_min = st.number_input("Salary Min ($)", value=default_sal_min, step=5000, format="%d")
        sal_max = st.number_input("Salary Max ($)", value=default_sal_max, step=5000, format="%d")

    col_indeed, col_linkedin, col_google = st.columns(3)
    with col_indeed:
        use_indeed = st.checkbox("Indeed", value=True)
    with col_linkedin:
        use_linkedin = st.checkbox("LinkedIn", value=True)
    with col_google:
        use_google = st.checkbox("Google", value=True)

    col_pages, col_hours = st.columns(2)
    with col_pages:
        pages = st.slider("Pages per query", 1, 5, 2, help="Each page ≈ 15 results")
    with col_hours:
        hours_old = st.number_input("Look back hours", value=24, min_value=1, max_value=720, help="Only return jobs posted within this many hours")

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

    if st.button("Run Search Now", use_container_width=True, type="primary"):
        roles = [r.strip() for r in roles_input.split(",") if r.strip()]
        locations = [location_input]
        if include_remote and "Remote" not in location_input:
            locations.append("Remote")

        if not roles:
            st.error("Please enter at least one job title.")
        else:
            total_new = 0
            total_queries = len(roles) * len(locations)

            with st.status(f"Searching {total_queries} query combinations...", expanded=True) as status:
                # ── Indeed ────────────────────────────────────────────────
                if use_indeed:
                    try:
                        from jobhunter.scrapers.indeed_scraper import IndeedScraper
                        indeed = IndeedScraper(deal_breakers=deal_breakers)

                        for role in roles:
                            for loc in locations:
                                st.write(f"Indeed: `{role}` in `{loc}`...")
                                try:
                                    new_ids = indeed.search_jobs(role, loc, pages=pages, hours_old=hours_old)
                                    total_new += len(new_ids)
                                    st.write(f"  → {len(new_ids)} new jobs")
                                except Exception as e:
                                    st.warning(f"Indeed error for '{role}' in '{loc}': {e}")
                    except ImportError:
                        st.warning(
                            "**python-jobspy not installed.** "
                            "Run: `pip install python-jobspy`"
                        )

                # ── LinkedIn ──────────────────────────────────────────────
                if use_linkedin:
                    try:
                        from jobhunter.scrapers.linkedin_scraper import LinkedInScraper
                        linkedin = LinkedInScraper(deal_breakers=deal_breakers)

                        ln_pages = min(pages, 3)
                        for role in roles:
                            for loc in locations:
                                st.write(f"LinkedIn: `{role}` in `{loc}`...")
                                try:
                                    new_ids = linkedin.search_jobs(role, loc, pages=ln_pages, hours_old=hours_old)
                                    total_new += len(new_ids)
                                    st.write(f"  → {len(new_ids)} new jobs")
                                except Exception as e:
                                    st.warning(f"LinkedIn error for '{role}' in '{loc}': {e}")
                    except ImportError:
                        st.warning(
                            "**python-jobspy not installed.** "
                            "Run: `pip install python-jobspy`"
                        )

                # ── Google ────────────────────────────────────────────────
                if use_google:
                    try:
                        from jobhunter.scrapers.google_scraper import GoogleScraper
                        google_scraper_obj = GoogleScraper(deal_breakers=deal_breakers)

                        for role in roles:
                            for loc in locations:
                                st.write(f"Google: `{role}` in `{loc}`...")
                                try:
                                    new_ids = google_scraper_obj.search_jobs(role, loc, pages=pages, hours_old=hours_old)
                                    total_new += len(new_ids)
                                    st.write(f"  → {len(new_ids)} new jobs")
                                except Exception as e:
                                    st.warning(f"Google error for '{role}' in '{loc}': {e}")
                    except ImportError:
                        st.warning(
                            "**python-jobspy not installed.** "
                            "Run: `pip install python-jobspy`"
                        )

                status.update(
                    label=f"Search complete — {total_new} new jobs found!",
                    state="complete",
                )

            # Auto-score all unscored jobs (fast, no LLM)
            try:
                from jobhunter.tailor import score_all_unscored
                scored_count = score_all_unscored()
                if scored_count > 0:
                    st.write(f"Scored **{scored_count}** jobs automatically.")
            except Exception as e:
                st.warning(f"Auto-scoring skipped: {e}")

            if total_new > 0:
                st.success(f"Found **{total_new}** new jobs! Check the **Job Database** tab below.")
            else:
                st.info("No new jobs found (all duplicates or deal-breakers filtered).")

            st.caption(
                "*Hiring manager discovery requires Playwright and is CLI-only.* "
                "Run `python -m jobhunter.main search` from your terminal."
            )

# ── TAB 2: Manual Add ──────────────────────────────────────────────────────────
with tab_manual:
    st.markdown("### Add a Job Manually")
    st.caption("Paste a job posting you found. The bot will score it against your profile.")

    with st.form("manual_job_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            m_title = st.text_input("Job Title *", placeholder="Creative Strategist")
            m_company = st.text_input("Company *", placeholder="Shuttlerock")
            m_location = st.text_input("Location", placeholder="Chicago, IL")
        with col2:
            m_url = st.text_input("Application URL", placeholder="https://...")
            m_sal_min = st.number_input("Salary Min", value=0, step=5000, format="%d")
            m_sal_max = st.number_input("Salary Max", value=0, step=5000, format="%d")

        m_description = st.text_area(
            "Job Description *",
            placeholder="Paste the full job description here...",
            height=250
        )
        m_notes = st.text_input("Personal Notes", placeholder="Found via LinkedIn, hiring manager is Jane Smith...")

        submitted = st.form_submit_button("Add to Database", use_container_width=True, type="primary")

    if submitted:
        if not m_title or not m_company or not m_description:
            st.error("Title, Company, and Description are required.")
        else:
            # Basic deal-breaker check
            flagged = [db for db in deal_breakers if db.lower() in m_description.lower()]
            if flagged:
                st.warning(f"Deal breaker detected: **{', '.join(flagged)}**. Adding anyway - review manually.")

            from jobhunter.tailor import quick_fit_score
            auto_score = quick_fit_score(m_title, m_description)

            job_data = {
                "source": "manual",
                "external_id": "",
                "title": m_title,
                "company": m_company,
                "location": m_location,
                "salary_min": m_sal_min if m_sal_min > 0 else None,
                "salary_max": m_sal_max if m_sal_max > 0 else None,
                "description": m_description,
                "apply_url": m_url,
                "posted_date": "",
                "status": "discovered",
                "fit_score": auto_score,
                "notes": m_notes,
            }
            job_id = insert_job(job_data)
            st.toast(f"✓ Job added: {m_title} at {m_company}", icon="✅")

# ── TAB 3: Current Database ────────────────────────────────────────────────────
with tab_database:
    st.markdown("### Jobs in Database")

    col_score_btn, col_score_info = st.columns([1, 3])
    with col_score_btn:
        if st.button("Score All Unscored Jobs", help="Fast keyword-based scoring, no LLM needed"):
            from jobhunter.tailor import score_all_unscored
            n = score_all_unscored()
            st.success(f"Scored {n} jobs." if n else "All jobs already scored.")
            st.rerun()
    with col_score_info:
        st.caption("Scores are estimated using keyword matching. Click Review on any job for LLM-refined scoring.")

    # ── Sorting & Filtering ────────────────────────────────────────────────────
    col_sort, col_filter1, col_filter2, col_age = st.columns([2, 2, 1, 1])

    with col_sort:
        sort_by = st.selectbox(
            "Sort by",
            ["Latest Added", "Highest Score", "Oldest First"],
            index=0,
            key="sort_select"
        )

    with col_filter1:
        filter_status = st.selectbox(
            "Status",
            ["All", "Discovered", "Ready", "Applied", "Interview", "Offer", "Rejected"],
            index=0
        )

    with col_filter2:
        min_score_filter = st.slider("Min Score", 0, 100, 0, step=5)

    with col_age:
        hide_old = st.checkbox("< 24hrs", value=False, help="Hide jobs older than 24 hours")

    # Map sort options to database parameter
    sort_map = {
        "Latest Added": "latest",
        "Highest Score": "score",
        "Oldest First": "oldest"
    }

    # Get jobs with improved filtering
    status_arg = None if filter_status == "All" else filter_status.lower()
    older_than_hours = 24 if hide_old else None
    jobs = get_all_jobs(
        status=status_arg,
        min_score=min_score_filter,
        sort_by=sort_map[sort_by],
        older_than_hours=older_than_hours
    )

    if not jobs:
        st.info("No jobs in database matching your filters. Add some above or run a search.")
    else:
        # ── Bulk Actions Bar ───────────────────────────────────────────────────
        if st.session_state.selected_jobs:
            st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
            col_select_info, col_select_all, col_delete, col_deselect = st.columns([2, 1, 1, 1])

            with col_select_info:
                st.markdown(f"**{len(st.session_state.selected_jobs)} job(s) selected**")

            with col_select_all:
                if st.button("Select All", key="select_all_btn"):
                    st.session_state.selected_jobs = set(job["id"] for job in jobs)
                    st.rerun()

            with col_delete:
                if st.button("🗑️ Delete Selected", key="delete_selected_btn", type="secondary"):
                    if st.session_state.selected_jobs:
                        # Show confirmation
                        with st.container(border=True):
                            st.warning(f"Delete {len(st.session_state.selected_jobs)} job(s)?")
                            col_confirm, col_cancel = st.columns(2)
                            with col_confirm:
                                if st.button("✓ Confirm Delete", key="confirm_delete", type="secondary"):
                                    delete_count = delete_jobs_bulk(list(st.session_state.selected_jobs))
                                    st.session_state.selected_jobs.clear()
                                    st.toast(f"✓ Deleted {delete_count} job(s)", icon="✅")
                                    st.rerun()
                            with col_cancel:
                                if st.button("Cancel", key="cancel_delete"):
                                    st.rerun()

            with col_deselect:
                if st.button("Clear Selection", key="deselect_all_btn"):
                    st.session_state.selected_jobs.clear()
                    st.rerun()

            st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

        st.caption(f"{len(jobs)} job(s) found")

        # ── Job Cards with Checkboxes ──────────────────────────────────────
        for job in jobs:
            col_checkbox, col_card, col_actions = st.columns([0.5, 5, 1.5])

            with col_checkbox:
                is_checked = st.checkbox(
                    label="",
                    value=job["id"] in st.session_state.selected_jobs,
                    key=f"checkbox_{job['id']}"
                )
                if is_checked:
                    st.session_state.selected_jobs.add(job["id"])
                else:
                    st.session_state.selected_jobs.discard(job["id"])

            with col_card:
                score = job["fit_score"]
                sc = score_class(score)
                score_html = f'<span class="jh-score {sc}">{score}%</span>' if score else '<span class="jh-score score-low">Unscored</span>'
                badge = status_badge_html(job["status"])
                loc = job["location"] or "Remote"
                sal = ""
                if job["salary_min"]:
                    sal = f"${job['salary_min']:,}"
                    if job["salary_max"]:
                        sal += f" – ${job['salary_max']:,}"

                source_label = job["source"] or "manual"

                # Calculate job age
                from datetime import datetime
                try:
                    discovered = datetime.fromisoformat(job["discovered_date"].replace('Z', '+00:00'))
                    age = datetime.now(discovered.tzinfo) - discovered
                    if age.days == 0:
                        age_text = f"{age.seconds // 3600}h ago"
                    else:
                        age_text = f"{age.days}d ago"
                except:
                    age_text = "Recently"

                st.markdown(f"""
                <div class="jh-card">
                    <div style="display:flex;justify-content:space-between;align-items:start">
                        <div>
                            <div class="jh-card-title">#{job['id']} — {job['title']}</div>
                            <div class="jh-card-sub">{job['company']} · {loc}{' · ' + sal if sal else ''}</div>
                            <div style="margin-top:8px;font-size:0.85em;color:#666">{source_label} · {age_text}</div>
                        </div>
                        <div style="display:flex;gap:8px;align-items:center">{score_html}&nbsp;{badge}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

            with col_actions:
                col_review, col_del = st.columns(2)
                with col_review:
                    if st.button("Review", key=f"db_review_{job['id']}", use_container_width=True):
                        st.session_state.review_job = job["id"]
                        st.switch_page("pages/4_Review.py")

                with col_del:
                    if st.button("Delete", key=f"db_delete_{job['id']}", use_container_width=True):
                        delete_job(job["id"])
                        st.toast(f"✓ Deleted job #{job['id']}", icon="✅")
                        st.rerun()
