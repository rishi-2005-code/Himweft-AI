"""Process JSON instructions from stdin. One JSON result per line."""

import argparse
import json
import sqlite3
import sys

from ledger import Ledger


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field: " + key)
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    db = Ledger(parser.parse_args().database)
    commands = {name: getattr(db, name) for name in
                ("provision", "snapshot", "preview", "reserve", "confirm", "release", "get", "events")}
    failed = False
    for line_number, line in enumerate(sys.stdin, 1):
        try:
            command = json.loads(line, object_pairs_hook=unique)
            if not isinstance(command, dict):
                raise ValueError("expected an object")
            method = commands[command.pop("op")]
            result = {"result": method(**command)}
        except (KeyError, ValueError, TypeError, sqlite3.Error, RecursionError) as exc:
            result = {"error": str(exc), "line": line_number}
            failed = True
        print(json.dumps(result, sort_keys=True), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
