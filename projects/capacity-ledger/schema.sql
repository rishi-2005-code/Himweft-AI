PRAGMA journal_mode = WAL;
BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS capacity (
    resource TEXT PRIMARY KEY NOT NULL,
    total INTEGER NOT NULL CHECK(total > 0)
);
CREATE TABLE IF NOT EXISTS bookings (
    request_id TEXT PRIMARY KEY NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('HELD','CONFIRMED','RELEASED','EXPIRED','DECLINED')),
    ttl INTEGER NOT NULL CHECK(ttl > 0),
    expires_at INTEGER NOT NULL,
    changed_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS due_holds ON bookings(expires_at) WHERE state='HELD';
CREATE TABLE IF NOT EXISTS items (
    request_id TEXT NOT NULL REFERENCES bookings,
    resource TEXT NOT NULL REFERENCES capacity,
    qty INTEGER NOT NULL CHECK(qty > 0),
    PRIMARY KEY (request_id, resource)
);
CREATE INDEX IF NOT EXISTS by_resource ON items(resource, request_id);
CREATE VIEW IF NOT EXISTS availability AS
WITH counts AS (
    SELECT c.resource, c.total,
           SUM(CASE WHEN b.state='HELD' THEN i.qty ELSE 0 END) AS held,
           SUM(CASE WHEN b.state='CONFIRMED' THEN i.qty ELSE 0 END) AS confirmed
    FROM capacity AS c
    LEFT JOIN items AS i USING (resource)
    LEFT JOIN bookings AS b USING (request_id)
    GROUP BY c.resource, c.total
)
SELECT *, total - held - confirmed AS free FROM counts;

-- Append events in the same transaction as the booking. A reader advances
-- its own cursor only after handling the event successfully.
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL REFERENCES bookings,
    state TEXT NOT NULL,
    at INTEGER NOT NULL,
    UNIQUE (request_id, state)
);
CREATE TRIGGER IF NOT EXISTS first_event AFTER INSERT ON bookings
BEGIN
    INSERT INTO events(request_id,state,at) VALUES(NEW.request_id, NEW.state, NEW.changed_at);
END;
CREATE TRIGGER IF NOT EXISTS guard_state BEFORE UPDATE OF state ON bookings
WHEN NOT ((OLD.state='HELD' AND NEW.state IN ('CONFIRMED','RELEASED','EXPIRED'))
          OR (OLD.state='CONFIRMED' AND NEW.state='RELEASED'))
BEGIN
    SELECT RAISE(ABORT,'illegal booking transition');
END;
CREATE TRIGGER IF NOT EXISTS state_event AFTER UPDATE OF state ON bookings
BEGIN
    INSERT INTO events(request_id,state,at) VALUES(NEW.request_id, NEW.state, NEW.changed_at);
END;
COMMIT;
