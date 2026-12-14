from config import settings
from genai.extraction import ResumeProfile, extract_resume_profile
from services.scoring import JobSpec, baseline_keyword_score, decide, hybrid_score

JOB = JobSpec("ML Engineer", "Build NLP models", "Python, machine learning, Docker, Kubernetes",
              "AWS, SQL", "3+ years", "Bachelor")

GOOD = ("ML Engineer, Jan 2020 - Present. Built NLP and machine learning models in Python, "
        "deployed with Docker on Kubernetes and AWS. SQL. BS Computer Science.")
BAD = "Warehouse supervisor for 5 years. Manage inventory and shift schedules. High school diploma."


def score(text, job=JOB):
    return hybrid_score(text, extract_resume_profile(text, use_llm=False), job)


def test_good_beats_bad_by_wide_margin():
    good, bad = score(GOOD), score(BAD)
    assert good.total >= 75 and good.decision == "Shortlist"
    assert bad.total < 25 and bad.decision == "Reject"


def test_weights_sum_to_100():
    assert sum(settings.SCORE_WEIGHTS.values()) == 100


def test_breakdown_points_add_up_to_total():
    r = score(GOOD)
    assert abs(sum(c["points"] for c in r.components.values()) - r.total) < 0.15


def test_not_applicable_components_do_not_penalise():
    job = JobSpec("Analyst", "", "SQL", "", "", "Any")   # no nice-to-have, no experience, no education
    r = score("Used SQL daily for reporting.", job)
    assert r.components["nice_to_have_skills"]["applicable"] is False
    assert r.components["experience"]["applicable"] is False
    assert r.total > 50


def test_keyword_stuffing_cannot_be_shortlisted():
    stuffed = "Skills: Python, machine learning, Docker, Kubernetes, AWS, SQL. Objective: a challenging role."
    r = score(stuffed)
    assert r.decision != "Shortlist"          # no experience evidence


def test_missing_most_must_haves_caps_decision():
    assert decide(95, must_coverage=0.25, experience_ratio=1.0) == "Hold"
    assert decide(95, must_coverage=1.0, experience_ratio=1.0) == "Shortlist"


def test_experience_has_no_bonus_above_requirement():
    base = ResumeProfile(skills=["python"], years_experience=3)
    more = ResumeProfile(skills=["python"], years_experience=15)
    job = JobSpec("Dev", "", "Python", "", "3 years", "Any")
    assert hybrid_score("python", base, job).total == hybrid_score("python", more, job).total


def test_baseline_reproduces_old_partial_match_bug():
    # kept deliberately: the evaluation compares against the original behaviour
    assert baseline_keyword_score("machine operator", "machine learning") == 100
    assert score("machine operator, learning on the job", JobSpec("X", "", "machine learning")).matched_must == []
