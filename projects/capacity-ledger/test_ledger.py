from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from ledger import Ledger, KeyConflict
from race import race


class LedgerTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.sqlite"
        self.now = 1000
        self.db = Ledger(self.path, lambda: self.now)
        self.kit = {"van": 1, "driver": 1}
        self.db.provision({"van": 2, "driver": 1})

    def test_competing_sites(self):
        totals, free = race(self.path.with_name("race.sqlite"))
        self.assertEqual(totals["HELD"], 7)
        self.assertEqual(free, {"driver": 0, "van": 3})

    def test_partial_bundles_never_consume_capacity(self):
        self.db.reserve("a", self.kit)
        self.assertEqual(self.db.reserve("b", self.kit)["state"], "DECLINED")
        self.assertEqual(self.db.snapshot()["van"]["free"], 1)
        self.db.release("a")
        self.assertEqual(self.db.reserve("b", self.kit)["state"], "DECLINED")
        self.assertEqual(self.db.reserve("b-2", self.kit)["state"], "HELD")

    def test_bundle_query_is_scoped_and_agrees_with_full_snapshot(self):
        self.db.provision({f"radio{i}": 2 for i in range(100)})
        self.db.reserve("a", {"radio0": 1, "radio99": 2})
        self.db.confirm("a")
        self.db.reserve("b", {"van": 1})
        all_stock = self.db.snapshot()
        with closing(self.db._connect()) as conn:
            subset = self.db._snapshot(conn, ["van", "radio99", "radio0"])
        self.assertEqual(subset, {k: all_stock[k] for k in ("radio0", "radio99", "van")})
        self.assertEqual(self.db.reserve("c", {"van": 1, "radio99": 1})["state"], "DECLINED")
        with self.assertRaisesRegex(ValueError, "unknown resource"):
            self.db.reserve("d", {"radio1": 1, "radio100": 1})
        self.assertEqual(self.db.snapshot(), all_stock)
        self.assertEqual(self.db.reserve("e", {f"radio{i}": 1 for i in range(100)})["state"],
                         "DECLINED")

    def test_preview_reports_only_deficits_without_reserving(self):
        self.db.provision({"radio": 3})
        self.db.reserve("held", self.kit, 5)
        before = self.db.snapshot()
        proposed = {"van": 3, "driver": 1, "radio": 2}
        self.assertEqual(self.db.preview(proposed), {
            "at": 1000, "available": False, "shortfalls": {"driver": 1, "van": 2}
        })
        self.assertEqual(self.db.snapshot(), before)
        self.assertEqual(len(self.db.events()), 1)
        self.assertEqual(self.db.reserve("east", proposed)["state"], "DECLINED")
        self.now += 5
        self.assertEqual(self.db.preview(self.kit), {"at": 1005, "available": True, "shortfalls": {}})
        self.assertEqual([e["state"] for e in self.db.events()], ["HELD", "DECLINED", "EXPIRED"])
        self.assertEqual(self.db.reserve("west", self.kit)["state"], "HELD")

    def test_preview_cli_rejects_invalid_bundles_and_keeps_processing(self):
        commands = [
            {"op": "preview", "items": items}
            for items in ({"missing": 2}, {"van": True}, {"van": 3})
        ]
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("run.py")), str(self.path)],
            input="\n".join(map(json.dumps, commands)), text=True, capture_output=True, timeout=10,
        )
        unknown, invalid, valid = map(json.loads, result.stdout.splitlines())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(unknown["error"], "unknown resource")
        self.assertIn("error", invalid)
        self.assertEqual(valid["result"]["shortfalls"], {"van": 1})
        self.assertFalse(self.db.events())

    def test_restart_and_same_payload_do_not_extend_ttl(self):
        old = self.db.reserve("a", self.kit, 30)
        self.now += 10
        db = Ledger(self.path, lambda: self.now)
        self.assertEqual(old, db.reserve("a", {"driver": 1, "van": 1}, 30))
        self.assertEqual(len(db.events()), 1)
        for items, ttl in [({"van": 2}, 30), (self.kit, 60)]:
            with self.assertRaises(KeyConflict):
                db.reserve("a", items, ttl)

    def test_expiry_wins_at_exact_deadline(self):
        self.db.reserve("a", self.kit, 30)
        self.now += 30
        self.assertEqual(self.db.confirm("a")["state"], "EXPIRED")
        self.assertEqual(self.db.release("a")["state"], "EXPIRED")
        self.assertEqual(self.db.reserve("b", self.kit)["state"], "HELD")
        self.assertEqual([e["state"] for e in self.db.events()], ["HELD", "EXPIRED", "HELD"])

    def test_confirmed_stays_allocated_until_release(self):
        self.db.reserve("a", self.kit, 30)
        self.now += 29
        self.db.confirm("a")
        self.now += 100
        self.assertEqual(self.db.snapshot()["driver"]["confirmed"], 1)
        self.db.confirm("a")
        self.db.release("a")
        self.db.release("a")
        self.assertEqual(self.db.confirm("a")["state"], "RELEASED")
        self.assertEqual(self.db.snapshot()["driver"]["free"], 1)
        self.assertEqual(len(self.db.events()), 3)

    def test_replayed_request_under_contention(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda _: self.db.reserve("a", self.kit), range(32)))
        self.assertTrue(all(receipt == receipts[0] for receipt in receipts))
        self.assertEqual(len(self.db.events()), 1)

    def test_event_paging(self):
        for i in range(5):
            self.db.reserve(f"a{i}", self.kit)
        cursor, rows = 0, []
        while page := self.db.events(cursor, 2):
            rows.extend(page)
            cursor = rows[-1]["seq"]
        self.assertEqual(rows, self.db.events())
        self.assertEqual(len(rows), 5)

    def test_snapshot_cursor_includes_expirations_and_resumes_after_restart(self):
        empty = self.db.snapshot(with_cursor=True)
        self.assertEqual(empty, {"at": self.now, "cursor": 0, "resources": self.db.snapshot()})
        self.db.reserve("north", self.kit, ttl=1)
        self.now += 1
        snap = self.db.snapshot(with_cursor=True)
        self.assertEqual(snap["resources"]["driver"]["free"], 1)
        self.assertEqual(snap["cursor"], self.db.events()[-1]["seq"])
        self.assertEqual(self.db.events()[-1]["state"], "EXPIRED")
        other = Ledger(self.path, lambda: self.now)
        other.reserve("south", self.kit)
        other.confirm("south")
        next_events = self.db.events(after=snap["cursor"])
        self.assertEqual([(e["request_id"], e["state"]) for e in next_events],
                         [("south", "HELD"), ("south", "CONFIRMED")])
        self.assertEqual(other.snapshot(with_cursor=True)["cursor"], next_events[-1]["seq"])

    def test_snapshot_cli_cursor_is_opt_in(self):
        lines = ['{"op":"snapshot","with_cursor":"false"}',
                 '{"op":"snapshot","with_cursor":true}', '{"op":"snapshot"}']
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("run.py")), str(self.path)],
            input="\n".join(lines), text=True, capture_output=True, timeout=10,
        )
        invalid, wrapped, plain = map(json.loads, result.stdout.splitlines())
        self.assertEqual(result.returncode, 1)
        self.assertIn("boolean", invalid["error"])
        self.assertEqual(plain["result"], wrapped["result"]["resources"])
        self.assertEqual(wrapped["result"]["cursor"], 0)

    def test_failed_line_insertion_rolls_back_booking_and_event(self):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("""CREATE TRIGGER inject BEFORE INSERT ON items WHEN NEW.resource='van'
                            BEGIN SELECT RAISE(ABORT, 'injected failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.reserve("broken", self.kit)
        with self.assertRaises(KeyError):
            self.db.get("broken")
        self.assertFalse(self.db.events())
        self.assertEqual(self.db.snapshot()["driver"]["free"], 1)

    def test_invalid_supply_rolls_back_prior_capacity_inserts(self):
        with self.assertRaises(KeyConflict):
            self.db.provision({"radio": 3, "van": 100})
        self.assertNotIn("radio", self.db.snapshot())

    def test_invalid_quantities_and_keys(self):
        for items in [{}, {"van": 0}, {"van": True}, {"van": 1.2}, {"missing": 1}]:
            with self.assertRaises(ValueError):
                self.db.reserve("a", items)
        for key in ["", "x" * 65, "a/b"]:
            with self.assertRaises(ValueError):
                self.db.reserve(key, self.kit)
        self.assertFalse(self.db.events())

    def test_cli_recovers_after_invalid_line(self):
        lines = ['{"op":"snapshot","op":"events"}', '{"op":"snapshot"}']
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("run.py")), str(self.path)],
            input="\n".join(lines), text=True, capture_output=True, timeout=10,
        )
        first, second = map(json.loads, result.stdout.splitlines())
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate", first["error"])
        self.assertEqual(second["result"], self.db.snapshot())

    def test_reference_state_machine(self):
        rand = random.Random(8701)
        model = {}
        for i in range(300):
            self.now += rand.randrange(3)
            for k, (state, until) in list(model.items()):
                if state == "HELD" and until <= self.now:
                    model[k] = ("EXPIRED", until)
            if not model or rand.random() < .45:
                key = f"r{i}"
                busy = any(s in ("HELD", "CONFIRMED") for s, _ in model.values())
                model[key] = ("DECLINED" if busy else "HELD", self.now + 8)
                result = self.db.reserve(key, self.kit, 8)
            else:
                key = rand.choice(list(model))
                state, end = model[key]
                if rand.choice([True, False]):
                    result = self.db.confirm(key)
                    if state == "HELD":
                        model[key] = ("CONFIRMED", end)
                else:
                    result = self.db.release(key)
                    if state in ("CONFIRMED", "HELD"):
                        model[key] = ("RELEASED", end)
            self.assertEqual(result["state"], model[key][0])
            used = sum(s in ("HELD", "CONFIRMED") for s, _ in model.values())
            snap = self.db.snapshot()
            self.assertEqual(snap["van"]["free"], 2 - used)
            self.assertEqual(snap["driver"]["free"], 1 - used)
