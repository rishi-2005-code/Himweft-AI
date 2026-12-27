# Capacity Ledger

Two sites share a driver and two vans for a single planning period. If both sites request one driver and one van, approving the van before checking the driver can tie up a resource for a trip that will never leave. Capacity Ledger accepts a complete bundle or reserves nothing.

A standalone SQLite and Python 3.10+ exercise with synthetic resources. It has no connection to hospital systems or Himweft's live planning routes. Use it for concurrency experiments only.

## Try it locally

From this folder run:

```sh
python3 run.py demo.sqlite < example.jsonl
python3 race.py
python3 -m unittest -v
```

Use a fresh database filename for a fresh scenario. The first example holds a van and driver for North, declines East, confirms and releases North, then submits a **new** request for East. The snapshot after the decline shows one free van. The original East request keeps its declined result even if stock returns.

The [race](race.py) launches 100 distinct requests on 16 worker threads, with an independent connection per operation and a fixed clock. Ten vans and seven drivers allow seven holds, leaving three vans. The script checks the free counts and the 100 corresponding events. Winner IDs depend on scheduling.

## JSON Lines interface

Each line is one command and one transaction. Output is a JSON object containing a result or an error with its line number. Invalid lines do not stop later commands. The exit code is 1 if any command failed. A declined request is a valid outcome.

| Operation | Input in addition to op | Behavior |
| --- | --- | --- |
| provision | resources map | Add fixed capacities. Reject conflicting totals. |
| preview | items map | Check the bundle and report the additional units needed per scarce resource. |
| reserve | request_id, items map, optional ttl | Hold the whole bundle for 1–86,400 seconds, default 300. |
| confirm | request_id | Make a live hold permanent until release. |
| release | request_id | Return held or confirmed quantities. |
| get | request_id | Read current state and requested items. |
| snapshot | optional with_cursor (boolean) | Show total, held, confirmed and free units. Optionally include the booking event cursor. |
| events | optional after, limit | Events with sequence greater than the cursor in ascending order, up to 1,000. |

See [example.jsonl](example.jsonl) for complete requests. IDs are 1–64 ASCII letters, digits, underscores or hyphens. Quantities must be positive integers up to one million. A request ID is bound to the items and TTL. A retry returns the current receipt without renewing it. Changing the payload requires a new ID.

For example, after North holds one van and the only driver, try this line.

```json
{"op":"preview","items":{"van":1,"driver":1}}
```

The result includes the check time in Unix seconds, `"available":false` and `"shortfalls":{"driver":1}`. A preview processes expired holds like a snapshot. It creates no booking and consumes no request ID. Another client can take capacity immediately afterward, so check the receipt from `reserve` before dispatching.

### Start watching changes without a gap

Use `{"op":"snapshot","with_cursor":true}` to read `resources`, `at` and `cursor` in one transaction. The cursor includes any expirations processed for that snapshot. It starts at zero when no bookings exist. Pass it as `after` to `events` to receive only subsequent booking changes. For example, a cursor of 12 means the next poll is `{"op":"events","after":12}`.

Refresh the snapshot when changes arrive. Provisioning does not emit a booking event, so also refresh after adding resources. Omitting `with_cursor` keeps the original resource map response.

## State and recovery

- The [ledger](ledger.py) obtains the SQLite writer lock with BEGIN IMMEDIATE **before** sampling the clock and checking free quantities. Other writers cannot reserve from a stale snapshot. The ten-second lock timeout is a bounded wait.
- A HELD record can become CONFIRMED, RELEASED or EXPIRED. A CONFIRMED record can only become RELEASED. DECLINED, RELEASED and EXPIRED are terminal. A repeated or inapplicable action returns the existing state. Inspect the state before treating a request as confirmed.
- Expiration is lazy. At the start of the next operation, unconfirmed holds with a deadline at or before the current second expire. The stored deadline only applies to HELD bookings. Event timestamps record when the change was processed.
- The [schema](schema.sql) derives free units from booking state rather than maintaining a second mutable counter. Database triggers record transitions in the same transaction. Consumers can page through events and save their last processed sequence. A consumer that crashes before saving the cursor should deduplicate by sequence.
- A new reservation queries availability for just its 1–100 resources. The resource index supports those lookups, but the cost still grows with booking history for the requested resources. A full snapshot reads every resource. Both operations can expire holds and take a write lock. This design targets a single machine and a bounded planning period.

## Tests

[The suite](test_ledger.py) includes a 300-step comparison with a separate in-memory model, a failure injected between item inserts, 32 simultaneous or queued retries of one request, an exact-deadline race with confirmation, event pagination, restart recovery, CLI validation and the 100-request contention test.
