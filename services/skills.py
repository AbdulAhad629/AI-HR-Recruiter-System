"""Skill normalisation and matching.

Fixes the old matcher, where "machine learning" matched on the single word
"machine", "scikit-learn" matched on "learn", and "Python." (end of sentence)
did not match "python".
"""
import re
from functools import lru_cache

# canonical name -> aliases (canonical is always an alias of itself)
SYNONYMS = {
    "machine learning": ["ml", "machine-learning", "statistical learning"],
    "deep learning": ["dl", "neural networks", "neural network", "deep neural networks"],
    "natural language processing": ["nlp", "text mining", "computational linguistics"],
    "computer vision": ["cv", "image recognition", "image processing"],
    "large language models": ["llm", "llms", "large language model", "generative ai", "genai"],
    "scikit-learn": ["sklearn", "scikit learn"],
    "pytorch": ["torch"],
    "tensorflow": ["tf", "keras"],
    "javascript": ["js", "ecmascript", "es6"],
    "typescript": ["ts"],
    "python": ["py", "python3"],
    "postgresql": ["postgres", "psql"],
    "mongodb": ["mongo"],
    "kubernetes": ["k8s"],
    "docker": ["containers", "containerization", "containerisation"],
    "amazon web services": ["aws"],
    "google cloud platform": ["gcp", "google cloud"],
    "microsoft azure": ["azure"],
    "ci/cd": ["cicd", "continuous integration", "continuous delivery", "github actions", "jenkins"],
    "rest api": ["rest", "restful", "rest apis", "restful api", "restful apis", "web api"],
    "react": ["reactjs", "react.js"],
    "node.js": ["nodejs", "node"],
    "sql": ["structured query language"],
    "data analysis": ["data analytics", "analytics"],
    "data visualization": ["data visualisation", "dashboards", "tableau", "power bi"],
    "pandas": ["dataframes"],
    "langchain": ["langgraph"],
    "retrieval augmented generation": ["rag"],
    "fastapi": ["fast api"],
    "streamlit": [],
    "git": ["github", "gitlab", "version control"],
    "c++": ["cpp"],
    "c#": ["csharp", "c sharp"],
    "r": [],
    "c": [],
    "java": [],
    "linux": ["unix", "bash"],
    "agile": ["scrum", "kanban"],
    "project management": ["pmp"],
    "communication": ["communication skills"],
    "excel": ["microsoft excel", "ms excel"],
}

_ALIAS_TO_CANON = {}
for _canon, _aliases in SYNONYMS.items():
    _ALIAS_TO_CANON[_canon] = _canon
    for _alias in _aliases:
        _ALIAS_TO_CANON.setdefault(_alias, _canon)

# One-letter skills ("C", "R") must be matched case-sensitively or every "c"/"r" would hit.
_CASE_SENSITIVE = {"c", "r"}

_SEP = r"[\s\-_/]*"


def split_skills(text: str) -> list[str]:
    """'Python, SQL\\nDocker' -> ['Python', 'SQL', 'Docker'] (order kept, de-duplicated)."""
    seen, out = set(), []
    for item in re.split(r"[,\n;|•]+", text or ""):
        item = item.strip(" \t-*•")
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def canonical(skill: str) -> str:
    key = re.sub(r"\s+", " ", (skill or "").strip().lower())
    return _ALIAS_TO_CANON.get(key, key)


def aliases_of(skill: str) -> set[str]:
    canon = canonical(skill)
    names = {canon, (skill or "").strip().lower()}
    names.update(a for a, c in _ALIAS_TO_CANON.items() if c == canon)
    return {n for n in names if n}


@lru_cache(maxsize=2048)
def _pattern(skill_key: str) -> re.Pattern:
    names = sorted(aliases_of(skill_key), key=len, reverse=True)
    parts = []
    for name in names:
        # "scikit-learn" / "scikit learn" / "scikit_learn" are equivalent
        tokens = re.split(r"[\s\-_]+", name)
        parts.append(_SEP.join(re.escape(t) for t in tokens))
    body = "|".join(parts)
    flags = 0 if canonical(skill_key) in _CASE_SENSITIVE else re.IGNORECASE
    if canonical(skill_key) in _CASE_SENSITIVE:
        body = "|".join(p.upper() for p in parts)
    # custom boundaries: plain \b breaks on "c++" and "c#"
    return re.compile(rf"(?<![A-Za-z0-9+#]){'(?:' + body + ')'}(?![A-Za-z0-9+#])", flags)


def skill_in_text(skill: str, text: str) -> bool:
    return bool(_pattern(canonical(skill)).search(text or ""))


def match_skills(skills: list[str], text: str, extra_found: list[str] | None = None):
    """Return (matched, missing). `extra_found` are skills already extracted by the LLM."""
    extra = {canonical(s) for s in (extra_found or [])}
    matched, missing = [], []
    for skill in skills:
        if skill_in_text(skill, text) or canonical(skill) in extra:
            matched.append(skill)
        else:
            missing.append(skill)
    return matched, missing


def find_known_skills(text: str) -> list[str]:
    """Scan the text for any skill in our vocabulary (offline replacement for LLM skill extraction)."""
    return [canon for canon in SYNONYMS if skill_in_text(canon, text)]
