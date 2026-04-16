"""Shared utilities for JobHunter Streamlit GUI: theme injection, helpers."""
import streamlit as st
import os
import sys

def fix_path():
    """Add JobApplication/ to sys.path so 'from jobhunter.x import ...' works."""
    pages_dir = os.path.dirname(os.path.abspath(__file__))
    # __file__ is jobhunter/gui_utils.py, so parent is jobhunter/, parent of that is JobApplication/
    job_app_dir = os.path.dirname(pages_dir)
    if job_app_dir not in sys.path:
        sys.path.insert(0, job_app_dir)


THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600;700&family=Fira+Sans:wght@300;400;500;600;700&display=swap');

/* ─── Global & Typography ────────────────────────────────────────── */
.stApp {
    background-color: #020617 !important;
}

h1, h2, h3, .stTitle {
    font-family: 'Fira Sans', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: -0.01em;
    color: #F8FAFC !important;
}

p, div, span, li, label {
    font-family: 'Fira Sans', sans-serif !important;
    color: #cbd5e1; /* Default slate-300 */
}

/* ─── Sidebar ─────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background-color: #0F172A !important;
    border-right: 1px solid #1E293B;
}

/* ─── Metrics ─────────────────────────────────────────────────────── */
[data-testid="stMetricLabel"] {
    font-family: 'Fira Code', monospace !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.05em !important;
    text-transform: uppercase !important;
    color: #94A3B8 !important; /* Slate 400 */
}

[data-testid="stMetricValue"] {
    font-family: 'Fira Code', monospace !important;
    font-size: 2.0rem !important;
    font-weight: 600 !important;
    color: #F8FAFC !important;
}

/* ─── Buttons ─────────────────────────────────────────────────────── */
.stButton > button {
    font-family: 'Fira Code', monospace !important;
    font-weight: 500 !important;
    font-size: 0.75rem !important;
    border-radius: 4px !important;
    border: 1px solid #334155 !important;
    background: #0F172A !important;
    color: #F8FAFC !important;
    transition: transform 0.1s ease, background 0.15s ease, border-color 0.15s ease;
}

.stButton > button:hover {
    border-color: #22C55E !important;
    background: #1E293B !important;
}

.stButton > button:active {
    transform: scale(0.97);
}

button[kind="primary"], .stButton > button[kind="primary"] {
    background: #22C55E !important;
    color: #020617 !important;
    border-color: #22C55E !important;
    font-weight: 600 !important;
}

button[kind="primary"]:hover {
    background: #16a34a !important; /* Green 600 */
    border-color: #16a34a !important;
}

/* ─── Inputs ─────────────────────────────────────────────────────── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    background-color: #0F172A !important;
    border-color: #1E293B !important;
    color: #F8FAFC !important;
    font-family: 'Fira Sans', sans-serif !important;
    border-radius: 4px !important;
}

.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus,
.stSelectbox > div > div:focus-within {
    border-color: #38BDF8 !important; /* Sky 400 */
    box-shadow: 0 0 0 1px #38BDF8 !important;
}

/* ─── Tabs ────────────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab"] {
    font-family: 'Fira Code', monospace !important;
    font-size: 0.75rem !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: #22C55E !important;
}

/* ─── Expander ────────────────────────────────────────────────────── */
.streamlit-expanderHeader {
    font-family: 'Fira Code', monospace !important;
    font-size: 0.8rem !important;
    color: #F8FAFC !important;
}

/* ─── Custom Components ──────────────────────────────────────────── */
.jh-card {
    background: #0F172A;
    border: 1px solid #1E293B;
    padding: 16px 20px;
    margin-bottom: 12px;
    border-radius: 6px;
    transition: transform 0.1s ease;
}

.jh-card-title {
    font-family: 'Fira Sans', sans-serif;
    font-weight: 600;
    font-size: 1.05rem;
    color: #F8FAFC;
    margin: 0 0 6px 0;
}

.jh-card-sub {
    font-family: 'Fira Code', monospace;
    font-size: 0.72rem;
    color: #94A3B8;
}

.jh-pipeline-col {
    background: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 6px;
    padding: 14px;
    min-height: 320px;
}

.jh-col-header {
    font-family: 'Fira Code', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #94A3B8;
    border-bottom: 1px solid #1E293B;
    padding-bottom: 10px;
    margin-bottom: 14px;
}

.jh-score {
    font-family: 'Fira Code', monospace;
    font-weight: 600;
    font-size: 0.85rem;
}

/* Adjust colors for green/sky theme */
.score-high { color: #22C55E !important; }  /* Green */
.score-mid  { color: #38BDF8 !important; }  /* Sky */
.score-low  { color: #94A3B8 !important; }  /* Slate */

.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 4px;
    font-family: 'Fira Code', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

/* Badges use slate backgrounds with vivid borders/text for a flat neon-accent look */
.badge-blue     { background: #0F172A; color: #38BDF8; border: 1px solid #38BDF8; }
.badge-amber    { background: #0F172A; color: #FBBF24; border: 1px solid #FBBF24; }
.badge-green    { background: #0F172A; color: #22C55E; border: 1px solid #22C55E; }
.badge-purple   { background: #0F172A; color: #A78BFA; border: 1px solid #A78BFA; }
.badge-red      { background: #0F172A; color: #F87171; border: 1px solid #F87171; }
.badge-gray     { background: #0F172A; color: #94A3B8; border: 1px solid #475569; }

.jh-divider {
    border: none;
    border-top: 1px solid #1E293B;
    margin: 20px 0;
}

.jh-label {
    font-family: 'Fira Code', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #94A3B8;
    margin-bottom: 6px;
}
</style>
"""


def apply_theme():
    """Inject JobHunter dark editorial CSS into the current page."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def score_class(score):
    if score is None:
        return "score-low"
    if score >= 75:
        return "score-high"
    if score >= 55:
        return "score-mid"
    return "score-low"


def status_badge_html(status: str) -> str:
    status = (status or "discovered").lower()
    badge_map = {
        "discovered": "badge-blue",
        "scored":     "badge-blue",
        "ready":      "badge-amber",
        "applied":    "badge-green",
        "response":   "badge-purple",
        "responses":  "badge-purple",
        "interview":  "badge-purple",
        "offer":      "badge-green",
        "rejected":   "badge-red",
    }
    css = badge_map.get(status, "badge-gray")
    return f'<span class="badge {css}">{status}</span>'


def job_card_html(title: str, company: str, score, location: str = "", status: str = "") -> str:
    sc = score_class(score)
    score_str = f'<span class="jh-score {sc}">{score}%</span>' if score else ""
    badge = status_badge_html(status) if status else ""
    loc = f" &middot; {location}" if location else ""
    return f"""
    <div class="jh-card">
        <div class="jh-card-title">{title} <span style="color:#8a8a9a;font-weight:400">at</span> {company}</div>
        <div class="jh-card-sub">{loc.strip(' &middot;') if loc else ""}&nbsp;</div>
        <div style="margin-top:6px;display:flex;gap:8px;align-items:center">{score_str}{badge}</div>
    </div>
    """
