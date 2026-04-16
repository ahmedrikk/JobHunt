import streamlit as st
import sys
import os

_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if _root not in sys.path:
    sys.path.insert(0, _root)

from jobhunter.gui_utils import apply_theme
from jobhunter.config import get_active_user, set_active_user, PROFILES_DIR
from jobhunter.profile_loader import load_profile

st.set_page_config(page_title="Settings — JobHunter", page_icon="⚙️", layout="wide")
apply_theme()

active_user = get_active_user() or "ahmed"

st.title("Settings")
st.markdown('<p class="jh-label">User profile, API keys, and search preferences</p>', unsafe_allow_html=True)

# ── Discover available profiles ────────────────────────────────────────────────
profile_files = list(PROFILES_DIR.glob("USER_PROFILE_*.md"))
available_users = [
    f.stem.replace("USER_PROFILE_", "").lower()
    for f in profile_files
    if "TEMPLATE" not in f.stem.upper()
]
if not available_users:
    available_users = ["ahmed"]

# ── Tab layout ─────────────────────────────────────────────────────────────────
tab_user, tab_search, tab_api, tab_about = st.tabs(["User Profile", "Search Settings", "API Keys", "About"])

# ── TAB 1: User Profile ────────────────────────────────────────────────────────
with tab_user:
    st.markdown("#### Active User")

    selected_user = st.selectbox(
        "Switch Active User",
        [u.capitalize() for u in available_users],
        index=available_users.index(active_user) if active_user in available_users else 0,
    )

    if st.button("Set as Active User", type="primary"):
        set_active_user(selected_user.lower())
        st.success(f"Active user set to **{selected_user}**.")
        st.rerun()

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
    st.markdown("#### Profile Summary")

    try:
        profile = load_profile(active_user)

        info_col1, info_col2 = st.columns(2)
        with info_col1:
            st.markdown(f'<p class="jh-label">Full Name</p>', unsafe_allow_html=True)
            st.write(profile.name.get("full", "—"))
            st.markdown(f'<p class="jh-label">Email</p>', unsafe_allow_html=True)
            st.write(profile.contact.get("email", "—"))
            st.markdown(f'<p class="jh-label">Phone</p>', unsafe_allow_html=True)
            st.write(profile.contact.get("phone", "—"))
            st.markdown(f'<p class="jh-label">Location</p>', unsafe_allow_html=True)
            st.write(profile.contact.get("location", "—"))

        with info_col2:
            st.markdown(f'<p class="jh-label">Portfolio</p>', unsafe_allow_html=True)
            portfolio = profile.online_presence.get("portfolio", "—")
            st.write(portfolio)
            st.markdown(f'<p class="jh-label">LinkedIn</p>', unsafe_allow_html=True)
            st.write(profile.online_presence.get("linkedin", "—"))
            st.markdown(f'<p class="jh-label">Experience Entries</p>', unsafe_allow_html=True)
            st.write(str(len(profile.work_experience)))
            st.markdown(f'<p class="jh-label">Target Roles</p>', unsafe_allow_html=True)
            st.write(str(len(profile.target_roles)))

        st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
        st.markdown("#### Target Roles (Priority Order)")
        for i, role in enumerate(profile.target_roles, 1):
            st.markdown(f"`{i}.` {role}")

        st.markdown("#### Deal Breakers")
        for db in profile.deal_breakers:
            st.markdown(f"- {db}")

        st.markdown("#### Work Experience")
        for exp in profile.work_experience:
            with st.expander(f"{exp.company_and_dates} — {exp.title}"):
                st.write(f"**Type:** {exp.job_type}")
                st.write(f"**Master Bullets:** {len(exp.master_bullets)}")
                for b in exp.master_bullets[:2]:
                    st.caption(f"• {b[:120]}{'...' if len(b) > 120 else ''}")

    except Exception as e:
        st.error(f"Could not load profile for **{active_user}**: {e}")

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
    st.markdown("#### Create New User")
    new_user_col1, new_user_col2 = st.columns([3, 1])
    with new_user_col1:
        new_name = st.text_input("New Username", placeholder="aashay")
    with new_user_col2:
        st.write("")
        create_btn = st.button("Create from Template", use_container_width=True)

    if create_btn:
        if not new_name:
            st.error("Enter a username.")
        else:
            template_path = PROFILES_DIR / "USER_PROFILE_TEMPLATE.md"
            new_path = PROFILES_DIR / f"USER_PROFILE_{new_name.upper()}.md"
            if new_path.exists():
                st.warning(f"Profile for **{new_name}** already exists.")
            elif not template_path.exists():
                st.error("Template file not found.")
            else:
                import shutil
                shutil.copy2(template_path, new_path)
                st.success(f"Created profile at `{new_path}`. Edit the file to fill in the details.")

