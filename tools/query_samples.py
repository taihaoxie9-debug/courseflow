"""Run the eight report queries against the demo database and capture previews."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "courseflow.db"

QUERIES = {
    "Q1": {
        "title": "Student weekly schedule",
        "question": "Which sections is Maya Chen enrolled in for Spring 2027, and when do they meet?",
        "sql": """SELECT c.code, c.title, m.day_of_week, m.start_minute, m.end_minute, m.building, m.room
FROM enrollments e
JOIN offerings o         ON o.id = e.offering_id
JOIN courses c           ON c.id = o.course_id
JOIN offering_meetings m ON m.offering_id = o.id
WHERE e.student_id = ? AND e.status = 'enrolled' AND o.term_id = ?
ORDER BY m.day_of_week, m.start_minute""",
        "params": ["student", "term"],
        "limit": 8,
    },
    "Q2": {
        "title": "Department catalog page with live waitlist",
        "question": "Which Computer Science sections are open, and how many students are waiting?",
        "sql": """SELECT c.code, c.title, u.full_name AS instructor, o.section_no,
       o.capacity, o.enrolled_count,
       (SELECT COUNT(*) FROM enrollments e
        WHERE e.offering_id = o.id AND e.status = 'waitlisted') AS waitlisted
FROM offerings o
JOIN courses c ON c.id = o.course_id
JOIN users u   ON u.id = o.instructor_id
WHERE o.term_id = ? AND o.status = 'open' AND c.department_id = ?
ORDER BY c.code, o.section_no
LIMIT 20""",
        "params": ["term", "dept"],
        "limit": 20,
    },
    "Q3": {
        "title": "Registration velocity by day",
        "question": "How many enrollment requests arrived each day during the Spring 2027 window?",
        "sql": """SELECT substr(e.requested_at, 1, 10) AS day, COUNT(*) AS requests
FROM enrollments e
JOIN offerings o ON o.id = e.offering_id
WHERE o.term_id = ? AND e.requested_at >= ?
  AND e.status IN ('enrolled', 'waitlisted')
GROUP BY day ORDER BY day""",
        "params": ["term", "2026-11-16"],
        "limit": 10,
    },
    "Q4": {
        "title": "Department demand and fill rate",
        "question": "How many seats has each department filled, and how full is it?",
        "sql": """SELECT d.code, d.name,
       COUNT(*) AS sections, SUM(o.capacity) AS seats,
       SUM(o.enrolled_count) AS enrolled,
       ROUND(100.0 * SUM(o.enrolled_count) / SUM(o.capacity), 1) AS fill_pct
FROM departments d
JOIN courses c   ON c.department_id = d.id
JOIN offerings o ON o.course_id = c.id
WHERE o.term_id = ?
GROUP BY d.id ORDER BY enrolled DESC""",
        "params": ["term"],
        "limit": 8,
    },
    "Q5": {
        "title": "Waitlist pressure",
        "question": "Which sections have the longest waitlists?",
        "sql": """SELECT c.code, c.title, o.section_no, u.full_name AS instructor,
       COUNT(e.id) AS waiting, o.capacity, o.enrolled_count
FROM offerings o
JOIN courses c ON c.id = o.course_id
JOIN users u   ON u.id = o.instructor_id
LEFT JOIN enrollments e ON e.offering_id = o.id AND e.status = 'waitlisted'
WHERE o.term_id = ?
GROUP BY o.id HAVING waiting > 0
ORDER BY waiting DESC, c.code LIMIT 10""",
        "params": ["term"],
        "limit": 6,
    },
    "Q6": {
        "title": "Instructor workload",
        "question": "How many sections and enrolled students does each instructor carry?",
        "sql": """SELECT u.full_name, u.email, COUNT(*) AS sections,
       SUM(o.enrolled_count) AS students,
       ROUND(100.0 * SUM(o.enrolled_count) / SUM(o.capacity), 1) AS fill_pct
FROM users u
JOIN offerings o ON o.instructor_id = u.id
WHERE o.term_id = ?
GROUP BY u.id ORDER BY students DESC LIMIT 12""",
        "params": ["term"],
        "limit": 5,
    },
    "Q7": {
        "title": "Enrollment audit trail",
        "question": "What happened to enrollment #1, and in what order?",
        "sql": """SELECT a.id, a.action, a.actor_id, a.created_at,
       json_extract(a.detail, '$.origin') AS origin
FROM audit_events a
WHERE a.entity = 'enrollment' AND a.entity_id = ?
ORDER BY a.created_at DESC, a.id DESC LIMIT 20""",
        "params": ["enrollment_id"],
        "limit": 6,
    },
    "Q8": {
        "title": "Student active enrollment lookup",
        "question": "Which sections are active for Maya Chen, and how many credits do they represent?",
        "sql": """SELECT e.status, c.code, c.title, c.credits
FROM enrollments e
JOIN offerings o ON o.id = e.offering_id
JOIN courses c   ON c.id = o.course_id
WHERE e.student_id = ? AND o.term_id = ?
  AND e.status IN ('enrolled', 'waitlisted')
ORDER BY c.code""",
        "params": ["student", "term"],
        "limit": 8,
    },
}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    term_id = conn.execute("SELECT id FROM terms WHERE code='2027-SP'").fetchone()[0]
    student_id = conn.execute("SELECT id FROM users WHERE username='maya.chen'").fetchone()[0]
    dept_id = conn.execute("SELECT id FROM departments WHERE code='CS'").fetchone()[0]
    enrollment_id = conn.execute(
        """SELECT entity_id, COUNT(*) AS events FROM audit_events
           WHERE entity='enrollment' GROUP BY entity_id ORDER BY events DESC, entity_id LIMIT 1"""
    ).fetchone()
    enrollment_id = enrollment_id[0] if enrollment_id else 1
    values = {"student": student_id, "term": term_id, "dept": dept_id, "enrollment_id": enrollment_id}
    output = {}
    for qid, spec in QUERIES.items():
        params = [values[p] if isinstance(p, str) and p in values else p for p in spec["params"]]
        rows = conn.execute(spec["sql"], params).fetchall()
        output[qid] = {
            "title": spec["title"],
            "question": spec["question"],
            "sql": spec["sql"],
            "params": params,
            "row_count": len(rows),
            "columns": list(rows[0].keys()) if rows else [],
            "rows": [list(r) for r in rows[: spec["limit"]]],
        }
    conn.close()
    path = ROOT / "docs" / "query-samples.json"
    path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"Wrote {path}")
    for qid, item in output.items():
        print(qid, item["row_count"], item["columns"], item["rows"][:2])


if __name__ == "__main__":
    main()
