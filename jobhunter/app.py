import streamlit as st
import sys
import os
from pathlib import Path

# Ensure JobApplication/ is on sys.path for package imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from jobhunter.database import init_db

# Initialize the database on every app startup so tables always exist
init_db()

st.set_page_config(
    page_title="JobHunter",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# In Streamlit, multi-page apps natively discover Python files inside a pages/ directory
# However, redirecting directly to 1_Dashboard is possible via switch_page.
try:
    st.switch_page("pages/1_Dashboard.py")
except Exception as e:
    st.error(f"Error loading dashboard: {e}")
    st.write("Please run this app from the `JobApplication` directory.")
