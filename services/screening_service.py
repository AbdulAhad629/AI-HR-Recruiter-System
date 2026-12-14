"""Orchestrates one screening: anonymise -> extract -> score -> explain -> persist."""
import logging
from typing import Callable, Optional

from config import settings
from database import models
from genai.extraction import extract_resume_profile
from genai.llm_client import LLMError, get_client
from services.anonymizer import anonymize
from services.scoring import JobSpec, ScoreResult, hybrid_score, score_label

logger = logging.getLogger(__name__)

NARRATIVE_SYSTEM = (
    "You are an HR assistant. Write a neutral, factual 2-3 sentence explanation of a candidate "
    "screening result using ONLY the facts provided. Do not mention or infer gender, age, "
    "nationality or religion. Do not give a hiring decision."
)


def build_explanation(result: ScoreResult) -> str:
    """Deterministic 'why this score' text (always available, never hallucinated)."""
    lines = [f"Overall: {result.total}/100 ({score_label(result.total)}). "
             f"AI suggestion: {result.decision} (human review required)."]
    for name, comp in result.components.items():
        label = name.replace("_", " ").capitalize()
        if comp["applicable"]:
            lines.append(f"- {label}: {comp['points']}/{comp['max_points']} - {comp['detail']}")
        else:
            lines.append(f"- {label}: not applicable for this job")
    lines.append(f"Matched required skills: {', '.join(result.matched_must) or 'none'}")
    lines.append(f"Missing required skills: {', '.join(result.missing_must) or 'none'}")
    if result.matched_nice or result.missing_nice:
        lines.append(f"Matched bonus skills: {', '.join(result.matched_nice) or 'none'}")
    return "\n".join(lines)


def _narrative(job_title: str, result: ScoreResult, use_llm: bool) -> tuple[str, Optional[str]]:
    """LLM narrative from *structured facts only* (the raw resume never reaches this prompt)."""
    if not use_llm:
        return "", None
    prompt = (
        f"Role: {job_title}\nScore: {result.total}/100\n"
        f"Matched required skills: {', '.join(result.matched_must) or 'none'}\n"
        f"Missing required skills: {', '.join(result.missing_must) or 'none'}\n"
        f"Experience found: {result.resume_years:g} years (required {result.required_years:g})\n"
        "Write the explanation."
    )
    try:
        return get_client().generate(prompt, system=NARRATIVE_SYSTEM, max_tokens=160).strip(), None
    except LLMError as exc:
        logger.warning("LLM narrative skipped: %s", exc)
        return "", "llm_narrative_unavailable"


def screen_application(candidate, job_row, hr_username: str, use_llm: Optional[bool] = None,
                       anonymize_resume: bool = True) -> dict:
    """Screen one candidate for one job and persist the result. Returns a dict for the UI."""
    use_llm = settings.USE_LLM if use_llm is None else use_llm
    resume_text = candidate["resume_text"] or ""
    flags: list[str] = []

    text, redactions = (anonymize(resume_text, candidate["name"]) if anonymize_resume
                        else (resume_text, {}))

    profile = extract_resume_profile(text, use_llm=use_llm)
    flags.extend(profile.flags)

    job = JobSpec.from_row(job_row)
    result = hybrid_score(text, profile, job)

    narrative, narrative_flag = _narrative(job.title, result, use_llm)
    if narrative_flag:
        flags.append(narrative_flag)

    analysis = build_explanation(result)
    if narrative:
        analysis += f"\n\nAI explanation: {narrative}"
    summary = (f"{score_label(result.total)} - {result.decision} suggested. "
               f"{len(result.matched_must)}/{len(result.matched_must) + len(result.missing_must)} "
               f"required skills matched.")

    models.upsert_screening_result(
        candidate["id"], job_row["id"], hr_username, result.total, summary, analysis,
        breakdown=result.to_dict(), suggested_decision=result.decision,
        scoring_method=f"hybrid/{result.embedding_backend}", extraction_source=profile.source,
        anonymized=anonymize_resume, flags=flags,
    )
    models.mark_screened(candidate["id"], job_row["id"], hr_username)
    models.log_event(hr_username, "screening_run", "candidate", candidate["id"], {
        "job_id": job_row["id"], "score": result.total, "suggested": result.decision,
        "anonymized": anonymize_resume, "redactions": redactions,
        "extraction": profile.source, "flags": flags,
    })
    return {"result": result, "summary": summary, "analysis": analysis, "flags": flags,
            "redactions": redactions, "profile": profile}


def screen_many(candidate_rows, job_row, hr_username: str, use_llm: Optional[bool] = None,
                anonymize_resume: bool = True, progress: Optional[Callable[[int, int, str], None]] = None):
    """Bulk screening. One failing resume never stops the batch."""
    outcomes, total = [], len(candidate_rows)
    for i, candidate in enumerate(candidate_rows, 1):
        try:
            outcome = screen_application(candidate, job_row, hr_username, use_llm, anonymize_resume)
            outcomes.append((candidate["id"], outcome, None))
        except Exception as exc:  # noqa: BLE001 - report and continue
            logger.exception("Screening failed for candidate %s", candidate["id"])
            outcomes.append((candidate["id"], None, str(exc)))
        if progress:
            progress(i, total, candidate["name"])
    models.log_event(hr_username, "bulk_screening", "job", job_row["id"], {
        "candidates": total, "failed": sum(1 for _, o, _e in outcomes if o is None)})
    return outcomes
