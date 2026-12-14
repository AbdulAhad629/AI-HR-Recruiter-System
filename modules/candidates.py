import streamlit as st

from database import models


def show_candidates_page():
    st.header("Candidates")
    user = st.session_state.username
    candidates = models.get_candidates(user)

    if not candidates:
        st.info("No candidates uploaded yet.")
        return

    query = st.text_input("Search by name or email").strip().lower()
    for cand in candidates:
        if query and query not in f"{cand['name']} {cand['email']}".lower():
            continue
        with st.expander(f"{cand['id']} - {cand['name']}"):
            st.write(f"**Email:** {cand['email']}  |  **Phone:** {cand['phone'] or 'n/a'}")
            st.caption(f"Uploaded at: {cand['created_at']}")
            st.text_area("Extracted resume text", cand["resume_text"], height=220,
                         key=f"resume_text_{cand['id']}", disabled=True)
            if st.button("Delete candidate", key=f"del_cand_{cand['id']}"):
                models.delete_candidate(cand["id"], user)
                models.log_event(user, "candidate_deleted", "candidate", cand["id"])
                st.rerun()
