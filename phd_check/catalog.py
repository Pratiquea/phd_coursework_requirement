"""Requirement constants transcribed from the CSE Graduate Program Handbook.
Only the Ph.D. in CSE plan is encoded here.
"""

# Section 3.1 credit totals 
TOTAL_CREDITS = 66            # beyond a BS degree
DISSERTATION_CREDITS = 24     # CPE 799
CREDITS_700_LEVEL = 24        # includes CS 792 and CPE 795
CSE_700_LEVEL_MIN = 9         # CS/CPE 700-level, excluding 792 / 795 / 793
SEMINAR_CREDITS = 3           # CS 792
COMP_EXAM_CREDITS = 3         # CPE 795
CREDITS_600_700_EXTRA = 18    # on top of the 24 700-level credits
NON_DISSERTATION_CREDITS = TOTAL_CREDITS - DISSERTATION_CREDITS   # 42
CSE_CODED_MIN = 30            # of the 42 non-dissertation credits
INTERNSHIP_MAX = 3            # CS/CPE 694
INDEPENDENT_STUDY_MAX = 6     # CS/CPE 793[A-Z], two studies

# Section 5.2 transfer credits
TRANSFER_MAX = 24
TRANSFER_700_MAX = 18
TRANSFER_MIN_GRADE = "B"

# Section 3.2 / 3.5
COURSEWORK_YEARS_LIMIT = 8    # transfer credits from a completed MS are exempt
CANDIDACY_MIN_GPA = 3.0

# Special course numbers
DISSERTATION_NUMBERS = {"799"}
SEMINAR_NUMBERS = {"792"}
COMP_EXAM_NUMBERS = {"795"}
INTERNSHIP_NUMBERS = {"694"}
INDEPENDENT_STUDY_NUMBERS = {"793", "693"}
CSE_DEPTS = {"CS", "CPE"}

# Departments the handbook names as acceptable non-CSE credit (section 3.1).
RELEVANT_NON_CSE_DEPTS = {"EBME", "MATH", "IS", "STAT", "EE", "ME"}

# Section 4.1 core requirement (grade B or better)
CORE_COURSES = [
    ("CS", "677", "Analysis of Algorithms"),
    ("CS", "646", "Principles of Operating Systems"),
]

