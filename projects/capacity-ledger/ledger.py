"""All-or-nothing holds on a shared pool for a single planning period."""

import re
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path


class KeyConflict(ValueError):
    """A request identifier was reused with a different payload."""


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("expected a 1..64 character identifier")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"expected an integer between {low} and {high}")
    return value


def quantities(values):
    if type(values) is not dict or not 1 <= len(values) <= 100:
        raise ValueError("supply 1..100 resource quantities")
    return {identifier(k): integer(v, 1, 1_000_000) for k, v in values.items()}


class Ledger:
    def __init__(self, path, clock=time.time):
        self.path = Path(path)
        self.clock = clock
        with closing(self._connect()) as db:
            db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    def _connect(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    @contextmanager
    def _transaction(self):
        # Acquire the writer lock before reading the clock or availability.
        # This prevents two clients from both seeing the same free units.
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                now = int(self.clock())
                db.execute(
                    "UPDATE bookings SET state='EXPIRED',changed_at=? "
                    "WHERE state='HELD' AND expires_at<=?", (now, now)
                )
                yield db, now
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def provision(self, resources):
        amounts = quantities(resources)
        with self._transaction() as (db, _):
            for name, total in amounts.items():
                db.execute("INSERT OR IGNORE INTO capacity VALUES(?,?)", (name, total))
                row = db.execute("SELECT total FROM capacity WHERE resource=?", (name,)).fetchone()
                if row["total"] != total:
                    raise KeyConflict("resource already has a different capacity")
            return self._snapshot(db)

    @staticmethod
    def _receipt(db, request_id):
        booking = db.execute("SELECT * FROM bookings WHERE request_id=?", (request_id,)).fetchone()
        if booking is None:
            raise KeyError(request_id)
        lines = db.execute(
            "SELECT resource,qty FROM items WHERE request_id=? ORDER BY resource", (request_id,)
        )
        return {**dict(booking), "items": {r["resource"]: r["qty"] for r in lines}}

    @staticmethod
    def _snapshot(db, resources=None):
        # Keep a full snapshot for reporting, but restrict booking checks to
        # the requested bundle while we hold SQLite's single writer lock.
        query = "SELECT * FROM availability"
        names = () if resources is None else tuple(resources)
        if resources is not None:
            if not names:
                return {}
            query += " WHERE resource IN (" + ",".join("?" for _ in names) + ")"
        return {r["resource"]: {k: r[k] for k in ("total", "held", "confirmed", "free")}
                for r in db.execute(query + " ORDER BY resource", names)}

    def snapshot(self, *, with_cursor=False):
        """Optionally pair stock with the last booking event reflected in it."""
        if type(with_cursor) is not bool:
            raise ValueError("with_cursor must be a boolean")
        with self._transaction() as (db, now):
            resources = self._snapshot(db)
            if not with_cursor:
                return resources
            # A separate events() call could race a writer after the snapshot.
            cursor = db.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]
            return {"resources": resources, "at": now, "cursor": cursor}

    def _shortfalls(self, db, amounts):
        stock = self._snapshot(db, amounts)
        if stock.keys() != amounts.keys():
            raise ValueError("unknown resource")
        return {name: amounts[name] - row["free"] for name, row in stock.items()
                if amounts[name] > row["free"]}

    def preview(self, items):
        """Explain a prospective bundle without holding units or using a request ID."""
        amounts = quantities(items)
        with self._transaction() as (db, now):
            shortfalls = self._shortfalls(db, amounts)
            return {"at": now, "available": not shortfalls, "shortfalls": shortfalls}

    def reserve(self, request_id, items, ttl=300):
        identifier(request_id)
        amounts = quantities(items)
        integer(ttl, 1, 86400)
        with self._transaction() as (db, now):
            if db.execute("SELECT 1 FROM bookings WHERE request_id=?", (request_id,)).fetchone():
                old = self._receipt(db, request_id)
                if old["ttl"] != ttl or old["items"] != amounts:
                    raise KeyConflict("use a new request ID for changed items or TTL")
                return old

            state = "DECLINED" if self._shortfalls(db, amounts) else "HELD"
            db.execute("INSERT INTO bookings VALUES(?,?,?,?,?)",
                       (request_id, state, ttl, now + ttl, now))
            db.executemany("INSERT INTO items VALUES(?,?,?)",
                           ((request_id, r, qty) for r, qty in sorted(amounts.items())))
            return self._receipt(db, request_id)

    def get(self, request_id):
        with self._transaction() as (db, _):
            return self._receipt(db, identifier(request_id))

    def _transition(self, request_id, target):
        identifier(request_id)
        with self._transaction() as (db, now):
            current = self._receipt(db, request_id)["state"]
            if current == "HELD" or (current == "CONFIRMED" and target == "RELEASED"):
                db.execute("UPDATE bookings SET state=?, changed_at=? WHERE request_id=?",
                           (target, now, request_id))
            return self._receipt(db, request_id)

    def confirm(self, request_id):
        return self._transition(request_id, "CONFIRMED")

    def release(self, request_id):
        return self._transition(request_id, "RELEASED")

    def events(self, after=0, limit=100):
        integer(after, 0, 2**63 - 1)
        integer(limit, 1, 1000)
        with self._transaction() as (db, _):
            rows = db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, limit))
            return [dict(r) for r in rows]
