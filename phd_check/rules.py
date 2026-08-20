"""Ph.D. requirement evaluation.

Each rule takes the parsed transcript plus a CheckConfig and returns a Result.
Nothing here touches the GUI, so the same rules back the CLI report.
"""

from typing import Dict, List, Optional, Tuple

from . import catalog
from .model import Course, normalize_title

PASS = "pass"
FAIL = "fail"
WARN = "warn"


class Result(object):
    """One requirement's verdict, plus the evidence behind it."""

    def __init__(self, key, title, status, summary, details=None, courses=None,
                 reference="", note="", have=None, need=None, unit="cr",
                 cap=False):
        self.key = key
        self.title = title
        self.status = status
        self.summary = summary
        self.details = details or []
        self.courses = courses or []
        self.reference = reference
        self.note = note
        # have/need are the raw counts behind `summary`, so a view can draw a
        # progress bar without parsing that string. Both None means the rule
        # has no meaningful "part of the way there" state.
        self.have = have
        self.need = need
        self.unit = unit
        # True when `need` is a ceiling to stay under, not a target to reach.
        self.cap = cap

    @property
    def fraction(self):
        """Progress in 0..1, or None when the rule is pass/fail only."""
        if self.have is None or not self.need:
            return None
        return max(0.0, min(1.0, float(self.have) / float(self.need)))

    @property
    def ok(self) -> bool:
        return self.status == PASS

    def __repr__(self):
        return "<Result %s %s>" % (self.key, self.status)


class CheckConfig(object):
    """Student-specific inputs the transcript alone cannot supply."""

    def __init__(self, grad_year=None, grad_month=8, core_waived=None,
                 transfer_from_completed_ms=True):
        self.grad_year = grad_year
        self.grad_month = grad_month
        # Section 4.1 lets a core course be satisfied at undergraduate level.
        self.core_waived = core_waived or {}
        # Section 3.2 exempts credits from a completed master's from the 8-year limit.
        self.transfer_from_completed_ms = transfer_from_completed_ms


def _credits(courses) -> float:
    return sum(c.credits for c in courses)


def _fmt(value: float) -> str:
    return ("%.1f" % value).rstrip("0").rstrip(".")


def _line(course: Course, extra: str = "") -> str:
    bits = "%s - %s (%s cr, %s" % (
        course.code, course.title or "(no title)", _fmt(course.credits),
        course.grade or "no grade")
    if course.raw_term:
        bits += ", " + course.raw_term
    if course.transfer:
        bits += ", transfer"
    return bits + ")" + (" " + extra if extra else "")


def _status(actual: float, needed: float) -> str:
    return PASS if actual + 1e-9 >= needed else FAIL


class Transcript(object):

    def __init__(self, courses: List[Course]):
        self.courses = [c for c in courses]
        self.counted = [c for c in courses if c.passed]
        self.failed = [c for c in courses if not c.passed]
        self.dissertation = self._pick(catalog.DISSERTATION_NUMBERS)
        self.seminar = self._pick(catalog.SEMINAR_NUMBERS)
        self.comp_exam = self._pick(catalog.COMP_EXAM_NUMBERS)
        self.internship = self._pick(catalog.INTERNSHIP_NUMBERS)
        self.independent = self._pick(catalog.INDEPENDENT_STUDY_NUMBERS)
        self.coursework = [c for c in self.counted if c not in self.dissertation]
        self.level_700 = [c for c in self.coursework if c.level == 700]
        self.level_600 = [c for c in self.coursework if c.level == 600]
        self.below_600 = [c for c in self.coursework if c.level == 0]
        self.transfers = [c for c in self.counted if c.transfer]

    def _pick(self, numbers):
        return [c for c in self.counted if c.is_cse and c.number in numbers]


def rule_total_credits(t: Transcript, cfg: CheckConfig) -> Result:
    total = _credits(t.counted)
    need = catalog.TOTAL_CREDITS
    details = ["Coursework: %s cr" % _fmt(_credits(t.coursework)),
               "Dissertation (CPE 799): %s cr" % _fmt(_credits(t.dissertation))]
    if t.below_600:
        details.append("Not counted, below 600 level: " +
                       ", ".join(c.code for c in t.below_600))
    if t.failed:
        details.append("Not counted, no passing grade: " +
                       ", ".join(c.code for c in t.failed))
    return Result(
        "total_credits", "66 total credits beyond the B.S.",
        _status(total, need), "%s of %d credits" % (_fmt(total), need),
        details, reference="3.1", have=total, need=need)


