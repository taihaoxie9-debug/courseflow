"""CourseFlow domain services: registration, planning, analytics, and admin.

Every mutation is a single BEGIN IMMEDIATE transaction. Reads use the
denormalised seat counter for the hot path and reconcile it against the
enrollment ledger in tests and benchmarks.
"""
from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from . import db, security

CREDIT_LIMIT = 18
SESSION_HOURS = 12
DAY_LABELS = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri"}
DAY_LONG = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday"}


class ApiError(Exception):
    def __init__(self, status: int, message: str, detail: str | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.detail = detail


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_iso() -> str:
    return datetime.now().date().isoformat()


def _minutes_label(value: int) -> str:
    return f"{value // 60:02d}:{value % 60:02d}"


def _initials(name: str) -> str:
    parts = [p for p in name.replace(".", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _safe_json(value: str | None) -> Any:
    try:
        return json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def _public_user(row: sqlite3.Row | dict) -> dict:
    user = dict(row)
    return {
        "id": user["id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "email": user["email"],
        "student_no": user.get("student_no"),
        "employee_no": user.get("employee_no"),
        "department_code": user.get("department_code"),
        "department_name": user.get("department_name"),
        "cohort_year": user.get("cohort_year"),
        "initials": _initials(user["full_name"]),
    }


def _user_row(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT u.*, d.code AS department_code, d.name AS department_name
           FROM users u LEFT JOIN departments d ON d.id = u.department_id
           WHERE u.id = ?""",
        (user_id,),
    ).fetchone()


def login(username: str, password: str) -> tuple[dict, str]:
    if not username or not password:
        raise ApiError(400, "Username and password are required.")
    conn = db.connect()
    try:
        row = conn.execute(
            """SELECT u.*, d.code AS department_code, d.name AS department_name
               FROM users u LEFT JOIN departments d ON d.id = u.department_id
               WHERE u.username = ?""",
            (username.strip().lower(),),
        ).fetchone()
        if row is None or not security.verify_password(password, row["password_hash"]):
            raise ApiError(401, "Those credentials do not match a CourseFlow account.")
        token = security.new_session_token()
        created = datetime.now().replace(microsecond=0)
        expires = created + timedelta(hours=SESSION_HOURS)
        with db.transaction(conn):
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?,?,?,?)",
                (token, row["id"], created.isoformat(), expires.isoformat()),
            )
            conn.execute(
                """INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
                   VALUES (?, 'login', 'session', NULL, ?, ?)""",
                (row["id"], _json({"client": "web"}), created.isoformat()),
            )
        return _public_user(row), token
    finally:
        conn.close()


def demo_login(role: str) -> tuple[dict, str]:
    usernames = {"student": "maya.chen", "instructor": "a.okafor", "admin": "registrar"}
    username = usernames.get(role)
    if not username:
        raise ApiError(400, "Unknown demo role.")
    return login(username, "courseflow")


def session_user(token: str | None) -> dict:
    if not token:
        raise ApiError(401, "Sign in to continue.")
    conn = db.connect()
    try:
        row = conn.execute(
            """SELECT u.*, d.code AS department_code, d.name AS department_name, s.expires_at
               FROM sessions s JOIN users u ON u.id = s.user_id
               LEFT JOIN departments d ON d.id = u.department_id
               WHERE s.token = ?""",
            (token,),
        ).fetchone()
        if row is None:
            raise ApiError(401, "Your session has expired. Sign in again.")
        expires = datetime.fromisoformat(row["expires_at"])
        if expires < datetime.now():
            with db.transaction(conn):
                conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            raise ApiError(401, "Your session has expired. Sign in again.")
        return _public_user(row)
    finally:
        conn.close()


def logout(token: str | None) -> None:
    if not token:
        return
    conn = db.connect()
    try:
        with db.transaction(conn):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Term and planning context
# ---------------------------------------------------------------------------

def _term(conn: sqlite3.Connection, term_code: str | None = None) -> sqlite3.Row:
    if term_code:
        row = conn.execute("SELECT * FROM terms WHERE code = ?", (term_code,)).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM terms ORDER BY CASE status WHEN 'registration' THEN 0 WHEN 'active' THEN 1 ELSE 2 END, starts_on DESC LIMIT 1"
        ).fetchone()
    if row is None:
        raise ApiError(404, "Term not found.")
    return row


def _term_payload(row: sqlite3.Row) -> dict:
    term = dict(row)
    close = datetime.fromisoformat(term["registration_closes"] + "T23:59:59")
    days_left = max(0, (close.date() - datetime.now().date()).days)
    term["days_left"] = days_left
    term["registration_open"] = (
        term["status"] == "registration"
        and term["registration_opens"] <= today_iso() <= term["registration_closes"]
    )
    return term


def get_terms() -> list[dict]:
    conn = db.connect(readonly=True)
    try:
        rows = conn.execute("SELECT * FROM terms ORDER BY starts_on DESC").fetchall()
        return [_term_payload(r) for r in rows]
    finally:
        conn.close()


def _grade_points(score: float) -> float:
    """Standard four-point scale used by the registrar's transcript."""
    if score >= 93:
        return 4.0
    if score >= 90:
        return 3.7
    if score >= 87:
        return 3.3
    if score >= 83:
        return 3.0
    if score >= 80:
        return 2.7
    if score >= 77:
        return 2.3
    if score >= 73:
        return 2.0
    if score >= 70:
        return 1.7
    if score >= 67:
        return 1.3
    if score >= 63:
        return 1.0
    if score >= 60:
        return 0.7
    return 0.0


def _student_context(conn: sqlite3.Connection, student_id: int, term_id: int) -> dict:
    completed: dict[int, float] = {}
    for row in conn.execute(
        """SELECT o.course_id, MAX(e.final_grade) AS grade
           FROM enrollments e JOIN offerings o ON o.id = e.offering_id
           WHERE e.student_id = ? AND e.status = 'completed'
           GROUP BY o.course_id""",
        (student_id,),
    ):
        completed[row["course_id"]] = float(row["grade"])

    active_by_course: dict[int, str] = {}
    active_offering_status: dict[int, str] = {}
    course_offering: dict[int, int] = {}
    other_active: dict[int, str] = {}
    intervals: list[tuple[int, int, int, str, int]] = []
    credits = 0
    current_code = conn.execute("SELECT code FROM terms WHERE id=?", (term_id,)).fetchone()[0]
    for row in conn.execute(
        """SELECT e.status, o.course_id, o.id AS offering_id, c.code, c.credits, t.code AS term_code
           FROM enrollments e
           JOIN offerings o ON o.id = e.offering_id
           JOIN courses c ON c.id = o.course_id
           JOIN terms t ON t.id = o.term_id
           WHERE e.student_id = ? AND e.status IN ('enrolled','waitlisted')""",
        (student_id,),
    ):
        if row["term_code"] != current_code:
            if row["status"] == "enrolled":
                other_active[row["course_id"]] = row["term_code"]
            continue
        active_by_course[row["course_id"]] = row["status"]
        active_offering_status[row["offering_id"]] = row["status"]
        course_offering[row["course_id"]] = row["offering_id"]
        if row["status"] == "enrolled":
            credits += int(row["credits"])
            for meeting in conn.execute(
                "SELECT day_of_week, start_minute, end_minute FROM offering_meetings WHERE offering_id = ?",
                (row["offering_id"],),
            ):
                intervals.append((meeting["day_of_week"], meeting["start_minute"], meeting["end_minute"], row["code"], row["offering_id"]))
    return {
        "completed": completed,
        "active_by_course": active_by_course,
        "active_offering_status": active_offering_status,
        "course_offering": course_offering,
        "other_active": other_active,
        "intervals": intervals,
        "credits": credits,
        "term_id": term_id,
    }


def _prereq_map(conn: sqlite3.Connection, course_ids: list[int] | None = None) -> dict[int, list[dict]]:
    sql = """SELECT p.course_id, p.prerequisite_id, p.min_grade, c.code, c.title
             FROM prerequisites p JOIN courses c ON c.id = p.prerequisite_id"""
    params: list[Any] = []
    if course_ids:
        sql += f" WHERE p.course_id IN ({','.join('?' * len(course_ids))})"
        params = course_ids
    out: dict[int, list[dict]] = {}
    for row in conn.execute(sql, params):
        out.setdefault(row["course_id"], []).append(dict(row))
    return out


def _evaluate(row: sqlite3.Row | dict, ctx: dict, prereqs: list[dict]) -> dict:
    reasons: list[str] = []
    conflict_with = None
    missing = []
    course_id = row["course_id"]
    offering_id = row["id"]
    own_status = ctx.get("active_offering_status", {}).get(offering_id)
    if own_status in ("enrolled", "waitlisted"):
        return {
            "eligible": True,
            "reasons": [],
            "conflict_with": None,
            "missing_prerequisites": [],
            "already_active": own_status,
        }
    if course_id in ctx["completed"]:
        reasons.append(f"Already completed with a grade of {ctx['completed'][course_id]:.0f}.")
    if course_id in ctx["active_by_course"] and ctx.get("course_offering", {}).get(course_id) != offering_id:
        state = ctx["active_by_course"][course_id]
        reasons.append("Already enrolled in another section." if state == "enrolled" else "Already on the waitlist for this course.")
    if course_id in ctx.get("other_active", {}):
        reasons.append(f"Already enrolled in this course during {ctx['other_active'][course_id]}.")
    for p in prereqs:
        grade = ctx["completed"].get(p["prerequisite_id"])
        if grade is None or grade < p["min_grade"]:
            missing.append(p["code"])
            reasons.append(f"Prerequisite {p['code']} requires a grade of {p['min_grade']:.0f}.")
    for day, start, end, code, active_offering in ctx["intervals"]:
        if active_offering == offering_id:
            continue
        for m in row.get("meetings", []):
            if m["day_of_week"] == day and start < m["end_minute"] and m["start_minute"] < end:
                conflict_with = code
                reasons.append(f"Time conflict with {code}.")
                break
        if conflict_with:
            break
    if ctx["credits"] + int(row["credits"]) > CREDIT_LIMIT:
        reasons.append(f"This would exceed the {CREDIT_LIMIT}-credit limit.")
    return {
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "conflict_with": conflict_with,
        "missing_prerequisites": missing,
    }


def _meetings(conn: sqlite3.Connection, offering_ids: list[int]) -> dict[int, list[dict]]:
    if not offering_ids:
        return {}
    out: dict[int, list[dict]] = {}
    rows = conn.execute(
        f"""SELECT offering_id, day_of_week, start_minute, end_minute, building, room
            FROM offering_meetings WHERE offering_id IN ({','.join('?' * len(offering_ids))})
            ORDER BY day_of_week, start_minute""",
        offering_ids,
    )
    for row in rows:
        out.setdefault(row["offering_id"], []).append({
            "day_of_week": row["day_of_week"],
            "day_label": DAY_LABELS.get(row["day_of_week"], "?"),
            "start_minute": row["start_minute"],
            "end_minute": row["end_minute"],
            "start_label": _minutes_label(row["start_minute"]),
            "end_label": _minutes_label(row["end_minute"]),
            "building": row["building"],
            "room": row["room"],
        })
    return out


# ---------------------------------------------------------------------------
# Catalog and course detail
# ---------------------------------------------------------------------------

CATALOG_SELECT = """
SELECT o.id, o.course_id, o.term_id, o.section_no, o.capacity, o.enrolled_count,
       o.room, o.modality, o.status, o.instructor_id,
       c.code AS course_code, c.title, c.credits, c.level, c.description,
       d.code AS department_code, d.name AS department_name,
       u.full_name AS instructor,
       (SELECT COUNT(*) FROM enrollments w WHERE w.offering_id = o.id AND w.status = 'waitlisted') AS waitlist_count,
       t.code AS term_code, t.name AS term_name, t.status AS term_status,
       t.registration_opens, t.registration_closes
FROM offerings o
JOIN courses c ON c.id = o.course_id
JOIN departments d ON d.id = c.department_id
JOIN users u ON u.id = o.instructor_id
JOIN terms t ON t.id = o.term_id
"""


def catalog(user_id: int | None, term_code: str | None = None, q: str = "", department: str = "",
            day: int | None = None, open_only: bool = False, page: int = 1, page_size: int = 24) -> dict:
    conn = db.connect(readonly=True)
    try:
        term = _term(conn, term_code)
        where = ["o.term_id = ?", "o.status = 'open'"]
        params: list[Any] = [term["id"]]
        if q:
            like = f"%{q.strip()}%"
            where.append("(c.code LIKE ? OR c.title LIKE ? OR u.full_name LIKE ? OR c.description LIKE ?)")
            params.extend([like, like, like, like])
        if department:
            where.append("d.code = ?")
            params.append(department)
        if day:
            where.append("EXISTS (SELECT 1 FROM offering_meetings m WHERE m.offering_id = o.id AND m.day_of_week = ?)")
            params.append(day)
        if open_only:
            where.append("o.enrolled_count < o.capacity")
        clause = " WHERE " + " AND ".join(where)
        total = conn.execute(
            f"""SELECT COUNT(*) FROM offerings o JOIN courses c ON c.id=o.course_id
                JOIN departments d ON d.id=c.department_id JOIN users u ON u.id=o.instructor_id
                JOIN terms t ON t.id=o.term_id {clause}""",
            params,
        ).fetchone()[0]
        page = max(1, int(page))
        page_size = min(60, max(6, int(page_size)))
        # The catalogue is relevance-ranked for a signed-in student: eligible
        # open sections first, then waitlistable, current registrations, and
        # finally ineligible sections. This needs the computed eligibility, so
        # we read the (small) term catalogue in one pass and paginate in memory.
        student_dept = None
        if user_id:
            student_dept = conn.execute(
                "SELECT d.code FROM users u LEFT JOIN departments d ON d.id=u.department_id WHERE u.id=?",
                (user_id,),
            ).fetchone()
            student_dept = student_dept["code"] if student_dept else None
        smart = user_id is not None
        rows = conn.execute(
            CATALOG_SELECT + clause + " ORDER BY c.code, o.section_no", params
        ).fetchall()
        ids = [r["id"] for r in rows]
        meetings = _meetings(conn, ids)
        ctx = _student_context(conn, user_id, term["id"]) if user_id else {
            "completed": {}, "active_by_course": {}, "other_active": {}, "intervals": [], "credits": 0, "term_id": term["id"]
        }
        prereqs = _prereq_map(conn, [r["course_id"] for r in rows])
        enrollment_map = {}
        if user_id and ids:
            for row in conn.execute(
                f"""SELECT offering_id, status FROM enrollments
                    WHERE student_id = ? AND offering_id IN ({','.join('?' * len(ids))})""",
                [user_id] + ids,
            ):
                enrollment_map[row["offering_id"]] = row["status"]
        items = []
        for row in rows:
            item = dict(row)
            item.pop("waitlist_count_2", None)
            item["meetings"] = meetings.get(row["id"], [])
            item["seats_left"] = max(0, row["capacity"] - row["enrolled_count"])
            item["fill_pct"] = round(100.0 * row["enrolled_count"] / row["capacity"], 1) if row["capacity"] else 0
            item["enrollment_status"] = enrollment_map.get(row["id"])
            item["eligibility"] = _evaluate(item, ctx, prereqs.get(row["course_id"], []))
            if not item["eligibility"]["eligible"] and item["enrollment_status"] not in ("enrolled", "waitlisted"):
                item["action_state"] = "blocked"
            elif item["enrollment_status"] == "enrolled":
                item["action_state"] = "enrolled"
            elif item["enrollment_status"] == "waitlisted":
                item["action_state"] = "waitlisted"
            elif item["seats_left"] == 0:
                item["action_state"] = "waitlist"
            else:
                item["action_state"] = "open"
            items.append(item)
        if smart:
            rank = {"open": 0, "waitlist": 1, "enrolled": 2, "waitlisted": 3, "blocked": 4}
            items.sort(key=lambda i: (
                rank.get(i["action_state"], 9),
                0 if student_dept and i["department_code"] == student_dept else 1,
                abs(int(i["level"]) - 3000),
                i["course_code"],
                i["section_no"],
            ))
        page_items = items[(page - 1) * page_size: page * page_size]
        return {
            "term": _term_payload(term),
            "items": page_items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": max(1, math.ceil(total / page_size)),
            "departments": [dict(r) for r in conn.execute("SELECT code, name FROM departments ORDER BY name")],
        }
    finally:
        conn.close()


def offering_detail(user_id: int | None, offering_id: int) -> dict:
    conn = db.connect(readonly=True)
    try:
        row = conn.execute(CATALOG_SELECT + " WHERE o.id = ?", (offering_id,)).fetchone()
        if row is None:
            raise ApiError(404, "That section does not exist.")
        item = dict(row)
        item.pop("waitlist_count_2", None)
        item["meetings"] = _meetings(conn, [offering_id]).get(offering_id, [])
        item["seats_left"] = max(0, row["capacity"] - row["enrolled_count"])
        item["fill_pct"] = round(100.0 * row["enrolled_count"] / row["capacity"], 1)
        ctx = _student_context(conn, user_id, row["term_id"]) if user_id else {
            "completed": {}, "active_by_course": {}, "other_active": {}, "intervals": [], "credits": 0, "term_id": row["term_id"]
        }
        prereqs = _prereq_map(conn, [row["course_id"]]).get(row["course_id"], [])
        item["prerequisites"] = [
            {
                **p,
                "status": "met" if ctx["completed"].get(p["prerequisite_id"], -1) >= p["min_grade"] else "missing",
                "earned": ctx["completed"].get(p["prerequisite_id"]),
            }
            for p in prereqs
        ]
        item["eligibility"] = _evaluate(item, ctx, prereqs)
        if user_id:
            enr = conn.execute(
                "SELECT status FROM enrollments WHERE student_id=? AND offering_id=?",
                (user_id, offering_id),
            ).fetchone()
            item["enrollment_status"] = enr["status"] if enr else None
        item["enrollment_status"] = item.get("enrollment_status")
        item["instructor_email"] = conn.execute(
            "SELECT email FROM users WHERE id=?", (row["instructor_id"],)
        ).fetchone()[0]
        return item
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Registration transaction
# ---------------------------------------------------------------------------

def _offering_for_update(conn: sqlite3.Connection, offering_id: int) -> sqlite3.Row:
    row = conn.execute(
        """SELECT o.*, c.code AS course_code, c.title, c.credits, c.department_id,
                  t.code AS term_code, t.status AS term_status,
                  t.registration_opens, t.registration_closes
           FROM offerings o JOIN courses c ON c.id = o.course_id
           JOIN terms t ON t.id = o.term_id WHERE o.id = ?""",
        (offering_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, "That section does not exist.")
    return row


def _check_prerequisites(conn: sqlite3.Connection, student_id: int, course_id: int) -> None:
    for p in conn.execute(
        """SELECT p.prerequisite_id, p.min_grade, c.code, c.title
           FROM prerequisites p JOIN courses c ON c.id = p.prerequisite_id
           WHERE p.course_id = ?""",
        (course_id,),
    ):
        row = conn.execute(
            """SELECT MAX(e.final_grade) AS grade FROM enrollments e
               JOIN offerings o ON o.id = e.offering_id
               WHERE e.student_id = ? AND o.course_id = ? AND e.status = 'completed'""",
            (student_id, p["prerequisite_id"]),
        ).fetchone()
        if row["grade"] is None or row["grade"] < p["min_grade"]:
            raise ApiError(409, f"Prerequisite {p['code']} is not satisfied.", f"Complete {p['code']} with at least {p['min_grade']:.0f}.")


def _check_conflict(conn: sqlite3.Connection, student_id: int, offering_id: int, term_id: int) -> None:
    row = conn.execute(
        """SELECT c.code FROM enrollments e
           JOIN offerings o ON o.id = e.offering_id
           JOIN courses c ON c.id = o.course_id
           JOIN offering_meetings em ON em.offering_id = e.offering_id
           WHERE e.student_id = ? AND o.term_id = ? AND e.status = 'enrolled'
             AND EXISTS (
                SELECT 1 FROM offering_meetings nm
                WHERE nm.offering_id = ?
                  AND nm.day_of_week = em.day_of_week
                  AND em.start_minute < nm.end_minute
                  AND nm.start_minute < em.end_minute)
           LIMIT 1""",
        (student_id, term_id, offering_id),
    ).fetchone()
    if row:
        raise ApiError(409, f"Time conflict with {row['code']}.", "Drop the conflicting section first.")


def _current_credits(conn: sqlite3.Connection, student_id: int, term_id: int) -> int:
    row = conn.execute(
        """SELECT COALESCE(SUM(c.credits), 0) AS credits
           FROM enrollments e JOIN offerings o ON o.id = e.offering_id
           JOIN courses c ON c.id = o.course_id
           WHERE e.student_id = ? AND o.term_id = ? AND e.status = 'enrolled'""",
        (student_id, term_id),
    ).fetchone()
    return int(row["credits"])


def register(student_id: int, offering_id: int) -> dict:
    conn = db.connect()
    try:
        with db.transaction(conn):
            student = _user_row(conn, student_id)
            if student is None or student["role"] != "student":
                raise ApiError(403, "Only students can register for sections.")
            off = _offering_for_update(conn, offering_id)
            now = now_iso()
            if off["term_status"] != "registration" or not (off["registration_opens"] <= today_iso() <= off["registration_closes"]):
                raise ApiError(409, "Registration is not open for this term.")
            if off["status"] != "open":
                raise ApiError(409, "This section is not open for registration.")
            existing = conn.execute(
                "SELECT * FROM enrollments WHERE student_id = ? AND offering_id = ?",
                (student_id, offering_id),
            ).fetchone()
            if existing and existing["status"] in ("enrolled", "waitlisted"):
                raise ApiError(409, "You are already on this section's roster.")
            if existing and existing["status"] == "completed":
                raise ApiError(409, "You have already completed this course.")
            # One section per course, and no repeat of a completed course.
            same_course = conn.execute(
                """SELECT e.status, c.code FROM enrollments e
                   JOIN offerings o ON o.id = e.offering_id
                   JOIN courses c ON c.id = o.course_id
                   WHERE e.student_id = ? AND o.term_id = ? AND o.course_id = ?
                     AND e.status IN ('enrolled','waitlisted')""",
                (student_id, off["term_id"], off["course_id"]),
            ).fetchone()
            if same_course:
                raise ApiError(409, f"You are already {same_course['status']} in {same_course['code']} this term.")
            completed = conn.execute(
                """SELECT 1 FROM enrollments e JOIN offerings o ON o.id = e.offering_id
                   WHERE e.student_id = ? AND o.course_id = ? AND e.status = 'completed' LIMIT 1""",
                (student_id, off["course_id"]),
            ).fetchone()
            if completed:
                raise ApiError(409, "You have already completed this course.")
            concurrent = conn.execute(
                """SELECT t.code FROM enrollments e JOIN offerings o ON o.id=e.offering_id
                   JOIN terms t ON t.id=o.term_id
                   WHERE e.student_id=? AND o.course_id=? AND e.status='enrolled'
                     AND o.term_id<>? LIMIT 1""",
                (student_id, off["course_id"], off["term_id"]),
            ).fetchone()
            if concurrent:
                raise ApiError(409, f"You are already taking this course in {concurrent['code']}.")
            _check_prerequisites(conn, student_id, off["course_id"])
            seats_left = off["capacity"] - off["enrolled_count"]
            if seats_left > 0:
                credits = _current_credits(conn, student_id, off["term_id"])
                if credits + off["credits"] > CREDIT_LIMIT:
                    raise ApiError(409, f"This would exceed the {CREDIT_LIMIT}-credit limit.", f"You are enrolled in {credits} credits.")
                _check_conflict(conn, student_id, offering_id, off["term_id"])
                if existing:
                    conn.execute(
                        """UPDATE enrollments SET status='enrolled', requested_at=?, decided_at=?, dropped_at=NULL, final_grade=NULL
                           WHERE id=?""",
                        (now, now, existing["id"]),
                    )
                else:
                    conn.execute(
                        """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
                           VALUES (?, ?, 'enrolled', ?, ?)""",
                        (student_id, offering_id, now, now),
                    )
                updated = conn.execute(
                    "UPDATE offerings SET enrolled_count = enrolled_count + 1 WHERE id = ? AND enrolled_count < capacity",
                    (offering_id,),
                ).rowcount
                if updated != 1:
                    raise ApiError(409, "The last seat was taken. Please try the waitlist.")
                position = None
                result = "enrolled"
            else:
                if existing:
                    conn.execute(
                        """UPDATE enrollments SET status='waitlisted', requested_at=?, decided_at=?, dropped_at=NULL, final_grade=NULL
                           WHERE id=?""",
                        (now, now, existing["id"]),
                    )
                else:
                    conn.execute(
                        """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at)
                           VALUES (?, ?, 'waitlisted', ?, ?)""",
                        (student_id, offering_id, now, now),
                    )
                position = conn.execute(
                    """SELECT COUNT(*) + 1 FROM enrollments
                       WHERE offering_id = ? AND status = 'waitlisted'
                         AND (requested_at < ? OR (requested_at = ? AND id < (SELECT MAX(id) FROM enrollments WHERE student_id=? AND offering_id=?)))""",
                    (offering_id, now, now, student_id, offering_id),
                ).fetchone()[0]
                result = "waitlisted"
            remaining = conn.execute(
                "SELECT capacity - enrolled_count AS seats FROM offerings WHERE id = ?", (offering_id,)
            ).fetchone()[0]
        return {
            "status": result,
            "message": "Seat confirmed." if result == "enrolled" else f"Added to the waitlist at position {position}.",
            "waitlist_position": position,
            "seats_left": max(0, remaining),
            "course_code": off["course_code"],
        }
    finally:
        conn.close()


def drop(student_id: int, offering_id: int) -> dict:
    conn = db.connect()
    try:
        with db.transaction(conn):
            now = now_iso()
            enr = conn.execute(
                """SELECT e.*, o.course_id, o.term_id, c.code AS course_code, c.title, c.credits
                   FROM enrollments e JOIN offerings o ON o.id=e.offering_id
                   JOIN courses c ON c.id=o.course_id
                   WHERE e.student_id=? AND e.offering_id=?""",
                (student_id, offering_id),
            ).fetchone()
            if enr is None or enr["status"] not in ("enrolled", "waitlisted"):
                raise ApiError(404, "You do not have an active registration on this section.")
            was_enrolled = enr["status"] == "enrolled"
            conn.execute(
                "UPDATE enrollments SET status='dropped', decided_at=?, dropped_at=? WHERE id=?",
                (now, now, enr["id"]),
            )
            promoted = None
            if was_enrolled:
                conn.execute(
                    "UPDATE offerings SET enrolled_count = MAX(0, enrolled_count - 1) WHERE id=?",
                    (offering_id,),
                )
                # Promote the earliest eligible waitlisted student.
                candidates = conn.execute(
                    """SELECT e.id, e.student_id, u.full_name, u.username, c.credits
                       FROM enrollments e JOIN users u ON u.id=e.student_id
                       JOIN offerings o ON o.id=e.offering_id JOIN courses c ON c.id=o.course_id
                       WHERE e.offering_id=? AND e.status='waitlisted'
                       ORDER BY e.requested_at, e.id LIMIT 12""",
                    (offering_id,),
                ).fetchall()
                for cand in candidates:
                    credits = _current_credits(conn, cand["student_id"], enr["term_id"])
                    conflict = conn.execute(
                        """SELECT 1 FROM enrollments e2
                           JOIN offerings o2 ON o2.id=e2.offering_id
                           JOIN offering_meetings m2 ON m2.offering_id=e2.offering_id
                           WHERE e2.student_id=? AND o2.term_id=? AND e2.status='enrolled'
                             AND EXISTS (SELECT 1 FROM offering_meetings nm
                                         WHERE nm.offering_id=? AND nm.day_of_week=m2.day_of_week
                                           AND m2.start_minute < nm.end_minute
                                           AND nm.start_minute < m2.end_minute)""",
                        (cand["student_id"], enr["term_id"], offering_id),
                    ).fetchone()
                    if conflict or credits + cand["credits"] > CREDIT_LIMIT:
                        conn.execute(
                            "UPDATE enrollments SET status='dropped', decided_at=?, dropped_at=? WHERE id=?",
                            (now, now, cand["id"]),
                        )
                        conn.execute(
                            """INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
                               VALUES (?, 'promote_skip', 'enrollment', ?, ?, ?)""",
                            (student_id, cand["id"], _json({"offering_id": offering_id, "reason": "conflict_or_credit_limit"}), now),
                        )
                        continue
                    conn.execute(
                        "UPDATE enrollments SET status='enrolled', decided_at=? WHERE id=?",
                        (now, cand["id"]),
                    )
                    conn.execute(
                        "UPDATE offerings SET enrolled_count = enrolled_count + 1 WHERE id=?",
                        (offering_id,),
                    )
                    promoted = {"student_id": cand["student_id"], "full_name": cand["full_name"]}
                    break
            remaining = conn.execute(
                "SELECT capacity - enrolled_count AS seats FROM offerings WHERE id=?", (offering_id,)
            ).fetchone()[0]
        return {
            "status": "dropped",
            "message": f"Dropped {enr['course_code']}.",
            "promoted": promoted,
            "seats_left": max(0, remaining),
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schedule and transcript
# ---------------------------------------------------------------------------

def schedule(user_id: int, term_code: str | None = None) -> dict:
    conn = db.connect(readonly=True)
    try:
        term = _term(conn, term_code)
        rows = conn.execute(
            """SELECT e.id AS enrollment_id, e.status, e.requested_at, o.id AS offering_id,
                      o.section_no, o.room, c.code AS course_code, c.title, c.credits,
                      c.level, d.code AS department_code, u.full_name AS instructor,
                      o.capacity, o.enrolled_count
               FROM enrollments e
               JOIN offerings o ON o.id=e.offering_id
               JOIN courses c ON c.id=o.course_id
               JOIN departments d ON d.id=c.department_id
               JOIN users u ON u.id=o.instructor_id
               WHERE e.student_id=? AND o.term_id=? AND e.status IN ('enrolled','waitlisted')
               ORDER BY c.code""",
            (user_id, term["id"]),
        ).fetchall()
        ids = [r["offering_id"] for r in rows]
        meetings = _meetings(conn, ids)
        items = []
        for row in rows:
            item = dict(row)
            item["meetings"] = meetings.get(row["offering_id"], [])
            item["seats_left"] = max(0, row["capacity"] - row["enrolled_count"])
            items.append(item)
        return {"term": _term_payload(term), "items": items, "credits": sum(i["credits"] for i in items if i["status"] == "enrolled")}
    finally:
        conn.close()


def transcript(user_id: int) -> dict:
    conn = db.connect(readonly=True)
    try:
        rows = conn.execute(
            """SELECT t.code AS term_code, t.name AS term_name, t.starts_on, c.code AS course_code, c.title,
                      c.credits, e.final_grade, e.status, u.full_name AS instructor
               FROM enrollments e
               JOIN offerings o ON o.id=e.offering_id
               JOIN courses c ON c.id=o.course_id
               JOIN terms t ON t.id=o.term_id
               JOIN users u ON u.id=o.instructor_id
               WHERE e.student_id=?
                 AND (e.status='completed' OR (e.status='enrolled' AND t.status='active'))
               ORDER BY t.starts_on DESC, c.code""",
            (user_id,),
        ).fetchall()
        groups: dict[str, dict] = {}
        total_points = 0.0
        total_credits = 0
        for row in rows:
            term = row["term_code"]
            groups.setdefault(term, {
                "term_code": term, "term_name": row["term_name"], "courses": [], "credits": 0, "points": 0.0,
                "starts_on": row["starts_on"],
            })
            groups[term]["courses"].append(dict(row))
            if row["status"] == "completed":
                grade = float(row["final_grade"])
                points = _grade_points(grade)
                groups[term]["credits"] += row["credits"]
                groups[term]["points"] += points * row["credits"]
                total_points += points * row["credits"]
                total_credits += row["credits"]
        out = []
        for group in sorted(groups.values(), key=lambda g: g["starts_on"], reverse=True):
            group["gpa"] = round(group["points"] / group["credits"], 2) if group["credits"] else None
            out.append(group)
        return {
            "terms": out,
            "gpa": round(total_points / total_credits, 2) if total_credits else None,
            "credits_earned": total_credits,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Student dashboard and analytics
# ---------------------------------------------------------------------------

def dashboard(user_id: int) -> dict:
    conn = db.connect(readonly=True)
    try:
        user = _user_row(conn, user_id)
        term = _term(conn)
        ctx = _student_context(conn, user_id, term["id"])
        plan = conn.execute(
            """SELECT o.id AS offering_id, c.code AS course_code, c.title, c.credits, e.status,
                      u.full_name AS instructor, o.room
               FROM enrollments e JOIN offerings o ON o.id=e.offering_id
               JOIN courses c ON c.id=o.course_id JOIN users u ON u.id=o.instructor_id
               WHERE e.student_id=? AND o.term_id=? AND e.status IN ('enrolled','waitlisted')
               ORDER BY e.status, c.code""",
            (user_id, term["id"]),
        ).fetchall()
        gpa_rows = conn.execute(
            """SELECT e.final_grade, c.credits
               FROM enrollments e JOIN offerings o ON o.id=e.offering_id
               JOIN courses c ON c.id=o.course_id
               WHERE e.student_id=? AND e.status='completed'""",
            (user_id,),
        ).fetchall()
        gpa_credits = sum(int(r["credits"]) for r in gpa_rows)
        gpa_points = sum(_grade_points(float(r["final_grade"])) * int(r["credits"]) for r in gpa_rows)
        gpa_row = {"gpa": round(gpa_points / gpa_credits, 2) if gpa_credits else None, "credits": gpa_credits}
        # Recommendations: same-department or eligible sections, ranked by remaining seats.
        rec_rows = conn.execute(
            CATALOG_SELECT + """ WHERE o.term_id=? AND o.status='open'
                AND o.course_id NOT IN (SELECT o2.course_id FROM enrollments e2 JOIN offerings o2 ON o2.id=e2.offering_id
                                        WHERE e2.student_id=? AND o2.term_id=? AND e2.status IN ('enrolled','waitlisted'))
                ORDER BY (d.id = ?) DESC, (o.capacity - o.enrolled_count) DESC, c.level
                LIMIT 8""",
            (term["id"], user_id, term["id"], user["department_id"]),
        ).fetchall()
        prereqs = _prereq_map(conn, [r["course_id"] for r in rec_rows])
        recs = []
        for row in rec_rows:
            item = dict(row)
            item.pop("waitlist_count_2", None)
            item["seats_left"] = max(0, row["capacity"] - row["enrolled_count"])
            item["fill_pct"] = round(100.0 * row["enrolled_count"] / row["capacity"], 1)
            item["meetings"] = _meetings(conn, [row["id"]]).get(row["id"], [])
            item["eligibility"] = _evaluate(item, ctx, prereqs.get(row["course_id"], []))
            if item["eligibility"]["eligible"]:
                recs.append(item)
        recs = recs[:3]
        activity = [dict(r) for r in conn.execute(
            """SELECT substr(e.requested_at, 1, 10) AS day, COUNT(*) AS count
               FROM enrollments e JOIN offerings o ON o.id=e.offering_id
               WHERE o.term_id=? AND e.requested_at >= ?
               GROUP BY day ORDER BY day""",
            (term["id"], (datetime.now().date() - timedelta(days=13)).isoformat()),
        )]
        return {
            "user": _public_user(user),
            "term": _term_payload(term),
            "stats": {
                "credits": ctx["credits"],
                "credit_limit": CREDIT_LIMIT,
                "courses": sum(1 for p in plan if p["status"] == "enrolled"),
                "waitlist": sum(1 for p in plan if p["status"] == "waitlisted"),
                "gpa": gpa_row["gpa"],
                "credits_earned": gpa_row["credits"] or 0,
            },
            "plan": [dict(p) for p in plan],
            "recommendations": recs,
            "activity": activity,
            "deadlines": [
                {"label": "Priority registration closes", "date": term["registration_closes"], "tone": "urgent"},
                {"label": "Spring tuition due", "date": "2027-01-04", "tone": "normal"},
                {"label": "Classes begin", "date": term["starts_on"], "tone": "normal"},
                {"label": "Add / drop deadline", "date": "2027-01-25", "tone": "normal"},
            ],
            "announcements": [
                {"id": 1, "title": "Spring 2027 registration is open", "body": "Enrolment closes 11 December. Waitlists promote automatically when seats open.", "tag": "Registration"},
                {"id": 2, "title": "Database Systems lab moved", "body": "CS 3140 Friday labs now meet in Kepler Hall 204.", "tag": "Room change"},
            ],
        }
    finally:
        conn.close()


def admin_overview() -> dict:
    conn = db.connect(readonly=True)
    try:
        term = _term(conn)
        tid = term["id"]
        kpis = {
            "sections": conn.execute("SELECT COUNT(*) FROM offerings WHERE term_id=? AND status='open'", (tid,)).fetchone()[0],
            "seats": conn.execute("SELECT COALESCE(SUM(capacity),0) FROM offerings WHERE term_id=?", (tid,)).fetchone()[0],
            "enrolled": conn.execute("SELECT COALESCE(SUM(enrolled_count),0) FROM offerings WHERE term_id=?", (tid,)).fetchone()[0],
            "students": conn.execute(
                """SELECT COUNT(DISTINCT e.student_id) FROM enrollments e JOIN offerings o ON o.id=e.offering_id
                   WHERE o.term_id=? AND e.status='enrolled'""", (tid,)).fetchone()[0],
            "waitlisted": conn.execute(
                """SELECT COUNT(*) FROM enrollments e JOIN offerings o ON o.id=e.offering_id
                   WHERE o.term_id=? AND e.status='waitlisted'""", (tid,)).fetchone()[0],
        }
        kpis["fill_pct"] = round(100.0 * kpis["enrolled"] / kpis["seats"], 1) if kpis["seats"] else 0
        departments = [dict(r) for r in conn.execute(
            """SELECT d.code, d.name, COUNT(*) AS sections, SUM(o.capacity) AS seats,
                      SUM(o.enrolled_count) AS enrolled,
                      ROUND(100.0*SUM(o.enrolled_count)/SUM(o.capacity),1) AS fill_pct,
                      COALESCE(SUM(w.cnt),0) AS waitlisted
               FROM departments d
               JOIN courses c ON c.department_id=d.id
               JOIN offerings o ON o.course_id=c.id
               LEFT JOIN (SELECT offering_id, COUNT(*) cnt FROM enrollments WHERE status='waitlisted' GROUP BY offering_id) w
                 ON w.offering_id=o.id
               WHERE o.term_id=?
               GROUP BY d.id ORDER BY enrolled DESC""", (tid,))]
        top = [dict(r) for r in conn.execute(
            """SELECT c.code, c.title, d.code AS department, COUNT(*) AS sections,
                      SUM(o.capacity) AS seats, SUM(o.enrolled_count) AS enrolled,
                      ROUND(100.0*SUM(o.enrolled_count)/SUM(o.capacity),1) AS fill_pct
               FROM courses c JOIN departments d ON d.id=c.department_id
               JOIN offerings o ON o.course_id=c.id
               WHERE o.term_id=?
               GROUP BY c.id ORDER BY enrolled DESC LIMIT 8""", (tid,))]
        pressure = [dict(r) for r in conn.execute(
            """SELECT c.code, c.title, o.section_no, u.full_name AS instructor,
                      o.capacity, o.enrolled_count, COUNT(e.id) AS waitlisted
               FROM offerings o JOIN courses c ON c.id=o.course_id
               JOIN users u ON u.id=o.instructor_id
               LEFT JOIN enrollments e ON e.offering_id=o.id AND e.status='waitlisted'
               WHERE o.term_id=?
               GROUP BY o.id HAVING waitlisted > 0 ORDER BY waitlisted DESC LIMIT 8""", (tid,))]
        for p in pressure:
            p["fill_pct"] = round(100.0 * p["enrolled_count"] / p["capacity"], 1)
        pressure.sort(key=lambda p: (-p["waitlisted"], -p["fill_pct"]))
        velocity = [dict(r) for r in conn.execute(
            """SELECT substr(e.requested_at,1,10) AS day, COUNT(*) AS count
               FROM enrollments e JOIN offerings o ON o.id=e.offering_id
               WHERE o.term_id=? AND e.requested_at >= ? GROUP BY day ORDER BY day""",
            (tid, (datetime.now().date() - timedelta(days=20)).isoformat()))]
        audit = [dict(r) for r in conn.execute(
            """SELECT a.id, a.action, a.entity, a.entity_id, a.created_at, a.detail, u.full_name AS actor
               FROM audit_events a LEFT JOIN users u ON u.id=a.actor_id
               WHERE a.action <> 'login'
               ORDER BY a.created_at DESC, a.id DESC LIMIT 8""")]
        for a in audit:
            a["detail"] = _safe_json(a["detail"])
        return {
            "term": _term_payload(term),
            "kpis": kpis,
            "departments": departments,
            "top_courses": top,
            "pressure": pressure,
            "velocity": velocity,
            "audit": audit,
        }
    finally:
        conn.close()


def admin_offerings(term_code: str | None = None, q: str = "", page: int = 1, page_size: int = 20) -> dict:
    conn = db.connect(readonly=True)
    try:
        term = _term(conn, term_code)
        where = ["o.term_id=?"]
        params: list[Any] = [term["id"]]
        if q:
            like = f"%{q.strip()}%"
            where.append("(c.code LIKE ? OR c.title LIKE ? OR u.full_name LIKE ?)")
            params += [like, like, like]
        clause = " WHERE " + " AND ".join(where)
        total = conn.execute(
            f"""SELECT COUNT(*) FROM offerings o JOIN courses c ON c.id=o.course_id
                JOIN users u ON u.id=o.instructor_id {clause}""", params).fetchone()[0]
        rows = conn.execute(
            f"""SELECT o.id, c.code AS course_code, c.title, c.credits, o.section_no, o.capacity,
                       o.enrolled_count, o.status, o.room, o.modality, u.full_name AS instructor,
                       d.code AS department, t.code AS term_code,
                       (SELECT COUNT(*) FROM enrollments e WHERE e.offering_id=o.id AND e.status='waitlisted') AS waitlisted
                FROM offerings o JOIN courses c ON c.id=o.course_id
                JOIN departments d ON d.id=c.department_id JOIN users u ON u.id=o.instructor_id
                JOIN terms t ON t.id=o.term_id {clause}
                ORDER BY c.code, o.section_no LIMIT ? OFFSET ?""",
            params + [page_size, (page - 1) * page_size]).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            item["seats_left"] = max(0, r["capacity"] - r["enrolled_count"])
            item["fill_pct"] = round(100.0 * r["enrolled_count"] / r["capacity"], 1)
            items.append(item)
        return {"term": _term_payload(term), "items": items, "total": total,
                "page": page, "pages": max(1, math.ceil(total / page_size))}
    finally:
        conn.close()


def update_offering(admin_id: int, offering_id: int, capacity: int | None, status: str | None, room: str | None) -> dict:
    conn = db.connect()
    try:
        with db.transaction(conn):
            row = conn.execute("SELECT * FROM offerings WHERE id=?", (offering_id,)).fetchone()
            if row is None:
                raise ApiError(404, "Offering not found.")
            new_capacity = int(capacity) if capacity is not None else row["capacity"]
            new_status = status if status is not None else row["status"]
            new_room = (room or row["room"]).strip()
            if new_capacity < row["enrolled_count"]:
                raise ApiError(409, "Capacity cannot be lower than the number already enrolled.")
            if new_status not in ("draft", "open", "closed", "cancelled"):
                raise ApiError(400, "Invalid section status.")
            if not new_room:
                raise ApiError(400, "Room cannot be empty.")
            conn.execute(
                "UPDATE offerings SET capacity=?, status=?, room=? WHERE id=?",
                (new_capacity, new_status, new_room, offering_id),
            )
            conn.execute(
                """INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
                   VALUES (?, 'admin_update', 'offering', ?, ?, ?)""",
                (admin_id, offering_id, _json({"capacity": new_capacity, "status": new_status, "room": new_room}), now_iso()),
            )
        return {"ok": True}
    finally:
        conn.close()


def audit_log(limit: int = 40, include_login: bool = False) -> dict:
    conn = db.connect(readonly=True)
    try:
        clause = "" if include_login else " WHERE a.action <> 'login'"
        rows = conn.execute(
            f"""SELECT a.id, a.action, a.entity, a.entity_id, a.created_at, a.detail, u.full_name AS actor, u.role
               FROM audit_events a LEFT JOIN users u ON u.id=a.actor_id
               {clause}
               ORDER BY a.created_at DESC, a.id DESC LIMIT ?""", (limit,)).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            item["detail"] = _safe_json(item["detail"])
            items.append(item)
        return {"items": items}
    finally:
        conn.close()


def instructor_workspace(user_id: int) -> dict:
    conn = db.connect(readonly=True)
    try:
        user = _user_row(conn, user_id)
        term = _term(conn)
        rows = conn.execute(
            """SELECT o.id, c.code AS course_code, c.title, c.credits, o.section_no, o.capacity,
                      o.enrolled_count, o.room, o.status,
                      (SELECT COUNT(*) FROM enrollments e WHERE e.offering_id=o.id AND e.status='waitlisted') AS waitlisted
               FROM offerings o JOIN courses c ON c.id=o.course_id
               WHERE o.instructor_id=? AND o.term_id=? ORDER BY c.code""",
            (user_id, term["id"])).fetchall()
        offerings = []
        for r in rows:
            item = dict(r)
            item["seats_left"] = max(0, r["capacity"] - r["enrolled_count"])
            item["fill_pct"] = round(100.0 * r["enrolled_count"] / r["capacity"], 1)
            item["roster"] = [dict(x) for x in conn.execute(
                """SELECT e.status, u.full_name, u.username, u.student_no, e.requested_at, e.final_grade
                   FROM enrollments e JOIN users u ON u.id=e.student_id
                   WHERE e.offering_id=? AND e.status IN ('enrolled','waitlisted')
                   ORDER BY e.status, u.full_name LIMIT 12""", (r["id"],))]
            offerings.append(item)
        return {"user": _public_user(user), "term": _term_payload(term), "offerings": offerings}
    finally:
        conn.close()
