"""Rule tests. Run with: python3 tests/test_rules.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from phd_check.model import Course, load_csv_text, parse_term
from phd_check.rules import CheckConfig, PASS, FAIL, WARN, evaluate

HEADER = "code,title,credits,grade,term,transfer\n"


def check(csv_body, cfg=None):
    courses, problems = load_csv_text(HEADER + csv_body)
    assert not problems, problems
    return {r.key: r for r in evaluate(courses, cfg or CheckConfig(grad_year=2030))}


def test_code_and_level_parsing():
    c = Course("cs791y", "Topics in Computer Vision", 3, "A", "Fall 2023", False)
    assert (c.dept, c.number, c.suffix) == ("CS", "791", "Y")
    assert c.code == "CS 791Y" and c.level == 700 and c.is_cse
    assert Course("MATH 400", "x", 3, "A", "", False).level == 0
    assert parse_term("Fall 2023") == (2023, 8)
    assert parse_term("2024 spring") == (2024, 1)
    assert parse_term("not a term") is None


def test_grade_thresholds():
    assert Course("CS 677", "t", 3, "B-", "", False).meets_grade("B") is False
    assert Course("CS 677", "t", 3, "B", "", False).meets_grade("B") is True
    assert Course("CS 792", "t", 3, "S", "", False).meets_grade("B") is True
    assert Course("CS 677", "t", 3, "F", "", False).passed is False


def test_dissertation_credits_excluded_from_700_level():
    res = check("CPE 799,Dissertation,24,S,Fall 2028,no\n")
    assert res["dissertation"].status == PASS
    assert res["credits_700"].status == FAIL       # 799 must not count here
    assert res["credits_700"].summary.startswith("0 of 24")


def test_seminar_and_comp_exam_count_toward_700_level():
    res = check("CS 792,Seminar,3,S,Fall 2028,no\n"
                "CPE 795,Comp Exam,3,S,Fall 2028,no\n")
    assert res["credits_700"].summary.startswith("6 of 24")
    assert res["cse_700"].summary.startswith("0 of 9")   # both are excluded there


def test_core_requires_b_or_better_and_honors_waiver():
    res = check("CS 677,Analysis of Algorithms,3,B-,Fall 2028,no\n"
                "CS 646,Principles of Operating Systems,3,A,Fall 2028,no\n")
    assert res["core"].status == FAIL and "CS 677" in res["core"].summary
    waived = check("CS 646,Principles of Operating Systems,3,A,Fall 2028,no\n",
                   CheckConfig(grad_year=2030, core_waived={"CS 677": True}))
    assert waived["core"].status == PASS


def test_breadth_is_strict_on_title():
    good = check("CS 682,Artificial Intelligence,3,A,Fall 2028,no\n"
                 "CS 645,Internet Security,3,B,Fall 2028,no\n"
                 "CS 615,Parallel Computing,3,A,Fall 2028,no\n")
    assert good["breadth"].status == PASS
    # CS 791 is a topics number: an unlisted title earns no breadth credit.
    bad = check("CS 791,Some Unlisted Topic,3,A,Fall 2028,no\n")
    assert bad["breadth"].summary.startswith("0 of 3")
    assert any("not counted" in d for d in bad["breadth"].details)
    # Listed course below a B does not count either.
    low = check("CS 682,Artificial Intelligence,3,C,Fall 2028,no\n")
    assert low["breadth"].summary.startswith("0 of 3")
    assert any("needs B or better" in d for d in low["breadth"].details)


def test_dual_listed_course_counts_for_either_area():
    # CS 655 is listed under both Cybersecurity and Intelligent/Autonomous.
    alone = check("CS 655,Mobile Sensor Networks,3,A,Fall 2028,no\n")
    assert alone["breadth"].summary.startswith("1 of 3")
    assert any("also listed under" in d for d in alone["breadth"].details)
    # A cybersecurity-only course must displace it into the other area, not
    # leave an area stranded.
    both = check("CS 655,Mobile Sensor Networks,3,A,Fall 2028,no\n"
                 "CS 645,Internet Security,3,A,Fall 2028,no\n"
                 "CS 615,Parallel Computing,3,A,Fall 2028,no\n")
    assert both["breadth"].status == PASS
    lines = "\n".join(both["breadth"].details)
    assert "Intelligent and Autonomous Systems: CS 655" in lines
    assert "Cybersecurity and Network Systems: CS 645" in lines


def test_one_course_cannot_cover_two_areas():
    res = check("CS 655,Mobile Sensor Networks,3,A,Fall 2028,no\n"
                "CS 615,Parallel Computing,3,A,Fall 2028,no\n")
    assert res["breadth"].summary.startswith("2 of 3")


def test_caps_fail_when_exceeded():
    res = check("CS 694,Internship,6,S,Fall 2028,no\n"
                "CS 793A,Independent Study,9,A,Fall 2028,no\n")
    assert res["internship_cap"].status == FAIL
    assert res["independent_cap"].status == FAIL


def test_transfer_caps_and_grades():
    res = check("CS 701,Introduction to Interdisciplinary Cybersecurity,21,A,Fall 2024,yes\n"
                "CS 709,Topics in Advanced Computer Science,6,C,Fall 2024,yes\n")
    assert res["transfer"].status == FAIL
    assert "24-credit" in res["transfer"].summary
    assert "700-level" in res["transfer"].summary
    assert "CS 709" in res["transfer"].summary


def test_eight_year_limit_and_transfer_exemption():
    body = ("CS 677,Analysis of Algorithms,3,A,Fall 2015,no\n"
            "CS 646,Principles of Operating Systems,3,A,Fall 2015,yes\n")
    res = check(body, CheckConfig(grad_year=2027, grad_month=8))
    assert res["time_limit"].status == FAIL
    assert "CS 677" in "\n".join(res["time_limit"].details)
    assert "CS 646" not in "\n".join(d for d in res["time_limit"].details
                                     if d.startswith("Expired"))
    no_exempt = check(body, CheckConfig(grad_year=2027, grad_month=8,
                                        transfer_from_completed_ms=False))
    assert len([d for d in no_exempt["time_limit"].details
                if d.startswith("Expired")]) == 2


def test_missing_term_warns_rather_than_fails():
    res = check("CS 677,Analysis of Algorithms,3,A,,no\n")
    assert res["time_limit"].status == WARN


def test_gpa_uses_credit_weighting_and_skips_s_grades():
    res = check("CS 677,Analysis of Algorithms,3,A,Fall 2028,no\n"
                "CS 646,Principles of Operating Systems,3,C,Fall 2028,no\n"
                "CPE 799,Dissertation,24,S,Fall 2028,no\n")
    assert res["gpa"].summary.startswith("3.00 over 6")
    assert res["gpa"].status == PASS


def test_non_cse_credit_share():
    body = "".join("MATH 6%02d,Course %d,3,A,Fall 2028,no\n" % (i, i) for i in range(14))
    res = check(body)
    assert res["cse_coded"].status == FAIL
    assert res["cse_coded"].summary.startswith("0 of 30")


def test_headerless_and_messy_input():
    courses, problems = load_csv_text(
        "CS 677, Analysis of Algorithms, 3, A, Fall 2021, no\n"
        "garbage row\n")
    assert len(courses) == 1 and courses[0].code == "CS 677"
    assert len(problems) == 1 and "garbage" in problems[0].lower()


def test_complete_sample_passes_everything():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, os.pardir, "sample_courses_complete.csv")) as f:
        courses, problems = load_csv_text(f.read())
    assert not problems
    results = evaluate(courses, CheckConfig(grad_year=2026))
    failed = [r.key for r in results if r.status != PASS]
    assert not failed, failed


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failures = 0
    for test in tests:
        try:
            test()
            print("ok    %s" % test.__name__)
        except AssertionError as exc:
            failures += 1
            print("FAIL  %s: %s" % (test.__name__, exc))
    print("\n%d passed, %d failed" % (len(tests) - failures, failures))
    sys.exit(1 if failures else 0)
