"""Remove personally identifying and protected-characteristic information before screening.

This reduces (it cannot eliminate) the chance that scoring or the LLM is influenced
by name, gender, age, nationality, marital status, religion, photo, or contact data.
It is regex-based and deliberately conservative; always keep a human in the loop.
"""
import re

_PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    ("url", re.compile(r"(?:https?://|www\.)\S+|(?:linkedin|github|gitlab|behance)\.com/\S+", re.I), "[URL]"),
    ("phone", re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{8,}\d)(?!\w)"), "[PHONE]"),
    # whole "Personal details" style lines: the value is removed, the label too
    ("personal_line", re.compile(
        r"^[ \t]*(?:date of birth|dob|d\.o\.b\.?|birth ?date|age|gender|sex|marital status|"
        r"nationality|religion|cnic|passport(?: no\.?| number)?|father'?s? name|mother'?s? name|"
        r"photo|picture|place of birth|domicile|address)\b[^\n]*$", re.I | re.M), "[REMOVED]"),
    ("age_phrase", re.compile(r"\b\d{2}[- ]?(?:years?|yrs?)[- ]old\b|\baged?\s*:?\s*\d{2}\b", re.I), "[AGE]"),
    ("title", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx)\.?\s+(?=[A-Z\[])"), ""),
    ("gender_words", re.compile(
        r"\b(?:he|she|him|his|hers?|himself|herself|male|female|man|woman|gentleman|lady|"
        r"husband|wife|father|mother|son|daughter)\b", re.I), "[GENDERED]"),
]


def anonymize(text: str, candidate_name: str = "") -> tuple[str, dict]:
    """Return (anonymised_text, {category: number_of_redactions})."""
    counts: dict[str, int] = {}
    result = text or ""

    # Contact data first, so a name inside an e-mail/URL does not leave a broken fragment.
    for label, pattern, replacement in _PATTERNS[:3]:
        result, n = pattern.subn(replacement, result)
        if n:
            counts[label] = counts.get(label, 0) + n

    # Candidate's own name (full and each part >= 3 chars) is replaced first.
    if candidate_name and candidate_name.strip():
        parts = [candidate_name.strip()] + [p for p in re.split(r"\s+", candidate_name.strip()) if len(p) >= 3]
        total = 0
        for part in sorted(set(parts), key=len, reverse=True):
            result, n = re.subn(rf"\b{re.escape(part)}\b", "[NAME]", result, flags=re.I)
            total += n
        if total:
            counts["name"] = total

    for label, pattern, replacement in _PATTERNS[3:]:
        result, n = pattern.subn(replacement, result)
        if n:
            counts[label] = counts.get(label, 0) + n

    return result, counts
