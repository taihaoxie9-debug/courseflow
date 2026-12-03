-- Reusable read models. Views keep the API queries small and make the
-- denormalised enrolled_count auditable against the enrollment ledger.

CREATE VIEW v_offering_load AS
SELECT
    o.id                                        AS offering_id,
    o.term_id,
    o.course_id,
    o.instructor_id,
    o.capacity,
    o.enrolled_count,
    o.capacity - o.enrolled_count               AS seats_left,
    ROUND(100.0 * o.enrolled_count / o.capacity, 1) AS fill_pct,
    COALESCE(w.waitlist_count, 0)               AS waitlist_count
FROM offerings AS o
LEFT JOIN (
    SELECT offering_id, COUNT(*) AS waitlist_count
    FROM enrollments
    WHERE status = 'waitlisted'
    GROUP BY offering_id
) AS w ON w.offering_id = o.id;

CREATE VIEW v_student_term_load AS
SELECT
    e.student_id,
    o.term_id,
    COUNT(*)           AS course_count,
    SUM(c.credits)     AS credits
FROM enrollments AS e
JOIN offerings AS o ON o.id = e.offering_id
JOIN courses   AS c ON c.id = o.course_id
WHERE e.status IN ('enrolled', 'completed')
GROUP BY e.student_id, o.term_id;

CREATE VIEW v_active_enrollment AS
SELECT
    e.id,
    e.student_id,
    e.offering_id,
    e.status,
    e.requested_at,
    o.term_id,
    o.course_id,
    c.code  AS course_code,
    c.title AS course_title,
    c.credits
FROM enrollments AS e
JOIN offerings AS o ON o.id = e.offering_id
JOIN courses   AS c ON c.id = o.course_id
WHERE e.status IN ('enrolled', 'waitlisted');
