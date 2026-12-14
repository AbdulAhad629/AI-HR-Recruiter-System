import json

import streamlit as st

from config import settings
from database import models
from services.screening_service import screen_application


def render_breakdown(breakdown: dict):
    rows = []
    for name, comp in breakdown["components"].items():
        rows.append({
            "Component": name.replace("_", " ").title(),
            "Points": f"{comp['points']} / {comp['max_points']}" if comp["applicable"] else "n/a",
            "Detail": comp["detail"],
        })
    st.table(rows)
    c1, c2 = st.columns(2)
    c1.success("Matched: " + (", ".join(breakdown["matched_must"] + breakdown["matched_nice"]) or "none"))
    c2.warning("Missing: " + (", ".join(breakdown["missing_must"] + breakdown["missing_nice"]) or "none"))


def render_flags(flags):
    messages = {
        "possible_prompt_injection": "This resume contains text that looks like instructions to an AI. It was redacted before analysis. Review it manually.",
        "llm_extraction_failed": "LLM was unavailable for extraction: heuristic extraction was used.",
        "llm_narrative_unavailable": "LLM was unavailable: the explanation is the rule-based one.",
        "resume_truncated": "Very long resume: only the first part was sent to the LLM.",
    }
    for flag in flags or []:
        st.warning(messages.get(flag, flag))


def show_screening_page():
    st.header("AI Resume Screening")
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

    o1, o2 = st.columns(2)
    use_llm = o1.checkbox("Use local LLM (Ollama)", value=settings.USE_LLM,
                          help="Off = fully offline, rule-based extraction and explanation")
    anonymize = o2.checkbox("Anonymise resume before screening", value=True,
                            help="Removes name, contact data, gender words, age, nationality, etc.")

    existing = models.get_existing_screening_result(candidate_id, job_id, user)
    if existing:
        st.info(f"Already screened ({existing['match_score']}/100). Running again replaces the previous result.")

    if st.button("Screen candidate", type="primary"):
        candidate = models.get_candidate_by_id(candidate_id, user)
        job = models.get_job_by_id(job_id, user)
        if candidate is None or job is None:
            st.error("Candidate or job not found for this account.")
            return
        with st.spinner("Screening..."):
            out = screen_application(candidate, job, user, use_llm=use_llm, anonymize_resume=anonymize)

        res = out["result"]
        st.metric("Match score", f"{res.total}/100", help="Weighted, explainable score")
        st.write(f"**AI suggestion:** {res.decision} - *a human must make the final decision* "
                 "(use the Ranking & Pipeline page).")
        render_flags(out["flags"])
        if out["redactions"]:
            st.caption("Redacted before screening: " + ", ".join(f"{k} x{v}" for k, v in out["redactions"].items()))
        render_breakdown(res.to_dict())
        with st.expander("Full explanation"):
            st.text(out["analysis"])

    st.subheader("Previous screening results")
    results = models.get_screening_results(user)
    if not results:
        st.info("No screening results yet.")
    for r in results:
        with st.expander(f"{r['candidate_name']} - {r['job_title']} | {r['match_score']}/100 | {r['suggested_decision']}"):
            st.write(r["ai_summary"])
            if r["breakdown_json"]:
                render_breakdown(json.loads(r["breakdown_json"]))
            render_flags(json.loads(r["flags"] or "[]"))
            st.caption(f"Method: {r['scoring_method']} | extraction: {r['extraction_source']} | "
                       f"anonymised: {bool(r['anonymized'])} | updated {r['updated_at']}")