# Section 3.3 breadth requirement (one course per area, B or better)
# Entries are (dept, number, title). Several topics numbers (CS 691, CS 791)
# repeat across areas, so the title is what identifies the course.
BREADTH_AREAS = {
    "Cybersecurity and Network Systems": [
        ("CPE", "600", "Computer Communication Networks"),
        ("CPE", "601", "Computer Network Systems"),
        ("CPE", "611", "Digital Computer Architecture and Design"),
        ("CS", "642", "Cloud Computing"),
        ("CS", "645", "Internet Security"),
        ("CS", "650", "Fundamentals of Integrated Computer Security"),
        ("CS", "653", "Mobile Computing Security and Privacy"),
        ("CS", "654", "Reliability and Security of Computing Systems"),
        # Departmental override: the handbook prints CS 655 only under
        # Intelligent and Autonomous Systems; it counts for either area.
        ("CS", "655", "Mobile Sensor Networks"),
        ("CS", "691", "Game Theory in Network Design and Network Security"),
        ("CS", "691", "Full Stack Web Development"),
        ("CS", "701", "Introduction to Interdisciplinary Cybersecurity"),
        ("CS", "703", "Game Theory for CyberSecurity"),
        ("CS", "704", "Digital Forensics"),
        ("CS", "705", "Cryptography and Blockchain"),
        ("CS", "765", "Complex Networks"),
        ("CS", "791", "High Performance Networking Systems"),
        ("CS", "791", "High Performance Sys. & Networking"),
        ("CS", "791", "Application of Game Theory in CyberSecurity"),
        ("CS", "791", "Hardware-Related Cybersecurity"),
    ],
    "Intelligent and Autonomous Systems": [
        ("CPE", "670", "Autonomous Mobile Robots"),
        ("CPE", "671", "Advanced Robotics"),
        ("CS", "622", "Introduction to Machine Learning"),
        ("CS", "655", "Mobile Sensor Networks"),
        ("CS", "674", "Image Processing and Interpretation"),
        ("CS", "679", "Pattern Recognition"),
        ("CS", "682", "Artificial Intelligence"),
        ("CS", "683", "Artificial Intelligence Programming"),
        ("CS", "684", "Virtual Reality"),
        ("CS", "685", "Computer Vision"),
        ("CS", "691", "Human-Robot Interaction"),
        ("CS", "691", "Aerial Robotics"),
        ("CS", "773C", "Machine Intelligence (Object Recognition)"),
        ("CS", "776", "Evolutionary Computing"),
        ("CS", "777", "Robotics for Humanity"),
        ("CS", "786", "Advanced Computer Vision"),
        ("CS", "790Q", "SEM: Machine Learning (Biometrics)"),
        ("CS", "791Y", "Topics in Computer Vision"),
        ("CS", "791S", "Neural Networks"),
        ("CS", "791Y", "Mathematical Methods for Computer Vision"),
        ("CS", "791X", "Robotics"),
        ("CS", "791", "Robotics For Humanity"),
        ("CS", "791", "Robotic Manipulators"),
        ("CS", "791", "Machine Learning - Applications"),
        ("CS", "791", "Robotics"),
        ("CS", "791", "Advanced Mobile Robotics"),
    ],
    "Data and Software Systems": [
        ("CS", "601", "Fundamentals of Computer Science"),
        ("CS", "615", "Parallel Computing"),
        ("CS", "620", "Human-Computer Interaction"),
        ("CS", "625", "Software Engineering"),
        ("CS", "631", "Introduction to Big Data"),
        ("CS", "633", "Data Intensive Computing"),
        ("CS", "636", "Big Data Systems"),
        ("CS", "646", "Principles of Operating Systems"),
        ("CS", "647", "Computer Systems Administration"),
        ("CS", "656", "Automata and Formal Languages"),
        ("CS", "657", "Database Management Systems"),
        ("CS", "658", "Introduction to Data Mining"),
        ("CS", "660", "Compiler Construction"),
        ("CS", "661", "Statistical Methods in Bioinformatics"),
        ("CS", "666", "Numerical Methods I"),
        ("CS", "667", "Numerical Methods II"),
        ("CS", "677", "Analysis of Algorithms"),
        ("CS", "680", "Computer Graphics"),
        ("CS", "681", "Advanced Computer Game Design"),
        ("CS", "687", "Fundamentals of Deep Learning"),
        ("CS", "691", "Topics on Data Mining"),
        ("CS", "691", "Topics on Convex Optimization and Engineering Applications"),
        ("CS", "691", "Simulation and Performance Evaluation"),
        ("CS", "691M", "Topics in HCI"),
        ("CS", "709", "Topics in Advanced Computer Science"),
        ("CS", "723", "Compilers and Translators"),
        ("CS", "732", "Theory of Parallel and Distributed Processing"),
        ("CS", "763", "Computability and Formal Languages"),
        ("CS", "791", "Advanced Topics in Bioinformatics"),
        ("CS", "791", "Topics on Convex Optimization"),
        ("CS", "791", "Mass Detection in Mammograms"),
        ("CS", "791", "Distributed Computing"),
    ],
}

# Handbook note attached to the breadth result in the report.
BREADTH_NOTE = (
    "The handbook lists these as examples only; check the course catalog for "
    "actual offerings. Independent studies (CS 693/793) can satisfy a breadth "
    "area with written justification plus advisor and grad-director approval."
)


# Board layout. The handbook splits the Ph.D. requirements into the 66-credit
# count of section 3.1 and everything else, so the GUI shows one panel per
# half. `headline` is the rule that summarizes a whole panel, `keys` are the
# sub-requirements drawn inside it, in reading order.
REQUIREMENT_GROUPS = [
    {
        "key": "credits",
        "title": "66 credits beyond a B.S.",
        "subtitle": "Handbook section 3.1",
        "headline": "total_credits",
        "keys": ["credits_700", "credits_600_700", "dissertation", "cse_coded",
                 "cse_700", "seminar", "comp_exam"],
    },
    {
        "key": "additional",
        "title": "Additional requirements",
        "subtitle": "Handbook sections 3.2, 3.3, 3.5, 4.1-4.3, 5.2",
        "headline": None,
        "keys": ["core", "breadth", "gpa", "time_limit", "transfer",
                 "internship_cap", "independent_cap"],
    },
]
