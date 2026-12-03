"""Deterministic synthetic data generator for CourseFlow.

Usage (from the repository root):
    python -m server.seed --scale small  --out data/courseflow.db
    python -m server.seed --scale medium --out data/bench_medium_indexed.db
    python -m server.seed --scale large  --out data/bench_large_indexed.db --no-index

The generator writes a referentially consistent database: every enrollment
points at a real offering, every offering has a real instructor, and
offerings.enrolled_count is reconciled from the enrollment ledger at the end.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "database"
DATA_DIR = ROOT / "data"

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------

DEPARTMENTS = [
    (1, "CS", "Computer Science", "School of Computing", "Dr. Helen Park"),
    (2, "DS", "Data Science", "School of Computing", "Dr. Marcus Bell"),
    (3, "MATH", "Mathematics", "School of Science", "Dr. Aiko Tanaka"),
    (4, "STAT", "Statistics", "School of Science", "Dr. Samuel Reed"),
    (5, "PHYS", "Physics", "School of Science", "Dr. Nia Osei"),
    (6, "ECON", "Economics", "School of Social Sciences", "Dr. Luis Ferreira"),
    (7, "ENGL", "English & Writing", "School of Humanities", "Dr. Ruth Ellison"),
    (8, "BUSN", "Business Administration", "School of Management", "Dr. Grace Lam"),
]

# (code, title, department, credits, level, description, prerequisites)
COURSES = [
    ("CS 1010", "Programming Foundations", "CS", 4, 1000,
     "Problem decomposition, control flow, functions, and data structures using a modern teaching language.", []),
    ("CS 2140", "Data Structures", "CS", 4, 2000,
     "Arrays, lists, trees, hash tables, graphs, and the complexity analysis of their core operations.", ["CS 1010"]),
    ("CS 2210", "Computer Organization", "CS", 4, 2000,
     "Instruction sets, assembly, memory hierarchy, and the hardware/software interface.", ["CS 1010"]),
    ("CS 2310", "Discrete Structures", "CS", 3, 2000,
     "Logic, sets, relations, combinatorics, and graph theory for computing.", ["CS 1010", "MATH 1510"]),
    ("CS 3140", "Database Systems", "CS", 4, 3000,
     "Relational modelling, SQL, transactions, indexing, query planning, and application data access.", ["CS 2140"]),
    ("CS 3410", "Operating Systems", "CS", 4, 3000,
     "Processes, scheduling, virtual memory, concurrency, file systems, and systems programming.", ["CS 2140", "CS 2210"]),
    ("CS 3510", "Algorithm Design", "CS", 4, 3000,
     "Divide and conquer, dynamic programming, greedy methods, network flow, and NP-completeness.", ["CS 2140", "CS 2310"]),
    ("CS 4120", "Computer Graphics", "CS", 4, 4000,
     "Rasterisation, transforms, shading, ray tracing, and real-time rendering pipelines.", ["CS 2140"]),
    ("CS 4210", "Distributed Systems", "CS", 4, 4000,
     "Replication, consensus, fault tolerance, consistency models, and distributed application design.", ["CS 3410"]),
    ("CS 4310", "Software Engineering", "CS", 4, 4000,
     "Requirements, architecture, testing, version control, and delivery of maintainable software.", ["CS 3140"]),
    ("CS 4410", "Computer Networks", "CS", 4, 4000,
     "Layered protocols, routing, congestion control, and the design of reliable networked services.", ["CS 3410"]),
    ("CS 4510", "Artificial Intelligence", "CS", 4, 4000,
     "Search, probabilistic reasoning, planning, and an introduction to learning agents.", ["CS 2140", "STAT 2010"]),
    ("CS 4610", "Cybersecurity", "CS", 4, 4000,
     "Threat modelling, authentication, memory safety, web security, and defensive engineering.", ["CS 3410"]),
    ("DS 2010", "Data Wrangling", "DS", 3, 2000,
     "Acquiring, cleaning, reshaping, and validating tabular and semi-structured data at scale.", ["CS 1010"]),
    ("DS 3010", "Applied Machine Learning", "DS", 3, 3000,
     "Supervised and unsupervised learning with rigorous evaluation and responsible deployment.", ["DS 2010", "STAT 2010"]),
    ("DS 3110", "Data Visualisation", "DS", 3, 3000,
     "Perception, encoding, interaction, and reproducible visual communication of quantitative evidence.", ["DS 2010"]),
    ("DS 3210", "Big Data Systems", "DS", 4, 3000,
     "Distributed storage, batch and stream processing, partitioning, and query execution engines.", ["CS 2140", "DS 2010"]),
    ("DS 4010", "Natural Language Processing", "DS", 3, 4000,
     "Tokenisation, embeddings, sequence models, evaluation, and modern language pipelines.", ["DS 3010"]),
    ("DS 4210", "Deep Learning", "DS", 3, 4000,
     "Neural architectures, optimisation, regularisation, and reproducible model training.", ["DS 3010", "MATH 2410"]),
    ("MATH 1510", "Calculus I", "MATH", 4, 1000,
     "Limits, derivatives, integrals, and the mathematical modelling of continuous change.", []),
    ("MATH 1520", "Calculus II", "MATH", 4, 1000,
     "Techniques of integration, sequences, series, and introductory differential equations.", ["MATH 1510"]),
    ("MATH 2410", "Linear Algebra", "MATH", 3, 2000,
     "Vector spaces, matrices, eigenvalues, and applications to data and physical systems.", ["MATH 1510"]),
    ("MATH 2510", "Discrete Mathematics", "MATH", 3, 2000,
     "Proof, induction, counting, number theory, and discrete structures.", ["MATH 1510"]),
    ("MATH 3010", "Probability", "MATH", 3, 3000,
     "Random variables, distributions, conditioning, limit theorems, and stochastic models.", ["MATH 1520"]),
    ("MATH 3410", "Differential Equations", "MATH", 3, 3000,
     "First-order and linear systems, stability, and applications in the natural sciences.", ["MATH 1520"]),
    ("STAT 2010", "Statistical Thinking", "STAT", 3, 2000,
     "Study design, exploratory analysis, uncertainty, and evidence-based reasoning.", ["MATH 1510"]),
    ("STAT 3200", "Experimental Design", "STAT", 3, 3000,
     "Randomisation, blocking, factorial designs, power, and the analysis of experiments.", ["STAT 2010"]),
    ("STAT 3310", "Regression Models", "STAT", 3, 3000,
     "Linear and generalised linear models, diagnostics, and principled model selection.", ["STAT 2010", "MATH 2410"]),
    ("STAT 3410", "Bayesian Statistics", "STAT", 3, 3000,
     "Priors, likelihoods, posterior computation, hierarchical models, and decision analysis.", ["STAT 2010", "MATH 3010"]),
    ("PHYS 1210", "Mechanics", "PHYS", 4, 1000,
     "Newtonian dynamics, energy, momentum, rotation, and oscillations with laboratory work.", ["MATH 1510"]),
    ("PHYS 2100", "Modern Physics", "PHYS", 4, 2000,
     "Special relativity, quantum phenomena, atomic structure, and the limits of classical physics.", ["PHYS 1210"]),
    ("PHYS 2210", "Electricity & Magnetism", "PHYS", 4, 2000,
     "Electrostatics, circuits, magnetic fields, and Maxwell's equations.", ["PHYS 1210", "MATH 1520"]),
    ("PHYS 3110", "Computational Physics", "PHYS", 3, 3000,
     "Numerical simulation, Monte Carlo methods, and data-driven modelling of physical systems.", ["PHYS 2210", "CS 1010"]),
    ("ECON 1010", "Principles of Economics", "ECON", 3, 1000,
     "Markets, incentives, macroeconomic policy, and the economic way of thinking.", []),
    ("ECON 3100", "Behavioural Economics", "ECON", 3, 3000,
     "Bounded rationality, prospect theory, nudges, and experimental evidence on choice.", ["ECON 1010"]),
    ("ECON 3210", "Econometrics", "ECON", 3, 3000,
     "Causal inference with observational data, regression, instrumental variables, and panel methods.", ["ECON 1010", "STAT 2010"]),
    ("ECON 3310", "Public Economics", "ECON", 3, 3000,
     "Taxation, public goods, externalities, and the design of social insurance.", ["ECON 1010"]),
    ("ENGL 1110", "Academic Writing", "ENGL", 3, 1000,
     "Argument, evidence, revision, and the conventions of scholarly writing.", []),
    ("ENGL 2210", "Technical Writing", "ENGL", 3, 2000,
     "Documentation, specifications, usability, and clear communication for technical audiences.", ["ENGL 1110"]),
    ("ENGL 2310", "Literature & Society", "ENGL", 3, 2000,
     "Close reading of literary texts in their historical and social contexts.", ["ENGL 1110"]),
    ("ENGL 3110", "Science Communication", "ENGL", 3, 3000,
     "Translating research for public audiences through writing, visualisation, and storytelling.", ["ENGL 2210"]),
    ("BUSN 2010", "Principles of Management", "BUSN", 3, 2000,
     "Organisational behaviour, strategy, operations, and responsible leadership.", []),
    ("BUSN 2110", "Financial Accounting", "BUSN", 3, 2000,
     "Recording, reporting, and interpreting the financial position of an organisation.", []),
    ("BUSN 3210", "Operations Management", "BUSN", 3, 3000,
     "Capacity, queues, inventory, quality, and process improvement in service and manufacturing systems.", ["BUSN 2010", "STAT 2010"]),
    ("BUSN 3310", "Marketing Analytics", "BUSN", 3, 3000,
     "Customer measurement, experimentation, attribution, and data-informed marketing decisions.", ["BUSN 2010", "STAT 2010"]),
    ("BUSN 3410", "Business Ethics", "BUSN", 3, 3000,
     "Stakeholder obligations, governance, and ethical decision-making under uncertainty.", ["BUSN 2010"]),
]

COURSE_BY_CODE = {row[0]: row for row in COURSES}
COURSE_CODE_BY_ID = {i + 1: row[0] for i, row in enumerate(COURSES)}

# Fixed Spring 2027 sections used by the showcase student and the UI walkthrough.
FIXED_SECTIONS = [
    # course, section, days, start, end, building, room, capacity, instructor, fill
    ("CS 3140", 1, (2, 4), 570, 645, "Kepler Hall", "204", 42, "a.okafor", 36),
    ("CS 3410", 2, (1, 3, 5), 660, 710, "Turing Building", "110", 48, "d.novak", 42),
    ("DS 3010", 1, (2, 4), 840, 915, "Innovation Center", "310", 36, "p.raman", 28),
    ("ENGL 2210", 3, (1, 3), 930, 1005, "Alder Library", "012", 30, "c.whitfield", 24),
    ("CS 4120", 2, (1, 3, 5), 780, 830, "Turing Building", "210", 24, "o.haddad", 24),
    ("CS 4210", 1, (2, 4), 660, 735, "Kepler Hall", "301", 40, "d.novak", 35),
    ("STAT 3200", 1, (2, 4), 660, 735, "Science Hall", "118", 40, "s.reed", 27),
    ("ECON 3100", 1, (1, 3), 540, 615, "Wexford Hall", "220", 45, "l.ferreira", 31),
    ("PHYS 2100", 1, (2, 4), 960, 1035, "Faraday Labs", "101", 45, "n.osei", 33),
    ("DS 4010", 1, (1, 3), 780, 855, "Innovation Center", "208", 32, "p.raman", 29),
    ("CS 4310", 1, (2, 4), 930, 1005, "Kepler Hall", "410", 38, "a.okafor", 34),
    ("BUSN 3210", 1, (1, 3), 600, 675, "Wexford Hall", "105", 50, "g.lam", 40),
    ("MATH 2410", 1, (1, 3, 5), 480, 530, "Science Hall", "201", 60, "a.tanaka", 48),
    ("ENGL 3110", 1, (2, 4), 480, 555, "Alder Library", "140", 26, "r.ellison", 21),
    ("PHYS 3110", 1, (1, 3), 840, 915, "Faraday Labs", "203", 28, "n.osei", 22),
    ("CS 4510", 1, (1, 3, 5), 840, 890, "Turing Building", "305", 44, "m.bell", 39),
    ("DS 4210", 1, (2, 4), 750, 825, "Innovation Center", "402", 30, "m.bell", 30),
    ("CS 3510", 1, (2, 4), 570, 645, "Kepler Hall", "120", 46, "h.park", 40),
    ("CS 2310", 1, (1, 3), 690, 765, "Kepler Hall", "118", 55, "h.park", 46),
    ("MATH 3010", 1, (2, 4), 540, 615, "Science Hall", "305", 40, "a.tanaka", 35),
]

FIRST_NAMES = [
    "Maya", "Amara", "Daniel", "Priya", "Clara", "Omar", "Sofia", "Ethan", "Hana", "Mateo",
    "Aisha", "Lucas", "Ines", "Yuki", "Noah", "Zoe", "Kwame", "Elena", "Ravi", "Grace",
    "Tomas", "Leila", "Jonas", "Mina", "Felix", "Nadia", "Ibrahim", "Alice", "Diego", "Sana",
    "Hugo", "Freya", "Arjun", "Camila", "Ben", "Mei", "Oscar", "Lina", "Samir", "Ivy",
    "Theo", "Anika", "Marco", "Ruth", "Kai", "Selma", "Nico", "Ada", "Rafael", "June",
]
LAST_NAMES = [
    "Chen", "Okafor", "Novak", "Raman", "Whitfield", "Haddad", "Alvarez", "Kim", "Sato", "Silva",
    "Mensah", "Rossi", "Nguyen", "Park", "Patel", "Ivanova", "Osei", "Ferreira", "Lam", "Tanaka",
    "Bell", "Reed", "Ellison", "Hughes", "Moreau", "Khan", "Andersen", "Costa", "Dubois", "Wang",
    "Meyer", "Bianchi", "Singh", "Lopez", "Brown", "Zhang", "Nilsson", "Cohen", "Ahmed", "Torres",
    "Walsh", "Kovacs", "Santos", "Bauer", "Yamamoto", "Diallo", "Petrov", "Murphy", "Reyes", "Fischer",
]

BUILDINGS = [
    ("Kepler Hall", ["101", "118", "120", "204", "210", "301", "305", "410"]),
    ("Turing Building", ["105", "110", "205", "210", "305"]),
    ("Innovation Center", ["102", "208", "310", "402"]),
    ("Science Hall", ["118", "201", "305"]),
    ("Alder Library", ["012", "140", "210"]),
    ("Wexford Hall", ["105", "220", "310"]),
    ("Faraday Labs", ["101", "203"]),
    ("Rowan Studio", ["004", "110"]),
]

SLOTS = {
    3: [(480, 530), (540, 590), (600, 650), (660, 710), (720, 770), (780, 830), (840, 890), (900, 950), (960, 1010)],
    2: [(480, 555), (570, 645), (660, 735), (750, 825), (840, 915), (930, 1005), (1020, 1095)],
}
DAY_PATTERNS = [(1, 3, 5), (2, 4), (1, 3), (2, 4, 5), (1, 2, 3, 4, 5)]

TERM_DEFS = {
    "2025-FA": ("Fall 2025", "2025-09-02", "2025-12-19", "2025-04-07", "2025-08-22", "completed"),
    "2026-SP": ("Spring 2026", "2026-01-12", "2026-05-08", "2025-11-03", "2025-12-19", "completed"),
    "2026-FA": ("Fall 2026", "2026-09-08", "2026-12-18", "2026-04-06", "2026-08-21", "active"),
    "2027-SP": ("Spring 2027", "2027-01-11", "2027-05-07", "2026-11-16", "2026-12-11", "registration"),
}

SCALES = {
    "small": dict(students=600, instructors=60, terms=4, offerings=180, audit=800),
    "medium": dict(students=3000, instructors=180, terms=8, offerings=1000, audit=12000),
    "large": dict(students=12000, instructors=500, terms=12, offerings=3900, audit=48000),
}


def term_sequence(n: int) -> list[str]:
    """Return the last n predefined terms, synthesising older ones if needed."""
    out = ["2027-SP"]
    year, season = 2026, "FA"
    for _ in range(n - 1):
        out.append(f"{year}-{season}")
        if season == "FA":
            season = "SP"
        else:
            season = "FA"
            year -= 1
    return sorted(out)


def term_definition(code: str) -> tuple:
    if code in TERM_DEFS:
        return TERM_DEFS[code]
    year, season = code.split("-")
    y = int(year)
    if season == "SP":
        return (f"Spring {y}", f"{y}-01-13", f"{y}-05-09", f"{y-1}-11-04", f"{y-1}-12-18", "completed")
    return (f"Fall {y}", f"{y}-09-03", f"{y}-12-18", f"{y}-04-07", f"{y}-08-21", "completed")


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def random_name(rng: random.Random, used: set[str]) -> tuple[str, str, str]:
    for _ in range(200):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        base = f"{first.lower()}.{last.lower()}"
        if base not in used:
            used.add(base)
            return first, last, base
        suffix = rng.randint(2, 9999)
        candidate = f"{base}{suffix}"
        if candidate not in used:
            used.add(candidate)
            return first, last, candidate
    raise RuntimeError("name pool exhausted")


def password_hash(password: str, salt: bytes | None = None) -> str:
    import base64
    import hashlib
    import secrets

    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return "pbkdf2_sha256$120000$%s$%s" % (
        base64.b64encode(salt).decode(),
        base64.b64encode(digest).decode(),
    )


def build_offerings(conn, rng, scale, term_codes, instructors, students, demo_id):
    """Insert offerings + meetings, returning metadata used by the enrollment pass."""
    cur = conn.cursor()
    course_ids = {code: cid for cid, code in COURSE_CODE_BY_ID.items()}
    instructor_ids = {}
    for row in cur.execute("SELECT id, username FROM users WHERE role='instructor'"):
        instructor_ids[row[1]] = row[0]
    # Any instructor can cover a section in the demo; department match is preferred.
    by_dept = {}
    for row in cur.execute(
        "SELECT u.id, u.username, d.code FROM users u JOIN departments d ON d.id=u.department_id WHERE u.role='instructor'"
    ):
        by_dept.setdefault(row[2], []).append((row[0], row[1]))
    all_instructors = [(row[0], row[1]) for row in cur.execute("SELECT id, username FROM users WHERE role='instructor'")]

    def pick_instructor(dept, preferred=None):
        if preferred and preferred in instructor_ids:
            return instructor_ids[preferred]
        pool = by_dept.get(dept) or all_instructors
        return rng.choice(pool)[0]

    offerings = []
    current = "2027-SP"
    term_rows = {code: tid for tid, code in cur.execute("SELECT id, code FROM terms")}
    term_meta = {row[1]: row for row in cur.execute("SELECT id, code, registration_opens, registration_closes, status FROM terms")}

    def add_offering(term_code, course_code, section, days, start, end, building, room, capacity, instructor, status, fill, waitlist=0):
        tid = term_rows[term_code]
        cid = course_ids[course_code]
        iid = pick_instructor(COURSE_BY_CODE[course_code][2], instructor)
        cur.execute(
            """INSERT INTO offerings (course_id, term_id, instructor_id, section_no, capacity,
                                      enrolled_count, room, modality, status)
               VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)""",
            (cid, tid, iid, section, capacity, f"{building} {room}", "in-person" if rng.random() < 0.85 else "hybrid", status),
        )
        oid = cur.lastrowid
        for day in days:
            cur.execute(
                """INSERT INTO offering_meetings (offering_id, day_of_week, start_minute, end_minute, building, room)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (oid, day, start, end, building, room),
            )
        meta = dict(id=oid, term=term_code, course=course_code, capacity=capacity, fill=fill,
                    waitlist=waitlist, status=status, demo=False, enrolled=0, waitlisted=0)
        offerings.append(meta)
        return oid

    # ---------- current term: fixed showcase sections ----------
    fixed_codes = set()
    for (code, section, days, start, end, building, room, capacity, instructor, fill) in FIXED_SECTIONS:
        add_offering(current, code, section, days, start, end, building, room, capacity, instructor, "open", fill)
        fixed_codes.add(code)
    # Extra current-term sections for breadth; every course appears at least once.
    for code in COURSE_BY_CODE:
        if code in fixed_codes:
            continue
        slot_days = rng.choice([(1, 3, 5), (2, 4), (1, 3), (2, 4)])
        start, end = rng.choice(SLOTS[3] if len(slot_days) == 3 else SLOTS[2])
        building, rooms = rng.choice(BUILDINGS)
        cap = rng.randint(30, 58)
        fill = rng.randint(int(cap * 0.58), cap)
        waitlist = rng.choice([0, 0, 2, 4]) if fill >= cap else 0
        add_offering(current, code, 2 if code in fixed_codes else 1, slot_days, start, end,
                     building, rng.choice(rooms), cap, None, "open", fill, waitlist)
    # A second section for a handful of high-demand courses.
    for code in ["CS 3140", "CS 3410", "STAT 3200", "DS 3010", "ECON 1010", "ENGL 1110"]:
        slot_days = rng.choice([(1, 3, 5), (2, 4)])
        start, end = rng.choice(SLOTS[3] if len(slot_days) == 3 else SLOTS[2])
        building, rooms = rng.choice(BUILDINGS)
        cap = rng.randint(32, 60)
        fill = rng.randint(int(cap * 0.6), cap)
        add_offering(current, code, 3, slot_days, start, end, building, rng.choice(rooms),
                     cap, None, "open", fill, 2 if fill >= cap else 0)

    # ---------- other terms ----------
    other_terms = [t for t in term_codes if t != current]
    remaining = max(40, scale["offerings"] - len(offerings))
    per_term = max(1, remaining // max(1, len(other_terms)))
    priority = {
        "2025-FA": ["CS 1010", "MATH 1510", "ENGL 1110", "PHYS 1210"],
        "2026-SP": ["CS 2140", "CS 2210", "STAT 2010", "DS 2010", "MATH 2510"],
        "2026-FA": ["CS 3510", "MATH 2410", "CS 2310", "BUSN 2010"],
    }
    for term_code in other_terms:
        status = term_meta[term_code][4]
        course_order = list(priority.get(term_code, [])) + [c for c in COURSE_BY_CODE if c not in priority.get(term_code, [])]
        section_count: dict[str, int] = {}
        n = per_term
        if term_code == "2026-FA":
            n = max(n, 48)
        for i in range(n):
            code = course_order[i % len(course_order)]
            section_count[code] = section_count.get(code, 0) + 1
            section = min(section_count[code], 20)
            slot_days = rng.choice([(1, 3, 5), (2, 4), (1, 3), (2, 4, 5)])
            start, end = rng.choice(SLOTS[3] if len(slot_days) == 3 else SLOTS[2])
            building, rooms = rng.choice(BUILDINGS)
            cap = rng.randint(40, 90) if scale["students"] < 1000 else rng.randint(70, 160)
            add_offering(term_code, code, section, slot_days, start, end, building, rng.choice(rooms),
                         cap, None, "closed" if status == "completed" else "open",
                         rng.uniform(0.55, 0.98) if status == "completed" else rng.uniform(0.5, 0.95))
    return offerings


def enroll_students(conn, rng, scale, offerings, student_ids, demo_id):
    """Fill offerings with deterministic enrollments, honouring capacity and one section per course."""
    cur = conn.cursor()
    current = "2027-SP"
    student_term_course: set[tuple[int, int, int]] = set()
    student_term_count: dict[tuple[int, int], int] = {}
    rows = []
    now = datetime(2026, 11, 30, 18, 0, 0)
    # Cache course ids for offerings.
    offering_course = {row[0]: row[1] for row in cur.execute("SELECT id, course_id FROM offerings")}
    term_ids = {row[1]: row[0] for row in cur.execute("SELECT id, code FROM terms")}
    term_reg_open = {row[1]: row[2] for row in cur.execute("SELECT id, code, registration_opens FROM terms")}

    for idx, meta in enumerate(offerings):
        term = meta["term"]
        cid = offering_course[meta["id"]]
        tid = term_ids[term]
        if meta["term"] == current:
            desired = meta["fill"]
        else:
            desired = int(round(meta["capacity"] * meta["fill"]))
        desired = max(0, min(meta["capacity"], desired))
        pool = [sid for sid in student_ids if sid != demo_id] if term == current else student_ids
        # Sampling with a small oversample keeps this fast while avoiding duplicate courses.
        attempts = 0
        picked = 0
        while picked < desired and attempts < desired * 6 + 40:
            attempts += 1
            sid = pool[rng.randrange(len(pool))]
            key = (sid, tid, cid)
            if key in student_term_course:
                continue
            if student_term_count.get((sid, tid), 0) >= 6:
                continue
            student_term_course.add(key)
            student_term_count[(sid, tid)] = student_term_count.get((sid, tid), 0) + 1
            status = "completed" if term in ("2025-FA", "2026-SP") else ("enrolled" if term in ("2026-FA", current) else "enrolled")
            grade = None
            if status == "completed":
                grade = round(min(100.0, max(52.0, rng.gauss(81.5, 9.0))), 1)
            if term == current:
                req = now - timedelta(days=rng.randint(0, 14), minutes=rng.randint(0, 600))
            else:
                base = datetime.fromisoformat(term_reg_open[term][:10] + "T09:00:00")
                req = base + timedelta(days=rng.randint(0, 55), minutes=rng.randint(0, 540))
            rows.append((sid, meta["id"], status, iso(req), iso(req), None, grade))
            picked += 1
            meta["enrolled"] += 1
        # Waitlist for current-term full sections.
        if term == current:
            extra = meta.get("waitlist", 0)
            for _ in range(extra):
                for _try in range(30):
                    sid = pool[rng.randrange(len(pool))]
                    key = (sid, tid, cid)
                    if key in student_term_course:
                        continue
                    if student_term_count.get((sid, tid), 0) >= 6:
                        continue
                    student_term_course.add(key)
                    student_term_count[(sid, tid)] = student_term_count.get((sid, tid), 0) + 1
                    req = now - timedelta(days=rng.randint(0, 6), minutes=rng.randint(0, 600))
                    rows.append((sid, meta["id"], "waitlisted", iso(req), iso(req), None, None))
                    meta["waitlisted"] += 1
                    break

    cur.executemany(
        """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at, dropped_at, final_grade)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
    return len(rows)


def insert_demo_story(conn, rng, demo_id, instructor_usernames):
    """Give Maya Chen a coherent transcript, current schedule, and waitlist entry."""
    cur = conn.cursor()
    # Remove any randomly assigned rows for the demo student, then rebuild them.
    cur.execute("DELETE FROM enrollments WHERE student_id=?", (demo_id,))

    offering_lookup = {}
    for row in cur.execute(
        """SELECT o.id, t.code, c.code, o.section_no
           FROM offerings o JOIN terms t ON t.id=o.term_id JOIN courses c ON c.id=o.course_id"""
    ):
        offering_lookup.setdefault((row[1], row[2]), []).append((row[0], row[3]))
    for key in offering_lookup:
        offering_lookup[key].sort(key=lambda x: x[1])

    completed = [
        ("2025-FA", "CS 1010", 92.0), ("2025-FA", "MATH 1510", 88.0),
        ("2025-FA", "ENGL 1110", 90.0), ("2025-FA", "PHYS 1210", 85.0),
        ("2026-SP", "CS 2140", 94.0), ("2026-SP", "CS 2210", 87.0),
        ("2026-SP", "STAT 2010", 91.0), ("2026-SP", "DS 2010", 89.0),
        ("2026-SP", "MATH 2510", 90.0),
    ]
    in_progress = [("2026-FA", "CS 3510"), ("2026-FA", "MATH 2410"), ("2026-FA", "CS 2310"), ("2026-FA", "BUSN 2010")]
    spring = [("2027-SP", "CS 3140"), ("2027-SP", "CS 3410"), ("2027-SP", "DS 3010"), ("2027-SP", "ENGL 2210")]
    waitlist = [("2027-SP", "CS 4120")]

    def pick(term, code, offset=0):
        bucket = offering_lookup[(term, code)]
        return bucket[min(offset, len(bucket) - 1)][0]

    for i, (term, code, grade) in enumerate(completed):
        dt = datetime.fromisoformat(f"{term[:4]}-{'09' if term.endswith('FA') else '01'}-15T10:{i:02d}:00")
        cur.execute(
            """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at, dropped_at, final_grade)
               VALUES (?, ?, 'completed', ?, ?, NULL, ?)""",
            (demo_id, pick(term, code), iso(dt), iso(dt), grade),
        )
    for i, (term, code) in enumerate(in_progress):
        dt = datetime(2026, 9, 3, 9, i * 5)
        cur.execute(
            """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
               VALUES (?, ?, 'enrolled', ?, ?)""",
            (demo_id, pick(term, code), iso(dt), iso(dt)),
        )
    for i, (term, code) in enumerate(spring):
        dt = datetime(2026, 11, 18, 8, 10 + i)
        cur.execute(
            """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
               VALUES (?, ?, 'enrolled', ?, ?)""",
            (demo_id, pick(term, code, 0), iso(dt), iso(dt)),
        )
    # Ensure the graphics section is genuinely full before adding the demo waitlist row.
    graphics = pick("2027-SP", "CS 4120")
    cur.execute(
        "UPDATE offerings SET capacity = MAX(capacity, 24), enrolled_count = 24 WHERE id=?", (graphics,)
    )
    cur.execute(
        """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
           VALUES (?, ?, 'waitlisted', ?, ?)""",
        (demo_id, graphics, "2026-11-24T09:42:00", "2026-11-24T09:42:00"),
    )
    # Four additional synthetic waitlist peers, ahead of Maya.
    peers = cur.execute(
        "SELECT id FROM users WHERE role='student' AND id<>? ORDER BY id LIMIT 4", (demo_id,)
    ).fetchall()
    for i, row in enumerate(peers):
        cur.execute(
            """INSERT OR IGNORE INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
               VALUES (?, ?, 'waitlisted', ?, ?)""",
            (row[0], graphics, f"2026-11-23T1{i}:05:00", f"2026-11-23T1{i}:05:00"),
        )

    # A compact lifecycle for the waitlisted graphics section, so the admin
    # audit timeline has several events for one enrollment record.
    cur.execute(
        "SELECT id FROM enrollments WHERE student_id=? AND offering_id=?",
        (demo_id, graphics),
    )
    graphics_enrollment = cur.fetchone()
    if graphics_enrollment:
        lifecycle = [
            ("enroll", "2026-11-18T09:04:00"),
            ("drop", "2026-11-19T16:20:00"),
            ("waitlist", "2026-11-22T10:11:00"),
            ("drop", "2026-11-23T08:45:00"),
            ("waitlist", "2026-11-24T09:42:00"),
        ]
        for action, created in lifecycle:
            cur.execute(
                """INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
                   VALUES (?, ?, 'enrollment', ?, ?, ?)""",
                (demo_id, action, graphics_enrollment[0], '{"origin":"seed-demo","channel":"web"}', created),
            )


def build(scale_name: str, out_path: Path, with_indexes: bool = True, seed: int = 5003, quiet: bool = False):
    start_time = time.time()
    scale = SCALES[scale_name]
    rng = random.Random(seed)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(out_path) + suffix)
        if p.exists():
            p.unlink()
    conn = sqlite3.connect(out_path)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA cache_size=-200000")
    conn.executescript((DB_DIR / "schema.sql").read_text(encoding="utf-8"))
    cur = conn.cursor()

    # Departments
    cur.executemany("INSERT INTO departments (id, code, name, college, head_name) VALUES (?,?,?,?,?)", DEPARTMENTS)

    # Terms
    term_codes = term_sequence(scale["terms"])
    term_rows = []
    for code in term_codes:
        name, starts, ends, ropen, rclose, status = term_definition(code)
        term_rows.append((code, name, starts, ends, ropen, rclose, status))
    cur.executemany(
        """INSERT INTO terms (code, name, starts_on, ends_on, registration_opens, registration_closes, status)
           VALUES (?,?,?,?,?,?,?)""",
        term_rows,
    )

    # Courses + prerequisites
    dept_ids = {row[1]: row[0] for row in DEPARTMENTS}
    course_ids = {}
    for i, (code, title, dept, credits, level, desc, prereqs) in enumerate(COURSES, start=1):
        cur.execute(
            """INSERT INTO courses (id, code, title, department_id, credits, level, description)
               VALUES (?,?,?,?,?,?,?)""",
            (i, code, title, dept_ids[dept], credits, level, desc),
        )
        course_ids[code] = i
    for code, title, dept, credits, level, desc, prereqs in COURSES:
        for p in prereqs:
            cur.execute(
                "INSERT INTO prerequisites (course_id, prerequisite_id, min_grade) VALUES (?,?,?)",
                (course_ids[code], course_ids[p], 60.0),
            )

    # Users: one admin, instructors, then students.
    used = set()
    demo_hash = password_hash("courseflow")
    instructor_hash = password_hash("courseflow")
    cur.execute(
        """INSERT INTO users (username, password_hash, role, full_name, email, department_id, employee_no, created_at)
           VALUES ('registrar', ?, 'admin', 'Eleanor Whitfield', 'registrar@northfield.edu', 1, 'ADM-0001', '2024-01-04T09:00:00')""",
        (demo_hash,),
    )
    admin_id = cur.lastrowid

    instructor_usernames = set()
    demo_instructor_names = {
        "a.okafor": ("Amara", "Okafor", "CS"),
        "d.novak": ("Daniel", "Novak", "CS"),
        "p.raman": ("Priya", "Raman", "DS"),
        "c.whitfield": ("Clara", "Whitfield", "ENGL"),
        "o.haddad": ("Omar", "Haddad", "CS"),
        "s.reed": ("Samuel", "Reed", "STAT"),
        "l.ferreira": ("Luis", "Ferreira", "ECON"),
        "n.osei": ("Nia", "Osei", "PHYS"),
        "g.lam": ("Grace", "Lam", "BUSN"),
        "a.tanaka": ("Aiko", "Tanaka", "MATH"),
        "r.ellison": ("Ruth", "Ellison", "ENGL"),
        "m.bell": ("Marcus", "Bell", "DS"),
        "h.park": ("Helen", "Park", "CS"),
    }
    for username, (first, last, dept) in demo_instructor_names.items():
        cur.execute(
            """INSERT INTO users (username, password_hash, role, full_name, email, department_id, employee_no, created_at)
               VALUES (?,?, 'instructor', ?, ?, ?, ?, '2024-01-04T09:00:00')""",
            (username, instructor_hash, f"{first} {last}", f"{username}@northfield.edu", dept_ids[dept], f"EMP-{1000 + len(instructor_usernames)}"),
        )
        instructor_usernames.add(username)
    dept_codes = [d[1] for d in DEPARTMENTS]
    generated_instructors = 0
    while len(instructor_usernames) < scale["instructors"]:
        first, last, username = random_name(rng, instructor_usernames | used)
        dept = dept_codes[len(instructor_usernames) % len(dept_codes)]
        generated_instructors += 1
        cur.execute(
            """INSERT INTO users (username, password_hash, role, full_name, email, department_id, employee_no, created_at)
               VALUES (?,?, 'instructor', ?, ?, ?, ?, '2024-01-04T09:00:00')""",
            (username, "!", f"{first} {last}", f"{username}@northfield.edu", dept_ids[dept], f"EMP-{2000 + generated_instructors}"),
        )
        instructor_usernames.add(username)

    # Students. Maya is deliberately first and has a real login.
    student_ids = []
    maya_id = None
    student_usernames: set[str] = set()
    used.add("maya.chen")
    used.update(instructor_usernames)
    first_student = True
    for i in range(scale["students"]):
        if first_student:
            username = "maya.chen"
            full_name = "Maya Chen"
            dept = "CS"
            student_no = "20240117"
            cohort = 2024
            pwd = demo_hash
            first_student = False
        else:
            first, last, username = random_name(rng, used | instructor_usernames | student_usernames)
            full_name = f"{first} {last}"
            dept = rng.choice(dept_codes)
            student_no = f"{20210000 + i:08d}"
            cohort = 2021 + (i % 5)
            pwd = "!"
        student_usernames.add(username)
        used.add(username)
        cur.execute(
            """INSERT INTO users (username, password_hash, role, full_name, email, department_id, student_no, cohort_year, created_at)
               VALUES (?,?, 'student', ?, ?, ?, ?, ?, '2024-08-20T09:00:00')""",
            (username, pwd, full_name, f"{username}@northfield.edu", dept_ids[dept], student_no, cohort),
        )
        sid = cur.lastrowid
        student_ids.append(sid)
        if username == "maya.chen":
            maya_id = sid

    offerings = build_offerings(conn, rng, scale, term_codes, instructor_usernames, student_ids, maya_id)
    count = enroll_students(conn, rng, scale, offerings, student_ids, maya_id)
    insert_demo_story(conn, rng, maya_id, instructor_usernames)

    # Reconcile the denormalised seat counter from the ledger.
    cur.execute(
        """UPDATE offerings
           SET enrolled_count = (
               SELECT COUNT(*) FROM enrollments e
               WHERE e.offering_id = offerings.id AND e.status = 'enrolled'
           )"""
    )

    # Synthetic audit volume for the benchmark scale.
    audit_target = scale["audit"]
    if audit_target:
        ids = [row[0] for row in cur.execute("SELECT id FROM enrollments ORDER BY RANDOM() LIMIT ?", (audit_target,))]
        actions = ["enroll", "enroll", "enroll", "waitlist", "drop", "promote", "promote_skip", "admin_update"]
        audit_rows = []
        for eid in ids:
            action = rng.choice(actions)
            if action in ("promote", "promote_skip"):
                actor = admin_id
                entity = "enrollment"
                entity_id = eid
            elif action == "admin_update":
                actor = admin_id
                entity = "offering"
                entity_id = rng.choice([o["id"] for o in offerings])
            else:
                actor = rng.choice(student_ids)
                entity = "enrollment"
                entity_id = eid
            audit_rows.append((actor, action, entity, entity_id,
                               '{"channel":"web","source":"seed"}', f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}T{rng.randint(8, 21):02d}:{rng.randint(0, 59):02d}:00"))
        cur.executemany(
            """INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
               VALUES (?,?,?,?,?,?)""",
            audit_rows,
        )

    if with_indexes:
        conn.executescript((DB_DIR / "indexes.sql").read_text(encoding="utf-8"))
    conn.executescript((DB_DIR / "views.sql").read_text(encoding="utf-8"))
    conn.executescript((DB_DIR / "triggers.sql").read_text(encoding="utf-8"))
    conn.commit()
    cur.execute("ANALYZE")
    conn.commit()

    counts = {}
    for table in ["departments", "users", "terms", "courses", "prerequisites", "offerings",
                  "offering_meetings", "enrollments", "sessions", "audit_events"]:
        counts[table] = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    total = sum(counts.values())
    elapsed = time.time() - start_time
    integrity = cur.execute("PRAGMA integrity_check").fetchone()[0]
    fk_errors = cur.execute("PRAGMA foreign_key_check").fetchall()
    meta = dict(scale=scale_name, path=str(out_path), total_rows=total, counts=counts,
                seed=seed, elapsed_s=round(elapsed, 2), integrity=integrity,
                fk_errors=len(fk_errors), indexes=with_indexes, maya_id=maya_id)
    if not quiet:
        print(f"[seed] {scale_name:6s} -> {out_path}  rows={total:,}  elapsed={elapsed:.2f}s  integrity={integrity}  fk_errors={len(fk_errors)}")
        print("       " + "  ".join(f"{k}={v:,}" for k, v in counts.items()))
    conn.close()
    return meta


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate deterministic CourseFlow data")
    parser.add_argument("--scale", choices=sorted(SCALES), default="small")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=5003)
    parser.add_argument("--no-index", action="store_true", help="omit secondary indexes (benchmark baseline)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    out = args.out or (DATA_DIR / f"courseflow-{args.scale}{'-noidx' if args.no_index else ''}.db")
    build(args.scale, out, with_indexes=not args.no_index, seed=args.seed, quiet=args.quiet)


if __name__ == "__main__":
    main()
