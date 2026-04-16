import streamlit as st
import sys
import os

# Fix import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from jobhunter.gui_utils import apply_theme
from jobhunter.database import init_db, get_analytics_data
from jobhunter.config import get_active_user

st.set_page_config(page_title="Analytics — JobHunter", page_icon="📈", layout="wide")
apply_theme()
init_db()

# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.markdown('<p class="jh-label">Active User</p>', unsafe_allow_html=True)
active_user = get_active_user() or "ahmed"
st.sidebar.info(f"**{active_user.capitalize()}**")

# ── Title ────────────────────────────────────────────────────────────────────
st.title("📈 Analytics")
st.markdown('<p class="jh-label">Application pipeline insights</p>', unsafe_allow_html=True)

# ── Load data ────────────────────────────────────────────────────────────────
data = get_analytics_data()

# Check if we have any data
has_data = bool(data.get("funnel"))

if not has_data:
    st.info(
        "No analytics data yet. Add jobs via **Search** or run the CLI scraper, "
        "then check back here for insights."
    )
    st.stop()

# ── Application Funnel ───────────────────────────────────────────────────────
st.subheader("Application Funnel")

try:
    import plotly.graph_objects as go

    funnel = data["funnel"]
    stage_order = ["discovered", "ready", "applied", "response", "interview", "offer"]
    stage_labels = ["Discovered", "Ready", "Applied", "Responses", "Interview", "Offer"]
    stage_values = [funnel.get(s, 0) for s in stage_order]

    # Only show stages that have values or come before the last non-zero stage
    last_nonzero = 0
    for i, v in enumerate(stage_values):
        if v > 0:
            last_nonzero = i
    show_up_to = max(last_nonzero + 1, 3)  # Always show at least 3 stages

    fig = go.Figure(go.Funnel(
        y=stage_labels[:show_up_to],
        x=stage_values[:show_up_to],
        textinfo="value+percent initial",
        marker=dict(
            color=["#4a9eff", "#e8a235", "#52c07a", "#c484ff", "#c484ff", "#52c07a"][:show_up_to],
        ),
        connector=dict(line=dict(color="#2a2d35")),
    ))
    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#f0ede6", family="Sora, sans-serif"),
        margin=dict(l=10, r=10, t=10, b=10),
        height=350,
    )
    st.plotly_chart(fig, use_container_width=True)

except ImportError:
    st.warning("Install `plotly` for interactive charts: `pip install plotly`")
    for stage, count in data["funnel"].items():
        bar = "█" * min(count, 40)
        st.text(f"  {stage.capitalize():12s} {bar} {count}")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Two-column charts ────────────────────────────────────────────────────────
col_left, col_right = st.columns(2)

# Source Breakdown
with col_left:
    st.subheader("Jobs by Source")
    by_source = data.get("by_source", {})
    if by_source:
        try:
            import plotly.express as px

            fig = px.pie(
                names=list(by_source.keys()),
                values=list(by_source.values()),
                hole=0.45,
                color_discrete_sequence=["#4a9eff", "#e8a235", "#52c07a", "#c484ff", "#8a8a9a"],
            )
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0ede6", family="Sora, sans-serif"),
                margin=dict(l=10, r=10, t=10, b=10),
                height=300,
                showlegend=True,
                legend=dict(font=dict(size=11)),
            )
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            for source, count in by_source.items():
                st.write(f"  • **{source}**: {count}")
    else:
        st.caption("No source data")

# Fit Score Distribution
with col_right:
    st.subheader("Fit Score Distribution")
    scores = data.get("score_distribution", [])
    if scores:
        try:
            import plotly.express as px

            fig = px.histogram(
                x=scores,
                nbins=20,
                labels={"x": "Fit Score", "y": "Count"},
                color_discrete_sequence=["#e8a235"],
            )
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0ede6", family="Sora, sans-serif"),
                xaxis=dict(gridcolor="#2a2d35"),
                yaxis=dict(gridcolor="#2a2d35"),
                margin=dict(l=10, r=10, t=10, b=10),
                height=300,
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            st.write(f"Scores: min={min(scores)}, max={max(scores)}, avg={sum(scores)//len(scores)}")
    else:
        st.caption("No scored jobs yet")

st.markdown('<hr class="jh-divider">', unsafe_allow_html=True)

# ── Bottom section ───────────────────────────────────────────────────────────
col_companies, col_recent = st.columns(2)

with col_companies:
    st.subheader("Top Companies Applied To")
    companies = data.get("top_companies", [])
    if companies:
        for i, (company, count) in enumerate(companies, 1):
            st.write(f"  {i}. **{company}** ({count})")
    else:
        st.caption("No applications yet")

with col_recent:
    st.subheader("Recent Activity (7 Days)")
    recent = data.get("recent", [])
    if recent:
        try:
            import plotly.express as px

            days = [r[0] for r in recent]
            counts = [r[1] for r in recent]
            fig = px.bar(
                x=days, y=counts,
                labels={"x": "Date", "y": "Jobs"},
                color_discrete_sequence=["#4a9eff"],
            )
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0ede6", family="Sora, sans-serif"),
                xaxis=dict(gridcolor="#2a2d35"),
                yaxis=dict(gridcolor="#2a2d35"),
                margin=dict(l=10, r=10, t=10, b=10),
                height=250,
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            for day, count in recent:
                st.write(f"  • {day}: {count} jobs")
    else:
        st.caption("No recent activity")
