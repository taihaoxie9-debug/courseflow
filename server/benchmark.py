"""Reproducible query benchmarks: identical SQL against indexed and no-index databases.

Usage:
    python -m server.benchmark --runs 5 --out docs/benchmarks.json

The no-index baseline still has PRIMARY KEY / UNIQUE indexes; it omits the
secondary, composite, covering, and partial indexes in database/indexes.sql.
SQLite's automatic index planner is disabled in both modes so the comparison
isolates the explicit index strategy.
"""
from __future__ import annotations

import argparse
import json
import platform
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

QUERIES = {
    "Q1": {
        "label": "Student weekly schedule",
        "sql": """SELECT c.code, c.title, m.day_of_week, m.start_minute, m.end_minute
                  FROM enrollments e
                  JOIN offerings o ON o.id = e.offering_id
                  JOIN courses c ON c.id = o.course_id
                  JOIN offering_meetings m ON m.offering_id = o.id
                  WHERE e.student_id = ? AND e.status = 'enrolled' AND o.term_id = ?
                  ORDER BY m.day_of_week, m.start_minute""",
    },
    "Q2": {
        "label": "Department catalog page + live waitlist",
        "sql": """SELECT o.id, c.code, c.title, u.full_name, o.capacity, o.enrolled_count,
                         (SELECT COUNT(*) FROM enrollments e
                          WHERE e.offering_id = o.id AND e.status = 'waitlisted') AS waitlisted
                  FROM offerings o
                  JOIN courses c ON c.id = o.course_id
                  JOIN users u ON u.id = o.instructor_id
                  WHERE o.term_id = ? AND o.status = 'open' AND c.department_id = ?
                  ORDER BY c.code, o.section_no
                  LIMIT 20""",
    },
    "Q3": {
        "label": "Registration velocity by day",
        "sql": """SELECT substr(e.requested_at, 1, 10) AS day, COUNT(*) AS requests
                  FROM enrollments e
                  JOIN offerings o ON o.id = e.offering_id
                  WHERE o.term_id = ? AND e.requested_at >= ?
                    AND e.status IN ('enrolled', 'waitlisted')
                  GROUP BY day ORDER BY day""",
    },
    "Q4": {
        "label": "Department demand / fill rate",
        "sql": """WITH load AS (
                     SELECT offering_id, COUNT(*) AS enrolled
                     FROM enrollments WHERE status = 'enrolled' GROUP BY offering_id
                  )
                  SELECT d.code, d.name, COUNT(*) AS sections, SUM(o.capacity) AS seats,
                         SUM(o.enrolled_count) AS enrolled, SUM(COALESCE(l.enrolled, 0)) AS ledger
                  FROM departments d
                  JOIN courses c ON c.department_id = d.id
                  JOIN offerings o ON o.course_id = c.id
                  LEFT JOIN load l ON l.offering_id = o.id
                  WHERE o.term_id = ?
                  GROUP BY d.id ORDER BY enrolled DESC""",
    },
    "Q5": {
        "label": "Waitlist pressure (partial index)",
        "sql": """SELECT c.code, c.title, COUNT(*) AS waiting
                  FROM enrollments e
                  JOIN offerings o ON o.id = e.offering_id
                  JOIN courses c ON c.id = o.course_id
                  WHERE o.term_id = ? AND e.status = 'waitlisted'
                  GROUP BY c.id ORDER BY waiting DESC, c.code LIMIT 10""",
    },
    "Q6": {
        "label": "Instructor workload",
        "sql": """SELECT u.full_name, COUNT(*) AS sections, SUM(o.enrolled_count) AS students
                  FROM users u
                  JOIN offerings o ON o.instructor_id = u.id
                  WHERE o.term_id = ?
                  GROUP BY u.id ORDER BY students DESC, u.full_name LIMIT 12""",
    },
    "Q7": {
        "label": "Enrollment audit trail",
        "sql": """SELECT a.id, a.action, a.created_at
                  FROM audit_events a
                  WHERE a.entity = 'enrollment' AND a.entity_id = ?
                  ORDER BY a.created_at DESC, a.id DESC LIMIT 20""",
    },
    "Q8": {
        "label": "Student active enrollment lookup",
        "sql": """SELECT e.status, c.code, c.credits
                  FROM enrollments e
                  JOIN offerings o ON o.id = e.offering_id
                  JOIN courses c ON c.id = o.course_id
                  WHERE e.student_id = ? AND o.term_id = ?
                    AND e.status IN ('enrolled', 'waitlisted')
                  ORDER BY c.code""",
    },
}


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    conn.execute("PRAGMA automatic_index = OFF")
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA cache_size = -200000")
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn


