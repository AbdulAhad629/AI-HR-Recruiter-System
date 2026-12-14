import json

import pandas as pd
import streamlit as st

from database import models


def show_audit_page():
    st.header("Audit Log")
    st.caption("Every login, screening run and human hiring decision is recorded here.")
    user, role = st.session_state.username, st.session_state.role
    is_admin = role == "HR Admin"

    scope_all = is_admin and st.checkbox("Show all users (admin)", value=False)
    rows = models.get_audit_log(None if scope_all else user, limit=1000)
    actions = sorted({r["action"] for r in rows})
    chosen = st.multiselect("Actions", actions, default=actions)
    rows = [r for r in rows if r["action"] in chosen]

    if not rows:
        st.info("No events.")
        return

    df = pd.DataFrame([{
        "When (UTC)": r["created_at"], "User": r["hr_username"], "Action": r["action"],
        "Entity": f"{r['entity_type'] or ''} {r['entity_id'] or ''}".strip(),
        "Details": r["details"] or "",
    } for r in rows])
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.download_button("Download audit log (CSV)", df.to_csv(index=False).encode("utf-8"),
                       file_name="audit_log.csv", mime="text/csv")

    decisions = [r for r in rows if r["action"] == "status_changed"]
    if decisions:
        st.subheader("Human decisions")
        for r in decisions[:50]:
            d = json.loads(r["details"] or "{}")
            st.write(f"`{r['created_at']}` candidate {r['entity_id']} / job {d.get('job_id')}: "
                     f"**{d.get('from')} -> {d.get('to')}** by {r['hr_username']} - {d.get('note') or 'no note'}")