def rule_dissertation(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.dissertation)
    return Result(
        "dissertation", "24 dissertation credits (CPE 799)",
        _status(got, catalog.DISSERTATION_CREDITS),
        "%s of %d credits" % (_fmt(got), catalog.DISSERTATION_CREDITS),
        [_line(c) for c in t.dissertation], reference="3.1",
        have=got, need=catalog.DISSERTATION_CREDITS)


def rule_700_level(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.level_700)
    need = catalog.CREDITS_700_LEVEL
    details = [_line(c) for c in t.level_700]
    details.append("CS 792 and CPE 795 count toward these 24 credits; "
                   "CPE 799 dissertation credits do not.")
    return Result(
        "credits_700", "24 credits of 700-level courses",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        details, reference="3.1", have=got, need=need)


def rule_cse_700(t: Transcript, cfg: CheckConfig) -> Result:
    excluded = (catalog.SEMINAR_NUMBERS | catalog.COMP_EXAM_NUMBERS |
                catalog.INDEPENDENT_STUDY_NUMBERS)
    eligible = [c for c in t.level_700 if c.is_cse and c.number not in excluded]
    got = _credits(eligible)
    need = catalog.CSE_700_LEVEL_MIN
    return Result(
        "cse_700", "9 credits of CSE 700-level courses",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        [_line(c) for c in eligible] +
        ["Excludes CS 792, CPE 795 and CS/CPE 793."], reference="3.1",
        have=got, need=need)


def rule_seminar(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.seminar)
    need = catalog.SEMINAR_CREDITS
    return Result(
        "seminar", "3 credits of Graduate Seminar (CS 792)",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        [_line(c) for c in t.seminar] or ["No CS 792 credits on the transcript."],
        reference="3.1, 4.4", have=got, need=need,
        note="Ph.D. students need 36 attendance tokens for the 3 credits.")


def rule_comp_exam(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.comp_exam)
    need = catalog.COMP_EXAM_CREDITS
    details = [_line(c) for c in t.comp_exam] or ["No CPE 795 credits on the transcript."]
    coursework_before = _credits([c for c in t.coursework
                                  if c.number not in catalog.COMP_EXAM_NUMBERS])
    if got < need and coursework_before >= 24:
        details.append("24+ graduate coursework credits are done, so the exam "
                       "is due (section 3.5).")
    return Result(
        "comp_exam", "3 credits of Comprehensive Exam (CPE 795)",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        details, reference="3.1, 3.5", have=got, need=need)


def rule_600_700_extra(t: Transcript, cfg: CheckConfig) -> Result:
    """The 18 credits of 600/700-level work on top of the 24 at the 700 level."""
    total_600_700 = _credits(t.level_700) + _credits(t.level_600)
    applied_700 = min(_credits(t.level_700), catalog.CREDITS_700_LEVEL)
    got = total_600_700 - applied_700
    need = catalog.CREDITS_600_700_EXTRA
    return Result(
        "credits_600_700", "18 further credits of 600/700-level courses",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        ["600/700-level coursework total: %s cr" % _fmt(total_600_700),
         "Of that, %s cr are applied to the 700-level requirement." % _fmt(applied_700)] +
        [_line(c) for c in t.level_600],
        reference="3.1", have=got, need=need)


def rule_cse_coded(t: Transcript, cfg: CheckConfig) -> Result:
    cse = [c for c in t.coursework if c.is_cse]
    other = [c for c in t.coursework if not c.is_cse]
    got = _credits(cse)
    need = catalog.CSE_CODED_MIN
    details = ["Non-CSE coursework: " +
               (", ".join("%s (%s cr)" % (c.code, _fmt(c.credits)) for c in other)
                or "none")]
    unusual = [c for c in other if c.dept not in catalog.RELEVANT_NON_CSE_DEPTS]
    if unusual:
        details.append("Check relevance to CSE or the dissertation: " +
                       ", ".join(c.code for c in unusual))
    return Result(
        "cse_coded", "30 of the 42 non-dissertation credits with CS/CPE codes",
        _status(got, need), "%s of %d credits" % (_fmt(got), need),
        details, reference="3.1", have=got, need=need)


def rule_internship_cap(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.internship)
    cap = catalog.INTERNSHIP_MAX
    return Result(
        "internship_cap", "At most 3 internship credits (CS/CPE 694)",
        PASS if got <= cap + 1e-9 else FAIL,
        "%s of %d credits used" % (_fmt(got), cap),
        [_line(c) for c in t.internship], reference="3.1, 4.3",
        have=got, need=cap, cap=True)


