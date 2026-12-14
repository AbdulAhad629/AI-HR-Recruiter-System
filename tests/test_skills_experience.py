from datetime import date

from services import skills
from services.experience import detect_education_level, estimate_years_experience, required_years


def test_no_partial_word_match():
    # old behaviour: "machine" alone satisfied the skill "machine learning"
    assert not skills.skill_in_text("machine learning", "machine operator, learning on the job")
    assert skills.skill_in_text("machine learning", "Applied machine learning to churn")


def test_synonyms_and_separators():
    text = "Used sklearn, Keras and k8s; strong ML background. github actions pipelines."
    for s in ("scikit-learn", "tensorflow", "kubernetes", "machine learning", "ci/cd"):
        assert skills.skill_in_text(s, text), s
    assert skills.skill_in_text("scikit-learn", "I used scikit learn")


def test_punctuation_and_special_tokens():
    assert skills.skill_in_text("python", "Strong in Python.")       # trailing dot
    assert skills.skill_in_text("c++", "Wrote C++, Java")
    assert skills.skill_in_text("c#", "Built apps in C#.")
    assert not skills.skill_in_text("c", "Wrote C++ only")           # 'C' must not match 'C++'
    assert skills.skill_in_text("c", "Languages: C, Java")
    assert not skills.skill_in_text("java", "JavaScript developer")  # java != javascript


def test_split_skills_dedupes():
    assert skills.split_skills("Python, SQL\nDocker; python") == ["Python", "SQL", "Docker"]


def test_years_union_and_education_excluded():
    text = ("Software Engineer, Jan 2019 - Mar 2022\nML Engineer Jun 2021 - Present\n"
            "BS Computer Science 2014 - 2018, University of X")
    years = estimate_years_experience(text, today=date(2026, 12, 1))
    assert 7.5 <= years <= 8.2          # union of the two jobs, education not counted


def test_stated_years_forms():
    assert estimate_years_experience("Backend developer, 3 years.") == 3
    assert estimate_years_experience("Two years as analyst") == 2
    assert estimate_years_experience("Six month internship") == 0.5
    assert estimate_years_experience("25 years old developer") == 0


def test_required_years_and_education():
    assert required_years("3+ years") == 3
    assert required_years("Fresher") == 0
    assert required_years("") == 0
    assert detect_education_level("PhD in physics") == 4
    assert detect_education_level("MS in AI") == 3
    assert detect_education_level("BS Computer Science") == 2
    assert detect_education_level("Proficient in MS Office") == 0   # not a master's degree
