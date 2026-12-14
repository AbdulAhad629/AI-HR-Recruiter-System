import json

import pandas as pd
import streamlit as st

from config import settings
from database import models
from modules.screening import render_breakdown, render_flags
from services.screening_service import screen_many


def show_ranking_page():
    st.header("Ranking & Hiring Pipeline")
    st.info("The AI ranks and suggests. **Only a recruiter can Shortlist, Hold or Reject** - "
            "every decision is stored in the audit log.")
    user = st.session_state.username

    jobs = models.get_jobs(user)
    if not jobs:
        st.warning("Add a job first.")
        return
    job_map = {f"{j['id']} - {j['title']}": j["id"] for j in jobs}
    job_id = job_map[st.selectbox("Job", list(job_map))]
    job = models.get_job_by_id(job_id, user)

    candidates = models.get_candidates(user)
    pipeline = models.get_pipeline_for_job(job_id, user)
    linked_ids = {p["candidate_id"] for p in pipeline}

    # ---------- link + bulk screen ----------
    with st.expander("Add candidates / run bulk screening", expanded=not pipeline):
        unlinked = [c for c in candidates if c["id"] not in linked_ids]
        pick = st.multiselect("Add candidates to this job",
                              [f"{c['id']} - {c['name']}" for c in unlinked])
        if st.button("Add selected") and pick:
            for item in pick:
                models.ensure_application(int(item.split(" - ")[0]), job_id, user)
            models.log_event(user, "candidates_linked", "job", job_id, {"count": len(pick)})
            st.rerun()
        if unlinked and st.button(f"Add all {len(unlinked)} remaining candidates"):
            for c in unlinked:
                models.ensure_application(c["id"], job_id, user)
            models.log_event(user, "candidates_linked", "job", job_id, {"count": len(unlinked)})
            st.rerun()

        st.divider()
        o1, o2, o3 = st.columns(3)
        use_llm = o1.checkbox("Use local LLM", value=settings.USE_LLM, key="bulk_llm")
        anonymize = o2.checkbox("Anonymise resumes", value=True, key="bulk_anon")
        only_new = o3.checkbox("Only unscreened", value=True)

        if st.button("Screen candidates for this job", type="primary", disabled=not pipeline):
            rows = [models.get_candidate_by_id(p["candidate_id"], user) for p in pipeline
                    if not (only_new and p["match_score"] is not None)]
            if not rows:
                st.info("Everyone is already screened.")
            else:
                bar = st.progress(0.0, text="Starting...")
                outcomes = screen_many(
                    rows, job, user, use_llm, anonymize,
                    progress=lambda i, n, name: bar.progress(i / n, text=f"{i}/{n} - {name}"))
                failed = [(cid, err) for cid, out, err in outcomes if err]
                st.success(f"Screened {len(outcomes) - len(failed)} candidate(s).")
                for cid, err in failed:
                    st.error(f"Candidate {cid} failed: {err}")
                st.rerun() if not failed else None

    pipeline = models.get_pipeline_for_job(job_id, user)
    if not pipeline:
        st.info("No candidates linked to this job yet.")
        return

    # ---------- ranked table ----------
    status_filter = st.multiselect("Filter by status", models.STATUSES, default=models.STATUSES)
    shown = [p for p in pipeline if p["status"] in status_filter]

    table = pd.DataFrame([{
        "Rank": i, "Candidate": p["candidate_name"],
        "Score": p["match_score"], "AI suggestion": p["suggested_decision"] or "-",
        "Status (human)": p["status"],
        "Flags": ", ".join(json.loads(p["flags"] or "[]")) or "",
    } for i, p in enumerate(shown, 1)])
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.download_button("Download ranking (CSV)", table.to_csv(index=False).encode("utf-8"),
                       file_name=f"ranking_job_{job_id}.csv", mime="text/csv",
                       on_click=models.log_event, args=(user, "ranking_exported", "job", job_id))

    # ---------- per-candidate review ----------
    st.subheader("Review & decide")
    for p in shown:
        score = "not screened" if p["match_score"] is None else f"{p['match_score']}/100"
        with st.expander(f"{p['candidate_name']} - {score} - {p['status']}"):
            if p["breakdown_json"]:
                render_flags(json.loads(p["flags"] or "[]"))
                st.write(f"**AI suggestion:** {p['suggested_decision']}  *(not a decision)*")
                render_breakdown(json.loads(p["breakdown_json"]))
                st.text(p["ai_match_analysis"])
            else:
                st.caption("Not screened yet.")

            default = p["status"] if p["status"] in models.HR_DECISION_STATUSES else models.HR_DECISION_STATUSES[1]
            c1, c2 = st.columns([1, 3])
            decision = c1.selectbox("Your decision", models.HR_DECISION_STATUSES,
                                    index=models.HR_DECISION_STATUSES.index(default),
                                    key=f"dec_{p['candidate_id']}")
            note = c2.text_input("Reason / note (recommended)", value=p["hr_note"] or "",
                                 key=f"note_{p['candidate_id']}")
            if st.button("Save decision", key=f"save_{p['candidate_id']}"):
                models.set_application_status(p["candidate_id"], job_id, user, decision, note)
                st.success(f"Marked as {decision}.")
                st.rerun()
