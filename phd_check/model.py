"""Course record parsing: CSV / pasted text in, normalized Course objects out."""

import csv
import io
import re
from typing import Dict, List, Optional, Tuple

from . import catalog

# Grade points used for the candidacy GPA (section 3.5).
GRADE_POINTS = {
    "A+": 4.0, "A": 4.0, "A-": 3.7,
    "B+": 3.3, "B": 3.0, "B-": 2.7,
    "C+": 2.3, "C": 2.0, "C-": 1.7,
    "D+": 1.3, "D": 1.0, "D-": 0.7,
    "F": 0.0,
}
# Grades that carry credit but no grade points.
NON_GPA_PASSING = {"S", "P", "CR", "T", "TR", "W-EXEMPT"}
NON_GPA_FAILING = {"U", "NC", "W", "WF", "I", "IP", "X"}

SEASON_MONTH = {"spring": 1, "winter": 1, "summer": 6, "fall": 8, "autumn": 8}

_CODE_RE = re.compile(r"^\s*([A-Za-z]{2,5})\s*[-_ ]?\s*(\d{3})\s*([A-Za-z]{0,2})\s*$")
_TRUE = {"y", "yes", "true", "t", "1", "transfer", "transferred"}
_FALSE = {"", "n", "no", "false", "f", "0", "-", "none"}

CSV_FIELDS = ["code", "title", "credits", "grade", "term", "transfer"]


class CourseError(ValueError):
    """Raised when a row cannot be turned into a Course."""


def normalize_title(title: str) -> str:
    """Fold a course title to a comparable key (case, punctuation, spacing)."""
    t = title.lower().replace("&", "and")
    t = t.replace("–", "-").replace("—", "-").replace("’", "'")
    t = re.sub(r"\b(intro)\b", "introduction", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


def parse_code(raw: str) -> Tuple[str, str, str]:
    """Split 'CS 791Y' into ('CS', '791', 'Y'). Raises CourseError if unparsable."""
    m = _CODE_RE.match(raw or "")
    if not m:
        raise CourseError("cannot read course code %r" % (raw,))
    return m.group(1).upper(), m.group(2), m.group(3).upper()


def parse_term(raw: str) -> Optional[Tuple[int, int]]:
    """Return (year, month) for 'Fall 2023', '2023 Fall', '2023-08', or None."""
    if not raw:
        return None
    s = raw.strip().lower()
    m = re.search(r"(spring|summer|fall|autumn|winter)\D*(\d{4})", s)
    if m:
        return int(m.group(2)), SEASON_MONTH[m.group(1)]
    m = re.search(r"(\d{4})\D*(spring|summer|fall|autumn|winter)", s)
    if m:
        return int(m.group(1)), SEASON_MONTH[m.group(2)]
    m = re.match(r"^(\d{4})[-/](\d{1,2})$", s)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"^(\d{4})$", s)
    if m:
        return int(m.group(1)), 8
    return None


def parse_bool(raw: str) -> bool:
    s = (raw or "").strip().lower()
    if s in _TRUE:
        return True
    if s in _FALSE:
        return False
    raise CourseError("cannot read yes/no value %r" % (raw,))


