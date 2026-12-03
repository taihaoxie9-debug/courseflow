"""Registration, scheduling, and concurrency tests against a seeded fixture."""
from __future__ import annotations

import shutil
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from server import db, service

ROOT = Path(__file__).resolve().parents[1]
DEMO_DB = ROOT / "data" / "courseflow.db"


@unittest.skipUnless(DEMO_DB.exists(), "run `python -m server.seed --scale small` first")
class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp.name) / "courseflow-test.db"
        shutil.copy(DEMO_DB, cls.db_path)
        cls.original_db = db.DB_PATH
        db.DB_PATH = cls.db_path
        cls.conn = db.connect()
        cls.conn.execute("PRAGMA foreign_keys=ON")
        cls.section = 0
        cls.demo_id = cls.conn.execute("SELECT id FROM users WHERE username='maya.chen'").fetchone()[0]
        cls.term_id = cls.conn.execute("SELECT id FROM terms WHERE code='2027-SP'").fetchone()[0]
        cls.instructor_id = cls.conn.execute("SELECT id FROM users WHERE username='a.okafor'").fetchone()[0]
        cls.students = [r[0] for r in cls.conn.execute(
            "SELECT id FROM users WHERE role='student' ORDER BY id LIMIT 200"
        )]
        cls.date_patch = patch.object(service, "today_iso", return_value="2026-12-01")
        cls.date_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.date_patch.stop()
        cls.conn.close()
        db.DB_PATH = cls.original_db
        cls.tmp.cleanup()

    # ------------------------------------------------------------------ helpers
    def make_course(self, code: str, title: str, credits: int = 3, prereq: str | None = None) -> int:
        cur = self.conn.execute(
            """INSERT INTO courses (code, title, department_id, credits, level, description)
               VALUES (?, ?, 1, ?, 1000, 'Synthetic course used by the automated registration test suite.')""",
            (code, title, credits),
        )
        cid = cur.lastrowid
        if prereq:
            pid = self.conn.execute("SELECT id FROM courses WHERE code=?", (prereq,)).fetchone()[0]
            self.conn.execute("INSERT INTO prerequisites (course_id, prerequisite_id, min_grade) VALUES (?,?,60)", (cid, pid))
        return cid

    def make_offering(self, course_id: int, capacity: int = 10, meetings: list[tuple] | None = None,
                      term_id: int | None = None) -> int:
        self.section += 1
        oid = self.conn.execute(
            """INSERT INTO offerings (course_id, term_id, instructor_id, section_no, capacity, enrolled_count, room, status)
               VALUES (?, ?, ?, ?, ?, 0, 'Test Hall 101', 'open')""",
            (course_id, term_id or self.term_id, self.instructor_id, self.section, capacity),
        ).lastrowid
        for day, start, end in meetings or []:
            self.conn.execute(
                """INSERT INTO offering_meetings (offering_id, day_of_week, start_minute, end_minute, building, room)
                   VALUES (?, ?, ?, ?, 'Test Hall', '101')""",
                (oid, day, start, end),
            )
        return oid

    def clear_current_enrollments(self, student_id: int):
        self.conn.execute(
            """DELETE FROM enrollments WHERE student_id=? AND offering_id IN
               (SELECT id FROM offerings WHERE term_id=?)""",
            (student_id, self.term_id),
        )
        self.conn.execute(
            """UPDATE offerings SET enrolled_count=(
                 SELECT COUNT(*) FROM enrollments e WHERE e.offering_id=offerings.id AND e.status='enrolled'
               ) WHERE term_id=?""", (self.term_id,))

    def student_without_current_load(self) -> int:
        row = self.conn.execute(
            """SELECT u.id FROM users u WHERE u.role='student' AND NOT EXISTS (
                 SELECT 1 FROM enrollments e JOIN offerings o ON o.id=e.offering_id
                 WHERE e.student_id=u.id AND o.term_id=? AND e.status='enrolled'
               ) ORDER BY u.id LIMIT 1""",
            (self.term_id,),
        ).fetchone()
        return row[0]

    def statuses(self, offering_id: int) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT status, COUNT(*) n FROM enrollments WHERE offering_id=? GROUP BY status", (offering_id,)
        ).fetchall()
        return {r["status"]: r["n"] for r in rows}

    # ------------------------------------------------------------------ tests
    def test_enroll_and_drop_are_atomic_and_audited(self):
        cid = self.make_course("TEST 1001", "Registration Mechanics")
        oid = self.make_offering(cid, capacity=1)
        sid = self.student_without_current_load()
        result = service.register(sid, oid)
        self.assertEqual(result["status"], "enrolled")
        self.assertEqual(self.statuses(oid), {"enrolled": 1})
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 1)
        audit = self.conn.execute(
            "SELECT action FROM audit_events WHERE entity='enrollment' AND entity_id=(SELECT id FROM enrollments WHERE offering_id=? AND student_id=?)",
            (oid, sid),
        ).fetchone()
        self.assertEqual(audit["action"], "enroll")
        with self.assertRaises(service.ApiError):
            service.register(sid, oid)
        dropped = service.drop(sid, oid)
        self.assertEqual(dropped["status"], "dropped")
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 0)

    def test_waitlist_is_fifo_and_promotes_on_drop(self):
        cid = self.make_course("TEST 1002", "Waitlist Mechanics")
        oid = self.make_offering(cid, capacity=1)
        students = self.students[:4]
        for sid in students:
            self.clear_current_enrollments(sid)
        first = service.register(students[0], oid)
        second = service.register(students[1], oid)
        third = service.register(students[2], oid)
        self.assertEqual(first["status"], "enrolled")
        self.assertEqual(second["status"], "waitlisted")
        self.assertEqual(third["status"], "waitlisted")
        self.assertEqual(self.statuses(oid), {"enrolled": 1, "waitlisted": 2})
        promoted = service.drop(students[0], oid)
        self.assertEqual(promoted["status"], "dropped")
        self.assertIsNotNone(promoted["promoted"])
        self.assertEqual(promoted["promoted"]["student_id"], students[1])
        self.assertEqual(self.statuses(oid), {"enrolled": 1, "waitlisted": 1, "dropped": 1})
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 1)

    def test_prerequisite_is_enforced(self):
        self.make_course("TEST 1003", "Prerequisite Foundations")
        cid = self.make_course("TEST 1004", "Prerequisite Capstone", prereq="TEST 1003")
        oid = self.make_offering(cid)
        sid = self.student_without_current_load()
        self.clear_current_enrollments(sid)
        with self.assertRaisesRegex(service.ApiError, "Prerequisite"):
            service.register(sid, oid)
        # A completed prerequisite unlocks the course.
        base_cid = self.conn.execute("SELECT id FROM courses WHERE code='TEST 1003'").fetchone()[0]
        hist_term = self.conn.execute("SELECT id FROM terms WHERE code='2026-SP'").fetchone()[0]
        hist_offering = self.make_offering(base_cid, capacity=10, term_id=hist_term)
        self.conn.execute(
            """INSERT INTO enrollments (student_id, offering_id, status, requested_at, decided_at, final_grade)
               VALUES (?, ?, 'completed', '2026-01-10T09:00:00', '2026-05-01T09:00:00', 85)""",
            (sid, hist_offering),
        )
        self.assertEqual(service.register(sid, oid)["status"], "enrolled")

    def test_time_conflict_is_enforced(self):
        cid_a = self.make_course("TEST 1005", "Schedule Conflict A")
        cid_b = self.make_course("TEST 1006", "Schedule Conflict B")
        oid_a = self.make_offering(cid_a, capacity=10, meetings=[(1, 600, 650)])
        oid_b = self.make_offering(cid_b, capacity=10, meetings=[(1, 620, 690)])
        sid = self.student_without_current_load()
        self.clear_current_enrollments(sid)
        service.register(sid, oid_a)
        with self.assertRaisesRegex(service.ApiError, "Time conflict"):
            service.register(sid, oid_b)

    def test_credit_limit_is_enforced(self):
        cid = self.make_course("TEST 1007", "Credit Limit Lab", credits=3)
        oid = self.make_offering(cid)
        sid = self.student_without_current_load()
        self.clear_current_enrollments(sid)
        with patch.object(service, "CREDIT_LIMIT", 3):
            self.assertEqual(service.register(sid, oid)["status"], "enrolled")
            cid2 = self.make_course("TEST 1008", "Credit Limit Overflow", credits=1)
            oid2 = self.make_offering(cid2)
            with self.assertRaisesRegex(service.ApiError, "credit limit"):
                service.register(sid, oid2)

    def test_same_student_double_click_is_idempotent(self):
        cid = self.make_course("TEST 1009", "Double Click Lab")
        oid = self.make_offering(cid, capacity=5)
        sid = self.student_without_current_load()
        self.clear_current_enrollments(sid)
        barrier = threading.Barrier(16)
        results = []
        lock = threading.Lock()

        def attempt():
            barrier.wait()
            try:
                value = service.register(sid, oid)
                with lock:
                    results.append(("ok", value["status"]))
            except service.ApiError as exc:
                with lock:
                    results.append(("err", exc.message))

        threads = [threading.Thread(target=attempt) for _ in range(16)]
        with patch.object(service, "CREDIT_LIMIT", 99):
            for t in threads: t.start()
            for t in threads: t.join()
        enrolled = [r for r in results if r == ("ok", "enrolled")]
        self.assertEqual(len(enrolled), 1, results)
        self.assertEqual(self.statuses(oid), {"enrolled": 1})
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 1)

    def test_last_seat_under_concurrency(self):
        cid = self.make_course("TEST 1010", "Last Seat Concurrency")
        oid = self.make_offering(cid, capacity=1)
        students = self.students[:24]
        for sid in students:
            self.clear_current_enrollments(sid)
        barrier = threading.Barrier(len(students))
        results = []
        lock = threading.Lock()

        def attempt(sid):
            barrier.wait()
            try:
                value = service.register(sid, oid)
                with lock:
                    results.append(("ok", value["status"], sid))
            except service.ApiError as exc:
                with lock:
                    results.append(("err", exc.message, sid))

        threads = [threading.Thread(target=attempt, args=(sid,)) for sid in students]
        with patch.object(service, "CREDIT_LIMIT", 99):
            for t in threads: t.start()
            for t in threads: t.join()
        enrolled = [r for r in results if r[:2] == ("ok", "enrolled")]
        waitlisted = [r for r in results if r[:2] == ("ok", "waitlisted")]
        errors = [r for r in results if r[0] == "err"]
        self.assertEqual(len(enrolled), 1, results)
        self.assertEqual(len(waitlisted), 23, results)
        self.assertEqual(errors, [], results)
        self.assertEqual(self.statuses(oid), {"enrolled": 1, "waitlisted": 23})
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 1)
        # Dropping the winner promotes exactly one waitlisted student; capacity stays full.
        service.drop(enrolled[0][2], oid)
        self.assertEqual(self.statuses(oid), {"enrolled": 1, "waitlisted": 22, "dropped": 1})
        self.assertEqual(self.conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (oid,)).fetchone()[0], 1)


class IntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DEMO_DB.exists():
            raise unittest.SkipTest("demo database missing")
        cls.conn = sqlite3.connect(DEMO_DB)
        cls.conn.row_factory = sqlite3.Row
        cls.conn.execute("PRAGMA foreign_keys=ON")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_foreign_keys_and_ledger(self):
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        mismatches = self.conn.execute(
            """SELECT COUNT(*) FROM offerings o WHERE o.enrolled_count !=
               (SELECT COUNT(*) FROM enrollments e WHERE e.offering_id=o.id AND e.status='enrolled')"""
        ).fetchone()[0]
        self.assertEqual(mismatches, 0)
        over = self.conn.execute("SELECT COUNT(*) FROM offerings WHERE enrolled_count > capacity").fetchone()[0]
        self.assertEqual(over, 0)

    def test_views_return_consistent_load(self):
        rows = self.conn.execute(
            "SELECT offering_id, capacity, enrolled_count, seats_left, waitlist_count FROM v_offering_load LIMIT 20"
        ).fetchall()
        for row in rows:
            self.assertEqual(row["seats_left"], row["capacity"] - row["enrolled_count"])
            self.assertGreaterEqual(row["seats_left"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
