import streamlit as st

from auth import security
from auth.login import login_form, logout_button
from database.db import init_db
from modules.audit import show_audit_page
from modules.candidates import show_candidates_page
from modules.dashboard import show_dashboard_page
from modules.evaluation import show_evaluation_page
from modules.interview import show_interview_page
from modules.jobs import show_jobs_page
from modules.ranking import show_ranking_page
from modules.reports import show_reports_page
from modules.resume_upload import show_resume_upload_page
from modules.screening import show_screening_page

st.set_page_config(page_title="IntelliHire - AI HR Recruiter", page_icon="🧑‍💼", layout="wide")


@st.cache_resource
def _bootstrap():
    init_db()
    security.migrate_plaintext_passwords()
    security.bootstrap_admin_from_env()
    return True


_bootstrap()

for key, default in (("logged_in", False), ("username", ""), ("role", "")):
    st.session_state.setdefault(key, default)

if not st.session_state.logged_in:
    login_form()
    st.stop()

st.title("🧑‍💼 IntelliHire - AI HR Recruiter")
st.caption("Explainable hybrid screening with a local LLM (Ollama). AI suggests, humans decide.")

logout_button()
st.sidebar.markdown("---")

PAGES = {
    "Dashboard": show_dashboard_page,
    "Jobs": show_jobs_page,
    "Upload Resume": show_resume_upload_page,
    "Candidates": show_candidates_page,
    "Screening": show_screening_page,
    "Ranking & Pipeline": show_ranking_page,
    "Interview": show_interview_page,
    "Reports": show_reports_page,
    "Audit Log": show_audit_page,
    "Evaluation": show_evaluation_page,
}

PAGES[st.sidebar.radio("Navigation", list(PAGES))]()
