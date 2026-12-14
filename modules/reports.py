import pandas as pd
import streamlit as st
from fpdf import FPDF

from database import models

DISCLAIMER = ("AI-generated decision support. Scores are suggestions; every hiring decision "
              "must be made and documented by a human recruiter.")


def clean_text(text) -> str:
    """Core PDF fonts are latin-1 only; unsupported characters become '?'."""
    return "" if text is None else str(text).encode("latin-1", "replace").decode("latin-1")


class _Pdf(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 6, clean_text(DISCLAIMER[:110]), align="C")


def create_pdf_report(candidates, jobs, screening_results, interviews, hr_username) -> bytes:
    pdf = _Pdf()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def heading(text, size=14):
        pdf.set_font("Helvetica", "B", size)
        pdf.multi_cell(0, 9, clean_text(text), new_x="LMARGIN", new_y="NEXT")

    def body(text, size=10):
        pdf.set_font("Helvetica", "", size)
        pdf.multi_cell(0, 6, clean_text(text), new_x="LMARGIN", new_y="NEXT")

    heading("IntelliHire HR Report", 18)
    body(f"Generated for: {hr_username}")
    body(DISCLAIMER)
    pdf.ln(3)

    heading("Summary")
    body(f"Candidates: {len(candidates)} | Jobs: {len(jobs)} | "
         f"Screenings: {len(screening_results)} | Interview sets: {len(interviews)}")
    pdf.ln(3)

    heading("Screening results")
    if not screening_results:
        body("No screening results found.")
    for r in screening_results:
        heading(f"{r['candidate_name']} - {r['job_title']} | {r['match_score']}/100 | "
                f"AI suggestion: {r['suggested_decision'] or 'n/a'}", 11)
        body(r["ai_match_analysis"] or r["ai_summary"] or "")
        pdf.ln(2)

    heading("Interview questions")
    if not interviews:
        body("No interview questions found.")
    for iv in interviews:
        heading(f"{iv['candidate_name']} - {iv['job_title']}", 11)
        body(iv["questions"])
        pdf.ln(2)

    return bytes(pdf.output())


def create_screening_csv(screening_results) -> bytes:
    columns = ["Candidate", "Job", "Match Score", "AI Suggestion", "AI Summary", "Created At"]
    rows = [{
        "Candidate": r["candidate_name"], "Job": r["job_title"], "Match Score": r["match_score"],
        "AI Suggestion": r["suggested_decision"], "AI Summary": r["ai_summary"],
        "Created At": r["created_at"],
    } for r in screening_results]
    return pd.DataFrame(rows, columns=columns).to_csv(index=False).encode("utf-8")


def show_reports_page():
    st.header("Reports")
    user = st.session_state.username

    candidates, jobs = models.get_candidates(user), models.get_jobs(user)
    screenings, interviews = models.get_screening_results(user), models.get_interviews(user)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Candidates", len(candidates))
    c2.metric("Jobs", len(jobs))
    c3.metric("Screenings", len(screenings))
    c4.metric("Interview sets", len(interviews))

    st.subheader("Downloads")
    if st.button("Prepare PDF report"):  # generated on demand, not on every rerun
        st.session_state["pdf_report"] = create_pdf_report(candidates, jobs, screenings, interviews, user)
    if "pdf_report" in st.session_state:
        st.download_button("Download full PDF report", st.session_state["pdf_report"],
                           file_name="intellihire_hr_report.pdf", mime="application/pdf",
                           on_click=models.log_event, args=(user, "report_exported", "report", None, {"type": "pdf"}))

    st.download_button("Download screening CSV", create_screening_csv(screenings),
                       file_name="screening_results.csv", mime="text/csv",
                       on_click=models.log_event, args=(user, "report_exported", "report", None, {"type": "csv"}))

    st.subheader("Screening results")
    for r in screenings:
        with st.expander(f"{r['candidate_name']} - {r['job_title']} | {r['match_score']}/100"):
            st.text(r["ai_match_analysis"])
