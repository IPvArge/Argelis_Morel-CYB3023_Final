# Message contract — reservation request v1

Redis stream: `reservation_requests` (consumer group: `reservation_processors`).

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `request_id` | UUID string | yes | Correlation identifier referencing `reservation_requests.request_id` in PostgreSQL. |

The API validates `event_id` and `attendee_id` as non-empty strings and verifies both exist before creating a pending request. `Idempotency-Key` is required, 1–100 characters, and unique. The API returns HTTP 202 and `status=pending`; this means accepted for asynchronous processing, not confirmed.

Terminal states:
- `confirmed`: processor committed one reservation row.
- `rejected`: processor committed a useful rejection reason, such as event full or attendee already confirmed.
- `pending`: no terminal database result has been committed yet.

Malformed body/header, unknown event, or unknown attendee returns an HTTP error without creating a valid pending reservation request. The processor logs `request_id`; PostgreSQL stores the same identifier; the API status endpoint returns it. Redis stream message ID additionally identifies a delivery attempt.