class Course(object):
    """One transcript line, normalized."""

    def __init__(self, code, title, credits, grade, term, transfer, row=0):
        self.raw_code = code.strip()
        self.dept, self.number, self.suffix = parse_code(code)
        self.title = (title or "").strip()
        self.title_key = normalize_title(self.title)
        self.credits = float(credits)
        self.grade = (grade or "").strip().upper()
        self.raw_term = (term or "").strip()
        self.term = parse_term(term)
        self.transfer = transfer
        self.row = row

    @property
    def code(self) -> str:
        return "%s %s%s" % (self.dept, self.number, self.suffix)

    @property
    def level(self) -> int:
        """600 for 600-level, 700 for 700-level, 0 for anything lower."""
        n = int(self.number)
        return (n // 100) * 100 if n >= 600 else 0

    @property
    def is_cse(self) -> bool:
        return self.dept in catalog.CSE_DEPTS

    @property
    def grade_points(self) -> Optional[float]:
        return GRADE_POINTS.get(self.grade)

    @property
    def passed(self) -> bool:
        if self.grade in NON_GPA_FAILING:
            return False
        if self.grade in NON_GPA_PASSING or self.grade == "":
            return True
        pts = self.grade_points
        return pts is not None and pts >= GRADE_POINTS["D"]

    def meets_grade(self, minimum: str = "B") -> bool:
        """True when the grade is `minimum` or better. S/P counts as meeting it."""
        if self.grade in NON_GPA_PASSING:
            return True
        pts = self.grade_points
        if pts is None:
            return False
        return pts >= GRADE_POINTS[minimum]

    def is_number(self, numbers) -> bool:
        return self.number in numbers

    def __repr__(self):
        return "<Course %s %r %.1f %s>" % (self.code, self.title, self.credits, self.grade)


def _clean_header(name: str) -> str:
    key = re.sub(r"[^a-z]+", "", (name or "").lower())
    aliases = {
        "course": "code", "coursecode": "code", "coursenumber": "code",
        "subjectcatalog": "code", "catalog": "code", "number": "code",
        "coursetitle": "title", "name": "title", "description": "title",
        "credit": "credits", "credithours": "credits", "units": "credits",
        "hours": "credits", "creditsearned": "credits",
        "grades": "grade", "finalgrade": "grade", "letter": "grade",
        "lettergrade": "grade",
        "semester": "term", "termtaken": "term", "when": "term", "date": "term",
        "istransfer": "transfer", "transferred": "transfer",
        "transfercredit": "transfer",
    }
    return aliases.get(key, key)


def parse_rows(rows: List[Dict[str, str]]) -> Tuple[List[Course], List[str]]:
    courses, problems = [], []
    for i, row in enumerate(rows, start=2):  
        cleaned = {}
        for key, value in row.items():
            if key is None:
                continue
            cleaned[_clean_header(key)] = (value or "").strip()
        if not any(cleaned.get(f) for f in CSV_FIELDS):
            continue
        try:
            transfer = parse_bool(cleaned.get("transfer", ""))
            credits = cleaned.get("credits", "").strip()
            courses.append(Course(
                code=cleaned.get("code", ""),
                title=cleaned.get("title", ""),
                credits=float(credits) if credits else 0.0,
                grade=cleaned.get("grade", ""),
                term=cleaned.get("term", ""),
                transfer=transfer,
                row=i,
            ))
        except (CourseError, ValueError) as exc:
            problems.append("Row %d skipped: %s" % (i, exc))
    return courses, problems


def load_csv(path: str) -> Tuple[List[Course], List[str]]:
    with io.open(path, "r", encoding="utf-8-sig", newline="") as handle:
        text = handle.read()
    return load_csv_text(text)


def load_csv_text(text: str) -> Tuple[List[Course], List[str]]:
    text = text.strip("\n")
    if not text.strip():
        return [], []
    first_line = text.splitlines()[0]
    has_header = _clean_header(first_line.split(",")[0]) == "code"
    if has_header:
        reader = csv.DictReader(io.StringIO(text))
        return parse_rows(list(reader))
    rows = []
    for values in csv.reader(io.StringIO(text)):
        if not any(v.strip() for v in values):
            continue
        rows.append(dict(zip(CSV_FIELDS, values + [""] * len(CSV_FIELDS))))
    return parse_rows(rows)


SAMPLE_CSV = """code,title,credits,grade,term,transfer
CS 677,Analysis of Algorithms,3,A,Fall 2021,no
CS 646,Principles of Operating Systems,3,B+,Spring 2022,no
CS 682,Artificial Intelligence,3,A-,Fall 2021,no
CS 645,Internet Security,3,B,Spring 2022,no
CS 791S,Neural Networks,3,A,Fall 2022,no
CS 786,Advanced Computer Vision,3,A,Spring 2023,no
CS 776,Evolutionary Computing,3,B+,Fall 2022,no
CS 732,Theory of Parallel and Distributed Processing,3,A,Spring 2023,no
MATH 745,Numerical Analysis,3,A,Fall 2023,no
CS 793A,Independent Study,3,A,Spring 2024,no
CS 694,Internship,3,S,Summer 2023,no
CS 792,Graduate Seminar,3,S,Fall 2024,no
CPE 795,Comprehensive Exam,3,S,Spring 2024,no
CPE 799,Dissertation,24,S,Fall 2025,no
"""
