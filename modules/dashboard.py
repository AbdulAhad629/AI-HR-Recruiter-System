import pandas as pd
import streamlit as st

from database import models
from services import embeddings


def show_dashboard_page():
    st.header("Dashboard")
    user = st.session_state.username

    jobs = models.get_jobs(user)
    candidates = models.get_candidates(user)
    screenings = models.get_screening_results(user)
    interviews = models.get_interviews(user)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Jobs", len(jobs))
    c2.metric("Candidates", len(candidates))
    c3.metric("Screenings", len(screenings))
    c4.metric("Interview sets", len(interviews))

    st.subheader("Hiring pipeline")
    counts = models.count_applications(user)
    if counts:
        df = pd.DataFrame({"Applications": [counts.get(s, 0) for s in models.STATUSES]}, index=models.STATUSES)
        st.bar_chart(df)
    else:
        st.info("No applications yet. Upload resumes and link them to a job.")

    left, right = st.columns(2)
    with left:
        st.subheader("Recent jobs")
        for job in jobs[:5]:
            st.write(f"**{job['title']}** - {job['department'] or 'n/a'}")
        if not jobs:
            st.info("No jobs added yet.")
    with right:
        st.subheader("Recent candidates")
        for cand in candidates[:5]:
            st.write(f"**{cand['name']}** - {cand['email']}")
        if not candidates:
            st.info("No candidates uploaded yet.")

    st.caption(f"Semantic backend in use: `{embeddings.backend_name()}`")
