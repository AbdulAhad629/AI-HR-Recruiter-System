"""Heuristic extraction of years of experience and education level (offline fallback and
sanity-check for LLM output)."""
import re
from datetime import date

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_DATE = rf"(?:{_MONTH}\s+)?(?:19|20)\d{{2}}"
_RANGE = re.compile(
    rf"({_DATE})\s*(?:-|–|—|to|until)\s*({_DATE}|present|current|now|ongoing|till date)", re.I)
_EDU_LINE = re.compile(
    r"\b(?:bachelor|master|bsc?|msc?|b\.?tech|phd|degree|university|college|school|diploma|"
    r"matric|intermediate|fsc|a-levels?|cgpa|gpa|graduat\w*)\b", re.I)
_JOB_WORDS = re.compile(
    r"\b(?:engineer|developer|intern|analyst|manager|scientist|assistant|consultant|lead|"
    r"designer|officer|researcher|specialist|associate|executive|administrator)\b", re.I)
_WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "twelve": 12}
# "5 years", "3.5 yrs", "Two years", "six month" - but not "25 years old"
_STATED = re.compile(
    r"\b(\d{1,2}(?:\.\d)?|" + "|".join(_WORD_NUM) + r")\s*\+?\s*(years?|yrs?|months?)\b(?!\s*(?:old|of age))",
    re.I)

def _to_month_index(token: str, today: date) -> int:
    token = token.strip().lower()
    if re.match(r"present|current|now|ongoing|till", token):
        return today.year * 12 + today.month
    year = int(re.search(r"(?:19|20)\d{2}", token).group(0))
    m = re.search(_MONTH, token)
    month = MONTHS[m.group(0)[:3].lower()] if m else 1
    return year * 12 + month


def estimate_years_experience(text: str, today: date | None = None) -> float:
    """Union of all date ranges found (overlaps counted once). Falls back to an explicit
    'N years of experience' statement. Capped at 40."""
    today = today or date.today()
    spans = []
    # Work history only: a "2014 - 2018  BS Computer Science" line is education, not experience.
    work_lines = [
        line for line in (text or "").splitlines()
        if not _EDU_LINE.search(line) or _JOB_WORDS.search(line)
    ]
    for start, end in _RANGE.findall("\n".join(work_lines)):
        try:
            s, e = _to_month_index(start, today), _to_month_index(end, today)
        except (AttributeError, KeyError):
            continue
        if e >= s and (e - s) <= 12 * 45:
            spans.append((s, e))

    months, last_end = 0, None
    for s, e in sorted(spans):
        if last_end is None or s > last_end:
            months += e - s
            last_end = e
        elif e > last_end:
            months += e - last_end
            last_end = e
    from_dates = months / 12

    stated = []
    for num, unit in _STATED.findall("\n".join(work_lines)):
        value = float(_WORD_NUM.get(num.lower(), num))
        stated.append(value / 12 if unit.lower().startswith("month") else value)
    from_stated = max(stated) if stated else 0.0

    # Education date ranges ("2018 - 2022 BS") are also matched above; trust an explicit
    # statement if it is larger, otherwise the date-based estimate.
    return round(min(max(from_dates, from_stated), 40.0), 1)


def required_years(text: str) -> float:
    """Parse the job's experience requirement: '3+ years', '2-4 years' (-> 2), 'fresher' (-> 0)."""
    text = (text or "").lower()
    if not text.strip() or re.search(r"fresh|entry|no experience|intern|graduate", text):
        return 0.0
    m = re.search(r"(\d{1,2}(?:\.\d)?)", text)
    return float(m.group(1)) if m else 0.0


EDU_LEVELS = {"Any": 0, "Diploma": 1, "Bachelor": 2, "Master": 3, "PhD": 4}
_EDU_PATTERNS = [
    (4, re.compile(r"\b(?:ph\.?d\.?|doctorate|doctoral)\b", re.I)),
    (3, re.compile(r"\b(?:master'?s?|m\.?sc\.?|mphil|m\.phil|mba|m\.?eng)\b", re.I)),
    (3, re.compile(r"\bMS\s*(?:in|\(|[:,-])|\bM\.S\.\s")),
    (2, re.compile(r"\b(?:bachelor'?s?|b\.?sc\.?|b\.?tech|b\.?eng|b\.?e\.)\b", re.I)),
    (2, re.compile(r"\bBS\s*(?:in|\(|[:,-]|Computer|Software|Data|Electrical|Information|Artificial)")),
    (1, re.compile(r"\b(?:diploma|associate degree|a-levels?|intermediate)\b", re.I)),
]


def detect_education_level(text: str) -> int:
    best = 0
    for level, pattern in _EDU_PATTERNS:
        if pattern.search(text or ""):
            best = max(best, level)
    return best
