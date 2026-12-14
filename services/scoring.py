"""Hybrid, explainable candidate scoring.

score = weighted sum of five components (weights in config/settings.py, fixed a priori):
  must-have skills    35   lexical + synonym match (no partial-word matches)
  nice-to-have skills 10
  semantic similarity 25   resume vs job text (sentence embeddings or TF-IDF fallback)
  experience          20   years found vs years required (no bonus above requirement)
  education           10   level found vs minimum level

Components that do not apply to a job (e.g. no nice-to-have list) are dropped and the
remaining weights are re-normalised to 100, so a job is never penalised for what it
did not ask for. Every component is returned with its raw ratio and a text detail.
"""
import re
from dataclasses import asdict, dataclass, field

from config import settings
from genai.extraction import ResumeProfile
from services import embeddings
from services import skills as skill_lib
from services.experience import EDU_LEVELS, required_years


@dataclass
class JobSpec:
    title: str
    description: str = ""
    required_skills: str = ""
    nice_to_have_skills: str = ""
    experience_required: str = ""
    min_education: str = "Any"

    @classmethod
    def from_row(cls, row) -> "JobSpec":
        keys = row.keys()
        get = lambda k: (row[k] if k in keys and row[k] else "")  # noqa: E731
        return cls(
            title=get("title"), description=get("description"),
            required_skills=get("required_skills"), nice_to_have_skills=get("nice_to_have_skills"),
            experience_required=get("experience_required"), min_education=get("min_education") or "Any",
        )

    def text(self) -> str:
        return f"{self.title}. {self.description}. Skills: {self.required_skills}, {self.nice_to_have_skills}"


@dataclass
class ScoreResult:
    total: float
    components: dict = field(default_factory=dict)  # name -> {ratio, weight, points, applicable, detail}
    matched_must: list = field(default_factory=list)
    missing_must: list = field(default_factory=list)
    matched_nice: list = field(default_factory=list)
    missing_nice: list = field(default_factory=list)
    resume_years: float = 0.0
    required_years: float = 0.0
    education_level: int = 0
    embedding_backend: str = ""
    decision: str = "Reject"

    def to_dict(self):
        return asdict(self)


def decide(total: float, must_coverage: float | None, experience_ratio: float | None = None) -> str:
    """AI *suggestion* only. A human always makes the final decision."""
    if total >= settings.SHORTLIST_THRESHOLD:
        decision = "Shortlist"
    elif total >= settings.HOLD_THRESHOLD:
        decision = "Hold"
    else:
        decision = "Reject"
    # Knock-out guard: a high score cannot hide that most must-have skills are missing.
    if decision == "Shortlist" and must_coverage is not None and must_coverage < 0.5:
        decision = "Hold"
    # Evidence guard: skills listed with no work/experience evidence at all (typical of
    # keyword-stuffed CVs) can be at most a Hold.
    if decision == "Shortlist" and experience_ratio is not None and experience_ratio == 0:
        decision = "Hold"
    return decision


def score_label(score: float) -> str:
    if score >= 85:
        return "Excellent match"
    if score >= 70:
        return "Strong match"
    if score >= 55:
        return "Moderate match"
    if score >= 40:
        return "Weak match"
    return "Not recommended"


def hybrid_score(resume_text: str, profile: ResumeProfile, job: JobSpec) -> ScoreResult:
    must = skill_lib.split_skills(job.required_skills)
    nice = skill_lib.split_skills(job.nice_to_have_skills)
    found = profile.skills

    matched_must, missing_must = skill_lib.match_skills(must, resume_text, found)
    matched_nice, missing_nice = skill_lib.match_skills(nice, resume_text, found)

    req_years = required_years(job.experience_required)
    req_edu = EDU_LEVELS.get(job.min_education or "Any", 0)

    semantic = embeddings.similarity(
        embeddings.clean_for_embedding(resume_text), embeddings.clean_for_embedding(job.text())
    )

    c = {}
    weights = dict(settings.SCORE_WEIGHTS)
    if embeddings.backend_name() == "tfidf":
        # TF-IDF is lexical overlap, not semantics: it rewards keyword stuffing, so it gets less say.
        weights["semantic_similarity"] = settings.TFIDF_SEMANTIC_WEIGHT

    def add(name, ratio, applicable, detail):
        c[name] = {"ratio": None if not applicable else round(float(ratio), 4),
                   "weight": weights[name], "applicable": applicable, "detail": detail}

    add("must_have_skills", len(matched_must) / len(must) if must else 0, bool(must),
        f"{len(matched_must)}/{len(must)} required skills found")
    add("nice_to_have_skills", len(matched_nice) / len(nice) if nice else 0, bool(nice),
        f"{len(matched_nice)}/{len(nice)} bonus skills found")
    add("semantic_similarity", semantic, True,
        f"resume/job text similarity {semantic:.2f} ({embeddings.backend_name()})")
    add("experience", min(profile.years_experience / req_years, 1.0) if req_years else 0, req_years > 0,
        f"{profile.years_experience:g} yrs found vs {req_years:g} required")
    add("education", min(profile.education_level / req_edu, 1.0) if req_edu else 0, req_edu > 0,
        f"level {profile.education_level} found vs level {req_edu} required")

    applicable_weight = sum(v["weight"] for v in c.values() if v["applicable"])
    total = 0.0
    for v in c.values():
        if v["applicable"]:
            v["points"] = round(100 * v["weight"] / applicable_weight * v["ratio"], 2)
            v["max_points"] = round(100 * v["weight"] / applicable_weight, 2)
            total += v["points"]
        else:
            v["points"], v["max_points"] = 0.0, 0.0
    total = round(min(total, 100.0), 1)

    coverage = len(matched_must) / len(must) if must else None
    return ScoreResult(
        total=total, components=c,
        matched_must=matched_must, missing_must=missing_must,
        matched_nice=matched_nice, missing_nice=missing_nice,
        resume_years=profile.years_experience, required_years=req_years,
        education_level=profile.education_level, embedding_backend=embeddings.backend_name(),
        decision=decide(total, coverage, c["experience"]["ratio"]),
    )


# ---------------------------------------------------------------------------
# Baseline = the ORIGINAL scorer of this repo, kept bug-for-bug for evaluation:
# a skill "matches" when ANY single word of it occurs in the resume.
# ---------------------------------------------------------------------------
def _old_words(text):
    return re.findall(r"[a-zA-Z0-9+#.]+", (text or "").lower())


def baseline_keyword_score(resume_text: str, required_skills: str) -> float:
    resume_words = set(_old_words(resume_text))
    skills = [s.strip().lower() for s in (required_skills or "").replace("\n", ",").split(",") if s.strip()]
    if not skills:
        return 0.0
    matched = sum(1 for s in skills if any(w in resume_words for w in _old_words(s)))
    return float(int(matched / len(skills) * 100))
