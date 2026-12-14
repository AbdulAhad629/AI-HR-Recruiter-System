import streamlit as st

from database import models
from services.experience import EDU_LEVELS


def show_jobs_page():
    st.header("Job Management")
    user = st.session_state.username

    with st.form("add_job_form", clear_on_submit=True):
        title = st.text_input("Job Title")
        department = st.text_input("Department")
        description = st.text_area("Job Description")
        col1, col2 = st.columns(2)
        required = col1.text_area("Must-have skills (comma separated)", help="Synonyms are understood: ML = machine learning")
        nice = col2.text_area("Nice-to-have skills (comma separated)")
        col3, col4 = st.columns(2)
        experience = col3.text_input("Experience required", placeholder="e.g. 3+ years, or Fresher")
        min_edu = col4.selectbox("Minimum education", list(EDU_LEVELS))

        if st.form_submit_button("Add Job"):
            if not title or not description or not required:
                st.error("Please fill Job Title, Description and Must-have skills.")
            else:
                job_id = models.add_job(title, department, description, required, experience, user,
                                        nice_to_have_skills=nice, min_education=min_edu)
                models.log_event(user, "job_created", "job", job_id, {"title": title})
                st.success("Job added successfully.")
                st.rerun()

    st.subheader("Your jobs")
    jobs = models.get_jobs(user)
    if not jobs:
        st.info("No jobs added yet.")
    for job in jobs:
        with st.expander(f"{job['title']} - {job['department'] or 'n/a'}"):
            st.write(job["description"])
            st.write(f"**Must-have:** {job['required_skills']}")
            if job["nice_to_have_skills"]:
                st.write(f"**Nice-to-have:** {job['nice_to_have_skills']}")
            st.write(f"**Experience:** {job['experience_required'] or 'n/a'} | "
                     f"**Min education:** {job['min_education'] or 'Any'}")
            st.caption(f"Created at: {job['created_at']}")
            if st.button("Delete job", key=f"del_job_{job['id']}"):
                models.delete_job(job["id"], user)
                models.log_event(user, "job_deleted", "job", job["id"], {"title": job["title"]})
                st.rerun()