def rule_independent_cap(t: Transcript, cfg: CheckConfig) -> Result:
    got = _credits(t.independent)
    cap = catalog.INDEPENDENT_STUDY_MAX
    return Result(
        "independent_cap", "At most 6 independent-study credits (CS/CPE 793)",
        PASS if got <= cap + 1e-9 else FAIL,
        "%s of %d credits used" % (_fmt(got), cap),
        [_line(c) for c in t.independent], reference="4.2",
        have=got, need=cap, cap=True)


def rule_core(t: Transcript, cfg: CheckConfig) -> Result:
    details, missing = [], []
    for dept, number, title in catalog.CORE_COURSES:
        key = "%s %s" % (dept, number)
        taken = [c for c in t.courses if c.dept == dept and c.number == number]
        best = None
        for c in taken:
            if c.meets_grade("B") and (best is None or c.credits > best.credits):
                best = c
        if cfg.core_waived.get(key):
            details.append("%s - %s: waived, taken at undergraduate level" % (key, title))
        elif best is not None:
            details.append("%s - %s: %s" % (key, title, _line(best)))
        elif taken:
            details.append("%s - %s: taken but graded %s, needs B or better"
                           % (key, title, ", ".join(c.grade or "?" for c in taken)))
            missing.append(key)
        else:
            details.append("%s - %s: MISSING" % (key, title))
            missing.append(key)
    return Result(
        "core", "Core courses CS 677 and CS 646 with a B or better",
        PASS if not missing else FAIL,
        "satisfied" if not missing else "missing " + ", ".join(missing),
        details, reference="4.1",
        have=len(catalog.CORE_COURSES) - len(missing),
        need=len(catalog.CORE_COURSES), unit="courses")


def _breadth_index():
    """Index the breadth catalog."""
    by_full, by_code = {}, {}
    for area, entries in catalog.BREADTH_AREAS.items():
        for dept, number, title in entries:
            base, suffix = number[:3], number[3:]
            key = (dept, base, suffix.upper(), normalize_title(title))
            areas = by_full.setdefault(key, [])
            if area not in areas:
                areas.append(area)
            by_code.setdefault((dept, base), [])
            if title not in [t for _, t in by_code[(dept, base)]]:
                by_code[(dept, base)].append((area, title))
    return by_full, by_code


def _match_areas(areas, candidates):
    """Assign at most one course per area, covering as many areas as possible."""
    # A course listed under several areas must not be double counted, and a
    # greedy pass can strand an area whose only candidate was already spent, so
    # this is an augmenting-path matching over (area, course) pairs.
    assigned = {}
    for area in areas:
        seen = set()

        def augment(target):
            for course in candidates.get(target, []):
                if course in seen:
                    continue
                seen.add(course)
                holder = next((a for a, c in assigned.items() if c is course), None)
                if holder is None or augment(holder):
                    assigned[target] = course
                    return True
            return False

        augment(area)
    return assigned


def rule_breadth(t: Transcript, cfg: CheckConfig) -> Result:
    by_full, by_code = _breadth_index()
    areas = list(catalog.BREADTH_AREAS)
    candidates = dict((area, []) for area in areas)
    course_areas = {}
    near_miss = []
    for c in t.courses:
        matched = (by_full.get((c.dept, c.number, c.suffix, c.title_key)) or
                   by_full.get((c.dept, c.number, "", c.title_key)))
        if not matched:
            if (c.dept, c.number) in by_code and c.level in (600, 700):
                listed = "; ".join(ttl for _, ttl in by_code[(c.dept, c.number)])
                near_miss.append("%s \"%s\" is not counted: the handbook lists "
                                 "%s under %s" %
                                 (c.code, c.title, c.dept + " " + c.number, listed))
            continue
        if not c.meets_grade("B"):
            near_miss.append("%s \"%s\" fits %s but is graded %s, needs B or better"
                             % (c.code, c.title, " / ".join(matched), c.grade or "?"))
            continue
        course_areas[c] = matched
        for area in matched:
            candidates[area].append(c)

    filled = _match_areas(areas, candidates)
    details = []
    for area in areas:
        c = filled.get(area)
        if c is None:
            details.append("[ ] %s: no matching course" % area)
            continue
        extra = ""
        others = [a for a in course_areas[c] if a != area]
        if others:
            extra = "[also listed under %s]" % ", ".join(others)
        details.append("[x] %s: %s" % (area, _line(c, extra)))
    unused = [c for c in course_areas if c not in filled.values()]
    if unused:
        details.append("Also eligible but not needed: " +
                       ", ".join(sorted(c.code for c in unused)))
    details.extend(near_miss)
    done = len(filled)
    return Result(
        "breadth", "Breadth: one course from each of the three areas (B or better)",
        PASS if done == len(areas) else FAIL,
        "%d of %d areas covered" % (done, len(areas)),
        details, reference="3.3", note=catalog.BREADTH_NOTE,
        have=done, need=len(areas), unit="areas")


