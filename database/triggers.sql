-- Engine-enforced guards and an append-only audit trail.
-- The application also writes business-level audit rows; these triggers make the
-- enrollment ledger tamper-evident even if a future client forgets to log.

CREATE TRIGGER trg_enrollment_capacity_guard_insert
BEFORE INSERT ON enrollments
WHEN NEW.status = 'enrolled'
 AND (SELECT enrolled_count >= capacity FROM offerings WHERE id = NEW.offering_id)
BEGIN
    SELECT RAISE(ABORT, 'offering is at capacity');
END;

CREATE TRIGGER trg_enrollment_capacity_guard_update
BEFORE UPDATE OF status ON enrollments
WHEN NEW.status = 'enrolled'
 AND OLD.status <> 'enrolled'
 AND (SELECT enrolled_count >= capacity FROM offerings WHERE id = NEW.offering_id)
BEGIN
    SELECT RAISE(ABORT, 'offering is at capacity');
END;

CREATE TRIGGER trg_enrollment_audit_insert
AFTER INSERT ON enrollments
BEGIN
    INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
    VALUES (
        NEW.student_id,
        CASE NEW.status WHEN 'waitlisted' THEN 'waitlist' ELSE 'enroll' END,
        'enrollment',
        NEW.id,
        json_object('offering_id', NEW.offering_id, 'status', NEW.status, 'origin', 'trigger'),
        NEW.requested_at
    );
END;

CREATE TRIGGER trg_enrollment_audit_update
AFTER UPDATE OF status ON enrollments
WHEN OLD.status <> NEW.status
BEGIN
    INSERT INTO audit_events (actor_id, action, entity, entity_id, detail, created_at)
    VALUES (
        NEW.student_id,
        CASE
            WHEN NEW.status = 'dropped' THEN 'drop'
            WHEN NEW.status = 'enrolled' AND OLD.status = 'waitlisted' THEN 'promote'
            WHEN NEW.status = 'enrolled' AND OLD.status = 'dropped' THEN 'enroll'
            ELSE 'admin_update'
        END,
        'enrollment',
        NEW.id,
        json_object('offering_id', NEW.offering_id, 'from', OLD.status, 'to', NEW.status, 'origin', 'trigger'),
        NEW.decided_at
    );
END;
