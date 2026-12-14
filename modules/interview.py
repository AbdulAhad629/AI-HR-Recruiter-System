import streamlit as st

from config import settings
from database import models
from genai.interview import generate_interview_questions
from services.anonymizer import anonymize


def show_interview_page():
    st.header("Interview Question Generator")
    user = st.session_state.username

    candidates, jobs = models.get_candidates(user), models.get_jobs(user)
    if not candidates or not jobs:
        st.warning("Add jobs and candidates first.")
        return

    cand_map = {f"{c['id']} - {c['name']}": c["id"] for c in candidates}
    job_map = {f"{j['id']} - {j['title']}": j["id"] for j in jobs}
    col1, col2 = st.columns(2)
    candidate_id = cand_map[col1.selectbox("Candidate", list(cand_map))]
    job_id = job_map[col2.selectbox("Job", list(job_map))]
    use_llm = st.checkbox("Use local LLM (otherwise template questions)", value=settings.USE_LLM)

    candidate = models.get_candidate_by_id(candidate_id, user)
    job = models.get_job_by_id(job_id, user)
    existing = models.get_existing_interview_questions(candidate_id, job_id, user)

    if existing:
        st.success("Saved questions exist for this candidate and job.")
        st.text_area("Saved questions", existing, height=300, disabled=True)

    if st.button("Regenerate questions" if existing else "Generate questions", type="primary"):
        text, _ = anonymize(candidate["resume_text"] or "", candidate["name"])
        with st.spinner("Generating..."):
            questions, source = generate_interview_questions(
                text, job["title"], job["description"] or "", job["required_skills"] or "", use_llm=use_llm)
        models.add_interview_questions(candidate_id, job_id, questions, user)
        models.log_event(user, "interview_generated", "candidate", candidate_id,
                         {"job_id": job_id, "source": source})
        if source == "template":
            st.info("Ollama was not used/available - these are template questions tailored by skill match.")
        st.text_area("Interview questions", questions, height=300)

    st.subheader("Previous questions")
    interviews = models.get_interviews(user)
    if not interviews:
        st.info("No previous questions found.")
    for iv in interviews:
        with st.expander(f"{iv['candidate_name']} - {iv['job_title']} ({iv['created_at']})"):
            st.text(iv["questions"])