def rule_transfer(t: Transcript, cfg: CheckConfig) -> Result:
    total = _credits(t.transfers)
    at_700 = _credits([c for c in t.transfers if c.level == 700])
    low_grade = [c for c in t.transfers if not c.meets_grade("B")]
    problems = []
    if total > catalog.TRANSFER_MAX + 1e-9:
        problems.append("over the %d-credit transfer cap" % catalog.TRANSFER_MAX)
    if at_700 > catalog.TRANSFER_700_MAX + 1e-9:
        problems.append("over the %d-credit cap on 700-level transfer credits"
                        % catalog.TRANSFER_700_MAX)
    if low_grade:
        problems.append("graded below B: " + ", ".join(c.code for c in low_grade))
    details = [_line(c) for c in t.transfers]
    details.append("Transferred: %s of %d cr, %s of %d cr at the 700 level."
                   % (_fmt(total), catalog.TRANSFER_MAX, _fmt(at_700),
                      catalog.TRANSFER_700_MAX))
    return Result(
        "transfer", "Transfer credits within the 24 / 18 caps, B or better",
        PASS if not problems else FAIL,
        "no transfer credits" if not t.transfers else
        ("within limits" if not problems else "; ".join(problems)),
        details, reference="3.1, 5.2",
        have=total, need=catalog.TRANSFER_MAX, cap=True)


def rule_time_limit(t: Transcript, cfg: CheckConfig) -> Result:
    if cfg.grad_year is None:
        return Result("time_limit", "All coursework within 8 years of the degree",
                      WARN, "set a graduation term to check this",
                      reference="3.2")
    cutoff = (cfg.grad_year - catalog.COURSEWORK_YEARS_LIMIT, cfg.grad_month)
    expired, undated = [], []
    for c in t.coursework:
        if c.transfer and cfg.transfer_from_completed_ms:
            continue
        if c.term is None:
            undated.append(c)
        elif c.term < cutoff:
            expired.append(c)
    details = ["Cutoff: coursework must be from %d-%02d onward."
               % (cutoff[0], cutoff[1])]
    details += ["Expired: " + _line(c) for c in expired]
    if undated:
        details.append("No term given, not checked: " +
                       ", ".join(c.code for c in undated))
    if cfg.transfer_from_completed_ms and t.transfers:
        details.append("Transfer credits treated as coming from a completed "
                       "master's, so they are exempt.")
    status = FAIL if expired else (WARN if undated else PASS)
    return Result(
        "time_limit", "All coursework within 8 years of the degree",
        status,
        "%d expired course(s)" % len(expired) if expired else
        ("%d course(s) without a term" % len(undated) if undated else "all current"),
        details, reference="3.2")


def rule_gpa(t: Transcript, cfg: CheckConfig) -> Result:
    graded = [c for c in t.courses if c.grade_points is not None and c.credits > 0]
    if not graded:
        return Result("gpa", "Graduate GPA of 3.0 or better", WARN,
                      "no letter-graded courses to average", reference="3.5")
    points = sum(c.grade_points * c.credits for c in graded)
    hours = sum(c.credits for c in graded)
    gpa = points / hours
    return Result(
        "gpa", "Graduate GPA of 3.0 or better",
        PASS if gpa >= catalog.CANDIDACY_MIN_GPA else FAIL,
        "%.2f over %s graded credits" % (gpa, _fmt(hours)),
        ["Required for admission to candidacy."], reference="3.5")


RULES = [
    rule_total_credits,
    rule_dissertation,
    rule_700_level,
    rule_cse_700,
    rule_seminar,
    rule_comp_exam,
    rule_600_700_extra,
    rule_cse_coded,
    rule_core,
    rule_breadth,
    rule_internship_cap,
    rule_independent_cap,
    rule_transfer,
    rule_time_limit,
    rule_gpa,
]


def evaluate(courses: List[Course], cfg: Optional[CheckConfig] = None) -> List[Result]:
    cfg = cfg or CheckConfig()
    transcript = Transcript(courses)
    return [rule(transcript, cfg) for rule in RULES]
