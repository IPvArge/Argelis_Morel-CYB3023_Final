# Decision log — Milestone 1

## D-001: PostgreSQL is the authoritative reservation store
- Choice: keep events, attendees, request lifecycle, and reservations in PostgreSQL.
- Alternative: treat Redis counters or queue contents as the seat authority.
- Reason: relational constraints, transactions, durable records, and row-level locking are better suited to enforcing capacity and attendee/event uniqueness. Redis messages can be retried or redelivered and must not independently decide a confirmation.
- Evidence location: `sql/schema.sql`, `app/worker.py`.

## D-002: Redis Streams with a separate processor
- Choice: API publishes request IDs to a Redis Stream; a separately running worker consumes with a consumer group.
- Alternative: process the reservation synchronously inside the API request.
- Reason: demonstrates asynchronous service communication and independent processor lifecycle. The stream entry is acknowledged only after the PostgreSQL transaction commits.
- Trade-off: message/database atomicity is not automatic. Milestone 1 documents the publish boundary; later work adds recovery and redelivery handling.
- Evidence location: `app/api.py`, `app/worker.py`, `docker-compose.yml`.
