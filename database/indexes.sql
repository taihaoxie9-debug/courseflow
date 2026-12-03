-- Secondary, composite, covering, and partial indexes added by the optimisation pass.
-- Unique constraints in schema.sql already create the engine's uniqueness indexes.

CREATE INDEX idx_users_role_dept
    ON users (role, department_id);

CREATE INDEX idx_courses_dept_code
    ON courses (department_id, code);

CREATE INDEX idx_terms_status_window
    ON terms (status, registration_opens, registration_closes);

CREATE INDEX idx_offerings_term_status
    ON offerings (term_id, status, course_id, instructor_id);

CREATE INDEX idx_offerings_course_term
    ON offerings (course_id, term_id, section_no);

CREATE INDEX idx_offerings_instructor_term
    ON offerings (instructor_id, term_id, status);

CREATE INDEX idx_meetings_offering_day
    ON offering_meetings (offering_id, day_of_week, start_minute, end_minute);

CREATE INDEX idx_enrollments_student_status
    ON enrollments (student_id, status, offering_id);

CREATE INDEX idx_enrollments_offering_status
    ON enrollments (offering_id, status, requested_at);

CREATE INDEX idx_enrollments_requested
    ON enrollments (requested_at)
    WHERE status IN ('enrolled', 'waitlisted');

CREATE INDEX idx_enrollments_waitlist
    ON enrollments (offering_id, requested_at)
    WHERE status = 'waitlisted';

CREATE INDEX idx_audit_entity
    ON audit_events (entity, entity_id, created_at DESC);

CREATE INDEX idx_audit_actor
    ON audit_events (actor_id, created_at DESC);

CREATE INDEX idx_sessions_user
    ON sessions (user_id, expires_at);
