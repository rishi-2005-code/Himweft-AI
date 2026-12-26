"""Stress a single database using concurrent clients with independent connections."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from ledger import Ledger


def race(path):
    db = Ledger(path, clock=lambda: 1000)
    db.provision({"van": 10, "driver": 7})
    gate = Barrier(16, timeout=15)

    def request(i):
        if i < gate.parties:
            gate.wait()
        return db.reserve(f"site-{i}", {"van": 1, "driver": 1})["state"]

    with ThreadPoolExecutor(max_workers=gate.parties) as pool:
        counts = Counter(pool.map(request, range(100)))
    free = {name: report["free"] for name, report in db.snapshot().items()}
    if counts != {"HELD": 7, "DECLINED": 93} or free != {"van": 3, "driver": 0}:
        raise RuntimeError((counts, free))
    if len(db.events(limit=101)) != 100:
        raise RuntimeError("event count mismatch")
    return dict(counts), free


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        result, unused = race(Path(folder) / "race.sqlite")
        print("100 requests, 16 workers:", result, "free:", unused)
