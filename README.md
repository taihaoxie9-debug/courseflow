# CourseFlow — Course Registration & Academic Analytics

Course 5003 · Database Systems · Track 1 group project  
**Group:** Shi Chendi, Xie Taihao, Liu Yaoming.

A self-contained, **simulated** university course registration platform with a relational SQLite database, a Python HTTP service, and an HTML/CSS/JavaScript frontend. All demo records are synthetic; this app does not connect to any university registration system.

![CourseFlow student dashboard](docs/figures/fig-dashboard.png)

## Features

- **Student:** course catalogue, search, timetable, prerequisites, enrollment, FIFO waitlist, drop, transcript and GPA.
- **Instructor:** assigned sections, fill rates, waiting lists and roster previews.
- **Registrar:** department demand, utilization, course capacity and status changes, audit trail.
- **Database:** primary/foreign keys, unique and CHECK constraints, triggers, views, composite/partial indexes and a transactional seat allocation path.

## Technology

| Layer | Implementation |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript (no build step) |
| Server | Python 3.12+ standard-library HTTP server |
| Database | SQLite (STRICT tables, WAL mode) |
| Authentication | PBKDF2 password hashes, server-side sessions, HttpOnly cookie; demonstration only |
| Tests | Python `unittest`; benchmark and concurrency scripts |

No external runtime packages are needed for the main application.

## Quick start

From the repository root:

```bash
python -m server.seed --scale small --out data/courseflow.db
python -m server.app --port 8770
```

Then open <http://127.0.0.1:8770/?demo=student#/dashboard>.

Local **demonstration accounts** (not production credentials):

| Role | Username | Password |
|---|---|---|
| Student | `maya.chen` | `courseflow` |
| Instructor | `a.okafor` | `courseflow` |
| Registrar | `registrar` | `courseflow` |

The optional `?demo=student|instructor|admin` parameter signs in an illustrative user for recording the demo.

## Verification

```bash
python -m unittest tests.test_registration -v
python -m server.benchmark --runs 5 --out docs/benchmarks.json
python -m server.concurrency_test --rounds 20 --threads 32
```

The unit tests require the seeded `data/courseflow.db` database from the quick-start step. They run on a temporary copy. Database files are not committed; the seed command reconstructs them.

Evidence files from the group experiments are included in [`docs/benchmarks.json`](docs/benchmarks.json), [`docs/concurrency.json`](docs/concurrency.json) and [`docs/query-samples.json`](docs/query-samples.json). These records report runs on the original project environment; they may vary on other hardware. A new run overwrites the specified evidence file.

- Reported large-data scale: **411,974 total rows**, of which **337,737** are enrollment records.
- Reported concurrency experiment: **20 rounds × 32 simultaneous requests**, with **no oversold rounds** and **20/20 waitlist promotions**.
- Some queries improve substantially with the chosen indexes; the experimental controls and planner regressions are described in the technical report.

## Repository structure

```text
database/    Relational schema, views, triggers and index DDL
server/      API, request routing, business rules, seeding and evaluation
web/         Single-page frontend
 tests/      Unit tests (registration, integrity, waitlist, conflict checks)
 tools/      Query sampling, charts and presentation support
 docs/       Saved benchmark evidence and diagrams/screenshots
```

The **main project PDF, supplemental technical report and 5–8 minute demonstration video** are distributed separately with the course submission, rather than checked into this source-code repository. The course report contains the video-sharing URL.

## Design notes and limitations

- Registration uses `BEGIN IMMEDIATE`, a conditional seat-counter update, uniqueness checks and database triggers to prevent overselling within this local SQLite demonstration.
- The persistent `offerings.enrolled_count` is a deliberate denormalized aggregate; enrollment records remain the underlying ledger.
- Prerequisite, time clash and credit-ceiling rules are enforced by application logic and tested.
- SQLite's single-writer architecture limits throughput under heavy concurrency. The demo authentication deliberately omits some production protections (such as MFA, CSRF tokens and rate limiting); do not deploy it as a public student service.
- All data is synthetic. No real university API or private student records are used.

## Repository

Public source repository: <https://github.com/taihaoxie9-debug/courseflow>

## License

MIT — see [LICENSE](LICENSE).