# ── TAB 2: Search Settings ────────────────────────────────────────────────────
with tab_search:
    st.markdown("#### Saved Search Preferences")
    st.caption("These defaults pre-fill the Search page. Edit your profile markdown to update them permanently.")

    try:
        profile = load_profile(active_user)
        target_roles = ", ".join(profile.target_roles)
        locations_str = ", ".join(profile.locations)
    except Exception:
        target_roles = "Creative Strategist, Video Producer, AI Producer"
        locations_str = "Chicago, IL, Remote"

    st.text_input("Target Roles", value=target_roles, disabled=True,
                  help="Edit USER_PROFILE_*.md to change these")
    st.text_input("Preferred Locations", value=locations_str, disabled=True)

    try:
        sal_min_str = profile.salary_requirements.get("Minimum", "$70,000")
        sal_max_str = profile.salary_requirements.get("Stretch", "$130,000")
    except Exception:
        sal_min_str = "$70,000"
        sal_max_str = "$130,000"

    st.text_input("Salary Minimum", value=sal_min_str, disabled=True)
    st.text_input("Salary Stretch", value=sal_max_str, disabled=True)

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
    st.markdown("#### Excluded Companies")
    st.caption("Jobs at these companies are automatically skipped during search.")
    excluded = ["Meta", "TekSystems"]
    for co in excluded:
        st.markdown(f"- `{co}`")
    st.caption("To update exclusions, edit `config.py` → `EXCLUDE_COMPANIES`.")

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
    st.markdown("#### Minimum Fit Score Threshold")
    threshold = st.slider("Only process jobs above this score", 0, 100, 60,
                          help="Jobs below this score are stored but not processed for resume tailoring")
    st.caption(f"Current threshold: **{threshold}%** — jobs above this score will be tailored automatically.")

# ── TAB 3: API Keys ───────────────────────────────────────────────────────────
with tab_api:
    st.markdown("#### API Key Configuration")
    st.caption("Keys are stored as environment variables, not saved in the database or any file.")

    def key_status(env_var: str) -> str:
        val = os.environ.get(env_var, "")
        if val:
            return f"✓ Set (`{val[:8]}...`)"
        return "✗ Not set"

    st.markdown('<p class="jh-label">Anthropic API Key (for resume tailoring)</p>', unsafe_allow_html=True)
    st.code(key_status("ANTHROPIC_API_KEY"))
    anthropic_key = st.text_input("Enter Anthropic API Key", type="password",
                                   placeholder="sk-ant-...", key="anthropic_input")

    st.markdown('<p class="jh-label">LinkedIn Email</p>', unsafe_allow_html=True)
    st.code(key_status("LINKEDIN_EMAIL"))
    linkedin_email = st.text_input("LinkedIn Email", placeholder="you@email.com")

    st.markdown('<p class="jh-label">LinkedIn Password</p>', unsafe_allow_html=True)
    st.code(key_status("LINKEDIN_PASSWORD"))
    linkedin_pass = st.text_input("LinkedIn Password", type="password")

    st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)
    st.info(
        "**How to set keys permanently:**\n\n"
        "Add to your shell config (`~/.zshrc` or `~/.bashrc`):\n\n"
        "```bash\n"
        "export ANTHROPIC_API_KEY='sk-ant-...'\n"
        "export LINKEDIN_EMAIL='you@email.com'\n"
        "export LINKEDIN_PASSWORD='yourpassword'\n"
        "```\n\n"
        "Then restart the app with `streamlit run jobhunter/app.py`."
    )

    if st.button("Apply Keys for This Session", type="primary"):
        changed = []
        if anthropic_key:
            os.environ["ANTHROPIC_API_KEY"] = anthropic_key
            changed.append("ANTHROPIC_API_KEY")
        if linkedin_email:
            os.environ["LINKEDIN_EMAIL"] = linkedin_email
            changed.append("LINKEDIN_EMAIL")
        if linkedin_pass:
            os.environ["LINKEDIN_PASSWORD"] = linkedin_pass
            changed.append("LINKEDIN_PASSWORD")
        if changed:
            st.success(f"Applied for this session: {', '.join(changed)}. Restart app to make permanent.")
        else:
            st.warning("No keys entered.")

# ── TAB 4: About ───────────────────────────────────────────────────────────────
with tab_about:
    st.markdown("#### JobHunter")
    st.markdown("""
    Agentic job application assistant built for **Ahmed Bin Athar (RIK)**.

    **Capabilities:**
    - Indeed + LinkedIn job scraping
    - LLM-powered resume tailoring (Claude API)
    - Hiring manager discovery
    - Personalized outreach drafting
    - Application pipeline tracking

    **Build Status:**

    | Phase | Status |
    |---|---|
    | Foundation (profile, DB, CLI) | ✓ Complete |
    | Streamlit GUI | ✓ Complete |
    | Indeed scraper | ⬜ Pending |
    | LinkedIn scraper | ⬜ Pending |
    | Resume tailor (LLM) | ⬜ Pending |
    | PDF generator (LaTeX) | ⬜ Pending |
    | Outreach drafter | ⬜ Pending |
    | Full orchestration | ⬜ Pending |

    **Run:**
    ```bash
    streamlit run jobhunter/app.py
    ```

    **Profile location:** `jobhunter/data/profiles/USER_PROFILE_AHMED.md`
    """)
