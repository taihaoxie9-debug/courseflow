"""Seat-capacity stress test: concurrent last-seat registration on SQLite.

The test uses BEGIN IMMEDIATE write transactions plus a conditional
`enrolled_count < capacity` update. It reports whether any round oversold, how
many requests were waitlisted, and end-to-end latency percentiles.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import statistics
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from server import db, service

ROOT = Path(__file__).resolve().parents[1]


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[index]


def setup(path: Path) -> tuple[int, int, list[int]]:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    term_id = conn.execute("SELECT id FROM terms WHERE code='2027-SP'").fetchone()[0]
    instructor_id = conn.execute("SELECT id FROM users WHERE username='a.okafor'").fetchone()[0]
    course_id = conn.execute(
        """INSERT INTO courses (code, title, department_id, credits, level, description)
           VALUES ('CONC 1000', 'Concurrency Stress Seminar', 1, 1, 1000,
                   'Dedicated section used by the seat-capacity stress test.')"""
    ).lastrowid
    # A dedicated section with no meetings and no prerequisites keeps the stress
    # test focused on the seat counter and the enrollment insert.
    offering_id = conn.execute(
        """INSERT INTO offerings (course_id, term_id, instructor_id, section_no, capacity, enrolled_count, room, status)
           VALUES (?, ?, ?, 20, 1, 0, 'Stress Lab 1', 'open')""",
        (course_id, term_id, instructor_id),
    ).lastrowid
    students = [row[0] for row in conn.execute(
        "SELECT id FROM users WHERE role='student' AND id <> (SELECT id FROM users WHERE username='maya.chen') ORDER BY id LIMIT 64"
    )]
    conn.commit()
    conn.close()
    return term_id, offering_id, students


def reset(path: Path, offering_id: int) -> None:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    ids = [r[0] for r in conn.execute("SELECT id FROM enrollments WHERE offering_id=?", (offering_id,))]
    if ids:
        conn.execute(
            f"DELETE FROM audit_events WHERE entity='enrollment' AND entity_id IN ({','.join('?' * len(ids))})",
            ids,
        )
    conn.execute("DELETE FROM enrollments WHERE offering_id=?", (offering_id,))
    conn.execute("UPDATE offerings SET enrolled_count=0, capacity=1 WHERE id=?", (offering_id,))
    conn.commit()
    conn.close()


def run_round(path: Path, offering_id: int, students: list[int]) -> dict:
    barrier = threading.Barrier(len(students))
    results = []
    latencies = []
    lock = threading.Lock()

    def attempt(student_id: int):
        barrier.wait()
        start = time.perf_counter_ns()
        try:
            value = service.register(student_id, offering_id)
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            with lock:
                results.append((value["status"], student_id))
                latencies.append(elapsed)
        except Exception as exc:  # noqa: BLE001 - the stress report records the error
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            with lock:
                results.append(("error", f"{type(exc).__name__}: {exc}"))
                latencies.append(elapsed)

    threads = [threading.Thread(target=attempt, args=(sid,)) for sid in students]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    enrolled = [sid for status, sid in results if status == "enrolled"]
    waitlisted = [sid for status, sid in results if status == "waitlisted"]
    errors = [msg for status, msg in results if status == "error"]
    conn = sqlite3.connect(path)
    counter = conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (offering_id,)).fetchone()[0]
    ledger = conn.execute("SELECT COUNT(*) FROM enrollments WHERE offering_id=? AND status='enrolled'", (offering_id,)).fetchone()[0]
    conn.close()
    promoted = None
    promotion_ok = None
    if enrolled:
        drop_result = service.drop(enrolled[0], offering_id)
        promoted = drop_result["promoted"]
        conn = sqlite3.connect(path)
        after = conn.execute("SELECT enrolled_count FROM offerings WHERE id=?", (offering_id,)).fetchone()[0]
        promoted_row = conn.execute(
            "SELECT status FROM enrollments WHERE offering_id=? AND student_id=?",
            (offering_id, promoted["student_id"] if promoted else -1),
        ).fetchone()
        conn.close()
        promotion_ok = bool(promoted and after == 1 and promoted_row and promoted_row[0] == "enrolled")
    return {
        "enrolled": len(enrolled),
        "waitlisted": len(waitlisted),
        "errors": errors,
        "counter": counter,
        "ledger": ledger,
        "oversold": counter > 1 or ledger > 1,
        "promotion_ok": promotion_ok,
        "latency_ms": latencies,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="CourseFlow concurrency stress test")
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--threads", type=int, default=32)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "concurrency.json")
    args = parser.parse_args(argv)

    source = ROOT / "data" / "courseflow.db"
    if not source.exists():
        print("demo database missing; run server.seed first")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "concurrency.db"
        shutil.copy(source, path)
        original_db = db.DB_PATH
        db.DB_PATH = path
        service.CREDIT_LIMIT = 99  # stress the seat counter, not the credit ceiling
        date_patch = patch.object(service, "today_iso", return_value="2026-12-01")
        date_patch.start()
        term_id, offering_id, students = setup(path)
        students = students[: max(2, args.threads)]
        rounds = []
        try:
            for index in range(args.rounds):
                reset(path, offering_id)
                round_result = run_round(path, offering_id, students)
                rounds.append(round_result)
                print(f"round {index + 1:02d}: enrolled={round_result['enrolled']} waitlisted={round_result['waitlisted']} "
                      f"counter={round_result['counter']} errors={len(round_result['errors'])} "
                      f"promotion={round_result['promotion_ok']}")
        finally:
            date_patch.stop()
            db.DB_PATH = original_db

    latencies = [x for r in rounds for x in r["latency_ms"]]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database": "SQLite " + sqlite3.sqlite_version,
        "protocol": f"{args.rounds} rounds x {len(students)} concurrent threads for one seat; BEGIN IMMEDIATE + conditional counter update",
        "rounds": args.rounds,
        "threads": len(students),
        "total_requests": len(latencies),
        "outcomes": {
            "enrolled": sum(r["enrolled"] for r in rounds),
            "waitlisted": sum(r["waitlisted"] for r in rounds),
            "errors": sum(len(r["errors"]) for r in rounds),
        },
        "oversold_rounds": sum(1 for r in rounds if r["oversold"]),
        "promotion_failures": sum(1 for r in rounds if not r["promotion_ok"]),
        "latency_ms": {
            "median": round(statistics.median(latencies), 2),
            "p95": round(percentile(latencies, 95), 2),
            "p99": round(percentile(latencies, 99), 2),
            "max": round(max(latencies), 2),
            "mean": round(statistics.mean(latencies), 2),
        },
        "round_details": [{k: v for k, v in r.items() if k != "latency_ms"} for r in rounds],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "round_details"}, indent=2))
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