def params_for(conn: sqlite3.Connection, query_id: str) -> list:
    term_id = conn.execute("SELECT id FROM terms WHERE code='2027-SP'").fetchone()[0]
    student_id = conn.execute("SELECT id FROM users WHERE username='maya.chen'").fetchone()[0]
    dept_id = conn.execute("SELECT id FROM departments WHERE code='CS'").fetchone()[0]
    if query_id in ("Q1", "Q8"):
        return [student_id, term_id]
    if query_id == "Q2":
        return [term_id, dept_id]
    if query_id == "Q3":
        return [term_id, "2026-11-01"]
    if query_id in ("Q4", "Q5", "Q6"):
        return [term_id]
    if query_id == "Q7":
        row = conn.execute("SELECT entity_id FROM audit_events WHERE entity='enrollment' LIMIT 1").fetchone()
        return [row[0] if row else 1]
    raise KeyError(query_id)


def timed(conn: sqlite3.Connection, sql: str, params: list, runs: int) -> dict:
    # One untimed warm-up, then `runs` consecutive timed executions.
    conn.execute(sql, params).fetchall()
    samples = []
    for _ in range(runs):
        start = time.perf_counter_ns()
        rows = conn.execute(sql, params).fetchall()
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
    plan = [row["detail"] for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]
    return {
        "median_ms": round(statistics.median(samples), 3),
        "mean_ms": round(statistics.mean(samples), 3),
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
        "samples_ms": [round(x, 3) for x in samples],
        "rows": len(rows),
        "plan": plan,
    }


def run_scale(scale: str, indexed_path: Path, noidx_path: Path, runs: int, query_ids: list[str]) -> dict:
    result = {"indexed_db": str(indexed_path.relative_to(ROOT)), "noindex_db": str(noidx_path.relative_to(ROOT))}
    conn_i = connect(indexed_path)
    conn_n = connect(noidx_path)
    try:
        result["rows"] = conn_i.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0]
        result["total_rows"] = sum(
            conn_i.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ["departments", "users", "terms", "courses", "prerequisites", "offerings",
                      "offering_meetings", "enrollments", "sessions", "audit_events"]
        )
        result["queries"] = {}
        for qid in query_ids:
            spec = QUERIES[qid]
            p_i = params_for(conn_i, qid)
            p_n = params_for(conn_n, qid)
            indexed = timed(conn_i, spec["sql"], p_i, runs)
            noidx = timed(conn_n, spec["sql"], p_n, runs)
            speedup = noidx["median_ms"] / indexed["median_ms"] if indexed["median_ms"] else float("inf")
            result["queries"][qid] = {
                "label": spec["label"],
                "indexed": indexed,
                "no_index": noidx,
                "speedup": round(speedup, 2),
            }
            print(f"  {qid} {spec['label']:<42s} {noidx['median_ms']:>9.3f} -> {indexed['median_ms']:>8.3f} ms  {speedup:6.2f}x")
    finally:
        conn_i.close()
        conn_n.close()
    return result


def cpu_label() -> str:
    import os
    return os.environ.get("PROCESSOR_IDENTIFIER", platform.processor() or "unknown CPU")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run CourseFlow query benchmarks")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--scales", default="small,medium,large")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "benchmarks.json")
    parser.add_argument("--queries", default="Q1,Q2,Q3,Q4,Q5,Q6,Q7,Q8")
    args = parser.parse_args(argv)
    paths = {
        "small": (ROOT / "data/courseflow.db", ROOT / "data/courseflow-noidx.db"),
        "medium": (ROOT / "data/bench_medium.db", ROOT / "data/bench_medium_noidx.db"),
        "large": (ROOT / "data/bench_large.db", ROOT / "data/bench_large_noidx.db"),
    }
    query_ids = [q.strip() for q in args.queries.split(",") if q.strip()]
    scales = [s.strip() for s in args.scales.split(",") if s.strip()]
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "sqlite": sqlite3.sqlite_version,
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": cpu_label(),
            "protocol": f"1 warm-up + {args.runs} timed runs; median reported; automatic_index=OFF",
        },
        "scales": {},
    }
    for scale in scales:
        indexed, noidx = paths[scale]
        if not indexed.exists() or not noidx.exists():
            print(f"[skip] missing {scale} databases", file=sys.stderr)
            continue
        print(f"[benchmark] {scale}: {indexed.name} vs {noidx.name}")
        output["scales"][scale] = run_scale(scale, indexed, noidx, args.runs, query_ids)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nWrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
