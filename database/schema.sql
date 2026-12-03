-- CourseFlow relational schema (SQLite 3.53, STRICT tables)
-- The schema is deliberately dependency-free: foreign keys, CHECK constraints,
-- partial indexes, views, and triggers do the integrity work at the engine layer.
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE departments (
    id          INTEGER PRIMARY KEY,
    code        TEXT    NOT NULL UNIQUE CHECK (length(code) BETWEEN 2 AND 8),
    name        TEXT    NOT NULL UNIQUE CHECK (length(name) BETWEEN 3 AND 80),
    college     TEXT    NOT NULL CHECK (length(college) BETWEEN 3 AND 80),
    head_name   TEXT
) STRICT;

CREATE TABLE users (
    id            INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE CHECK (length(username) BETWEEN 3 AND 40),
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('student', 'instructor', 'admin')),
    full_name     TEXT    NOT NULL CHECK (length(full_name) BETWEEN 2 AND 80),
    email         TEXT    NOT NULL UNIQUE CHECK (email LIKE '%_@_%._%'),
    department_id INTEGER REFERENCES departments (id) ON UPDATE CASCADE ON DELETE SET NULL,
    student_no    TEXT    UNIQUE CHECK (student_no IS NULL OR student_no GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    employee_no   TEXT    UNIQUE,
    cohort_year   INTEGER CHECK (cohort_year IS NULL OR cohort_year BETWEEN 2000 AND 2035),
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (role <> 'student' OR student_no IS NOT NULL),
    CHECK (role <> 'instructor' OR employee_no IS NOT NULL)
) STRICT;

CREATE TABLE terms (
    id                   INTEGER PRIMARY KEY,
    code                 TEXT    NOT NULL UNIQUE CHECK (code GLOB '[0-9][0-9][0-9][0-9]-[A-Z][A-Z]'),
    name                 TEXT    NOT NULL UNIQUE,
    starts_on            TEXT    NOT NULL,
    ends_on              TEXT    NOT NULL,
    registration_opens   TEXT    NOT NULL,
    registration_closes  TEXT    NOT NULL,
    status               TEXT    NOT NULL CHECK (status IN ('planning', 'registration', 'active', 'completed')),
    CHECK (starts_on < ends_on),
    CHECK (registration_opens < registration_closes),
    CHECK (registration_closes <= starts_on)
) STRICT;

CREATE TABLE courses (
    id            INTEGER PRIMARY KEY,
    code          TEXT    NOT NULL UNIQUE CHECK (code GLOB '[A-Z][A-Z]* [0-9][0-9][0-9][0-9]' AND length(code) BETWEEN 7 AND 9),
    title         TEXT    NOT NULL CHECK (length(title) BETWEEN 3 AND 120),
    department_id INTEGER NOT NULL REFERENCES departments (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    credits       INTEGER NOT NULL CHECK (credits BETWEEN 1 AND 6),
    level         INTEGER NOT NULL CHECK (level IN (1000, 2000, 3000, 4000, 5000)),
    description   TEXT    NOT NULL CHECK (length(description) BETWEEN 20 AND 800),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
) STRICT;

CREATE TABLE prerequisites (
    course_id       INTEGER NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    prerequisite_id INTEGER NOT NULL REFERENCES courses (id) ON DELETE RESTRICT,
    min_grade       REAL    NOT NULL DEFAULT 60.0 CHECK (min_grade BETWEEN 0 AND 100),
    PRIMARY KEY (course_id, prerequisite_id),
    CHECK (course_id <> prerequisite_id)
) WITHOUT ROWID, STRICT;

CREATE TABLE offerings (
    id             INTEGER PRIMARY KEY,
    course_id      INTEGER NOT NULL REFERENCES courses (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    term_id        INTEGER NOT NULL REFERENCES terms (id) ON UPDATE CASCADE ON DELETE CASCADE,
    instructor_id  INTEGER NOT NULL REFERENCES users (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    section_no     INTEGER NOT NULL CHECK (section_no BETWEEN 1 AND 20),
    capacity       INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 500),
    enrolled_count INTEGER NOT NULL DEFAULT 0 CHECK (enrolled_count >= 0),
    room           TEXT    NOT NULL CHECK (length(room) BETWEEN 2 AND 40),
    modality       TEXT    NOT NULL DEFAULT 'in-person' CHECK (modality IN ('in-person', 'hybrid', 'online')),
    status         TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('draft', 'open', 'closed', 'cancelled')),
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (term_id, course_id, section_no),
    CHECK (enrolled_count <= capacity)
) STRICT;

CREATE TABLE offering_meetings (
    id           INTEGER PRIMARY KEY,
    offering_id  INTEGER NOT NULL REFERENCES offerings (id) ON UPDATE CASCADE ON DELETE CASCADE,
    day_of_week  INTEGER NOT NULL CHECK (day_of_week BETWEEN 1 AND 5),
    start_minute INTEGER NOT NULL CHECK (start_minute BETWEEN 480 AND 1260),
    end_minute   INTEGER NOT NULL CHECK (end_minute BETWEEN 480 AND 1320),
    building     TEXT    NOT NULL CHECK (length(building) BETWEEN 2 AND 60),
    room         TEXT    NOT NULL CHECK (length(room) BETWEEN 2 AND 40),
    CHECK (start_minute < end_minute),
    CHECK (end_minute - start_minute BETWEEN 50 AND 180)
) STRICT;

CREATE TABLE enrollments (
    id           INTEGER PRIMARY KEY,
    student_id   INTEGER NOT NULL REFERENCES users (id) ON UPDATE CASCADE ON DELETE CASCADE,
    offering_id  INTEGER NOT NULL REFERENCES offerings (id) ON UPDATE CASCADE ON DELETE CASCADE,
    status       TEXT    NOT NULL CHECK (status IN ('enrolled', 'waitlisted', 'dropped', 'completed')),
    requested_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    decided_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    dropped_at   TEXT,
    final_grade  REAL    CHECK (final_grade IS NULL OR final_grade BETWEEN 0 AND 100),
    UNIQUE (student_id, offering_id),
    CHECK ((status = 'dropped') = (dropped_at IS NOT NULL)),
    CHECK ((status = 'completed') = (final_grade IS NOT NULL))
) STRICT;

CREATE TABLE sessions (
    token      TEXT    PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON UPDATE CASCADE ON DELETE CASCADE,
    created_at TEXT    NOT NULL,
    expires_at TEXT    NOT NULL,
    CHECK (expires_at > created_at)
) WITHOUT ROWID, STRICT;

CREATE TABLE audit_events (
    id         INTEGER PRIMARY KEY,
    actor_id   INTEGER REFERENCES users (id) ON UPDATE CASCADE ON DELETE SET NULL,
    action     TEXT    NOT NULL CHECK (action IN ('enroll', 'waitlist', 'drop', 'promote', 'promote_skip', 'login', 'admin_update')),
    entity     TEXT    NOT NULL CHECK (entity IN ('enrollment', 'offering', 'session', 'user')),
    entity_id  INTEGER,
    detail     TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(detail)),
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;
