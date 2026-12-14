import streamlit as st

from database import models
from utils.resume_parser import ResumeParseError, extract_resume_text
from utils.storage import is_valid_email, is_valid_phone, save_uploaded_file


def show_resume_upload_page():
    st.header("Upload Candidate Resume")
    user = st.session_state.username
    jobs = models.get_jobs(user)

    with st.form("upload_form", clear_on_submit=True):
        name = st.text_input("Candidate Name")
        email = st.text_input("Candidate Email")
        phone = st.text_input("Candidate Phone (optional)")
        job_map = {"- none -": None} | {f"{j['id']} - {j['title']}": j["id"] for j in jobs}
        selected_job = st.selectbox("Apply to job (optional)", list(job_map))
        uploaded = st.file_uploader("Resume (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"])
        submitted = st.form_submit_button("Upload Resume")

    if not submitted:
        return
    if not name.strip() or not uploaded:
        st.error("Candidate name and a resume file are required.")
        return
    if not is_valid_email(email):
        st.error("Please enter a valid email address.")
        return
    if not is_valid_phone(phone):
        st.error("Phone number looks invalid.")
        return
    if models.find_candidate_by_email(email, user):
        st.warning("A candidate with this email already exists. Delete the old record first if you want to replace it.")
        return

    try:
        path = save_uploaded_file(uploaded)
        text = extract_resume_text(path)
    except ResumeParseError as exc:
        st.error(str(exc))
        return

    candidate_id = models.add_candidate(name.strip(), email.strip(), phone.strip(), path, text, user)
    models.log_event(user, "candidate_uploaded", "candidate", candidate_id)

    job_id = job_map[selected_job]
    if job_id:
        models.ensure_application(candidate_id, job_id, user)

    st.success(f"Candidate uploaded. ID: {candidate_id} ({len(text.split())} words extracted)")
