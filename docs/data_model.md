# Relational data model — Milestone 1

- `events(event_id PK, event_name, campus, venue, capacity)`: authoritative event and capacity definitions.
- `attendees(attendee_id PK, display_name)`: fictional attendee directory.
- `reservation_requests(request_id PK, idempotency_key UNIQUE, event_id FK, attendee_id FK, status, result_message, timestamps)`: one logical request and its lifecycle.
- `reservations(reservation_id PK, event_id FK, attendee_id FK, request_id UNIQUE FK, status, timestamps)`: authoritative seat-holding record.

Relationships: one event has many requests and reservations; one attendee has many requests and reservations; one request can produce at most one reservation. `request_id` joins API status, Redis message, processor log, and database result.

Integrity: primary/foreign keys prevent orphan records; status checks constrain lifecycle values; unique idempotency key prevents the same logical submission from creating another request; a partial unique index on `(event_id, attendee_id)` where status is `confirmed` is a database backstop against duplicate active reservations while still allowing a later reservation after cancellation. The processor locks the event row (`SELECT ... FOR UPDATE`) before counting confirmed reservations and inserting a new one. This serializes seat allocation for the same event, then the transaction commits the reservation and request status together. Different events can be processed independently.

The database is authoritative. Redis is transport, not the source of truth for seats or confirmations. A pending API response is not a confirmation. The client must retrieve the request status.

Milestone 1 limitation: the API stores the pending request and then publishes to Redis. If Redis is unavailable at that exact boundary, the database request remains pending and is not falsely reported as confirmed; a durable outbox/reconciler is planned for later milestones. The first worker version uses a Redis consumer group and acknowledges only after the PostgreSQL transaction commits. Pending-entry claiming/recovery is a Milestone 2/3 hardening task.
