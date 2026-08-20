# Ph.D. Course Requirement Checker (CSE, University of Nevada, Reno)

Checks a student's course list against the Ph.D. in Computer Science and
Engineering requirements in the CSE Graduate Program Handbook, and shows the
result as a requirement board

## Run

```bash
pip3 install --user PyQt6          # already installed on this machine
python3 check_requirements.py                        # GUI
python3 check_requirements.py sample_courses.csv     # GUI, preloaded
python3 check_requirements.py --cli sample_courses.csv --grad-year 2027
python3 check_requirements.py --legacy               # old tree GUI
python3 tests/test_rules.py                          # 14 rule tests
```

CLI exit code is 0 when every requirement is met, 1 otherwise.

## Input format

CSV with a header row:

```csv
code,title,credits,grade,term,transfer
CS 677,Analysis of Algorithms,3,A,Fall 2021,no
CPE 799,Dissertation,24,S,Fall 2025,no
```

- `code` - `CS 677`, `CPE 795`, `CS 791Y`; spacing and case are flexible.
- `title` - needed for the breadth check, which matches on title.
- `grade` - letter grades, or `S`/`P` for satisfactory work.
- `term` - `Fall 2023`, `2023 Fall`, `2023-08`, or `2023`. Blank is allowed;
  the 8-year rule then reports a warning instead of a verdict.
- `transfer` - `yes`/`no`.

Common header spellings (`Course`, `Credit Hours`, `Semester`, ...) are mapped
automatically. A header row can be omitted if the columns are in the order
above. The GUI also takes a pasted list through **Paste courses**.

## Requirements checked

| # | Requirement | Handbook |
|---|---|---|
| 1 | 66 total credits beyond the B.S. | 3.1 |
| 2 | 24 dissertation credits (CPE 799) | 3.1 |
| 3 | 24 credits of 700-level courses | 3.1 |
| 4 | 9 credits of CSE 700-level, excluding CS 792 / CPE 795 / CS 793 | 3.1 |
| 5 | 3 credits of Graduate Seminar (CS 792) | 3.1, 4.4 |
| 6 | 3 credits of Comprehensive Exam (CPE 795) | 3.1, 3.5 |
| 7 | 18 further credits of 600/700-level courses | 3.1 |
| 8 | 30 of the 42 non-dissertation credits with CS/CPE codes | 3.1 |
| 9 | Core: CS 677 and CS 646, grade B or better | 4.1 |
| 10 | Breadth: one course from each of the three areas, B or better | 3.3 |
| 11 | At most 3 internship credits (CS/CPE 694) | 3.1, 4.3 |
| 12 | At most 6 independent-study credits (CS/CPE 793) | 4.2 |
| 13 | Transfer credits within 24 total / 18 at the 700 level, B or better | 3.1, 5.2 |
| 14 | All coursework within 8 years of the degree | 3.2 |
| 15 | Graduate GPA of 3.0 or better | 3.5 |

Credit accounting note: the handbook's 66 credits split as 42 coursework plus
24 dissertation, and 24 + 18 = 42, so CS 792 and CPE 795 are counted inside the
24 700-level credits while CPE 799 is not.
