# Campus Fan Fest Reservation System

CYB 3023 individual final examination project. This is an educational prototype using fictional events and attendees only. It does not represent actual scheduled games, official team/WWE events, or a real appearance by Ric Flair. It has no real ticketing, payment, or external messaging integration.

## Project status

The original reservation path is: browser client → FastAPI → Redis Stream → separate processor → PostgreSQL → client status lookup. The final version adds cancellation and simulated venue-change notifications. See the experiment evidence for recorded outcomes.

## Technology and prerequisites

- Docker Desktop with Docker Compose v2
- Git
- macOS Terminal (the commands below also work on Linux)
- Python 3.12+ only for the optional host-side smoke test

The Docker image uses Python 3.12. PostgreSQL 16 and Redis 7.4 are defined in Compose. Python dependencies are pinned in `requirements.txt`.

## 1. Configure

From the project root:

```bash
cp .env.example .env
```

Open `.env` and replace the sample local password with a password used only for this local prototype. Do not commit or submit `.env`. The supplied `.env.example` contains a placeholder, not a production credential.

## 2. Build and start

```bash
docker compose build
docker compose up -d
```

Wait for services to become healthy:

```bash
docker compose ps
```

The `postgres` and `redis` services should show healthy. The API and processor should show running.

## 3. Verify the services

```bash
curl http://localhost:8001/health
curl http://localhost:8001/api/events
```

Open the client at http://localhost:8001. Open interactive API documentation at http://localhost:8001/docs.

The health endpoint checks API-to-Redis and API-to-PostgreSQL connectivity. It does not prove that a reservation was processed.

## 4. Run a reservation

Use the browser client, select a fictional attendee, and click **Request one seat**. The immediate response is `pending`, not a confirmation. The client polls the API until PostgreSQL reports `confirmed` or `rejected`.

You can also submit a request from Terminal (replace the idempotency key if you want a new logical request):

```bash
curl -i -X POST http://localhost:8001/api/reservations \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: m1-terminal-demo-001' \
  -d '{"event_id":"EVT-49ERS","attendee_id":"ATT-1001"}'
```

Copy the returned `request_id`, then check it:

```bash
curl http://localhost:8001/api/reservations/PASTE_REQUEST_ID_HERE
```

Inspect service logs:

```bash
docker compose logs --tail=100 api processor
```

Inspect the database (the password is the value you set in `.env`):

```bash
docker compose exec postgres psql -U fanfest -d campus_fanfest -c \
  "SELECT request_id, event_id, attendee_id, status, result_message FROM reservation_requests ORDER BY created_at DESC LIMIT 10;"
docker compose exec postgres psql -U fanfest -d campus_fanfest -c \
  "SELECT event_id, attendee_id, status, request_id FROM reservations ORDER BY created_at DESC;"
```

## 5. Run the smoke test

The smoke test uses the seeded fictional attendee `ATT-1001`. The first run against a fresh database should normally confirm a reservation; later runs may correctly reject the attendee as already holding a confirmed seat.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install requests
python scripts/smoke_test.py
```

## 6. Stop

```bash
docker compose down
```

This stops containers but preserves named database and Redis volumes.

## 7. Reset development data — DESTRUCTIVE

**This deletes local PostgreSQL and Redis volume data, including reservations and stream data.** Only use it when you intentionally want a clean development database.

```bash
docker compose down -v
docker compose up -d --build
```

## Services and ports

| Service | Container | Host port | Responsibility |
|---|---|---:|---|
| Browser client + API | `api` | 8001 | Serves static UI and REST endpoints |
| Redis | `redis` | 6380 | Redis Streams transport for request IDs |
| PostgreSQL | `postgres` | 5434 (host) → 5432 (container) | Authoritative event, attendee, request, and reservation records |
| Reservation processor | `processor` | none | Independent consumer process; commits reservation outcomes |

All services run on one development computer using a Docker bridge network. Separate containers provide process isolation, not host-level high availability. A laptop, power, or host-network failure can stop every component. The database volume is local persistence, not an off-host backup.

## API contract

- `GET /api/events` — event list and confirmed/available counts.
- `POST /api/reservations` — JSON body `{"event_id":"EVT-49ERS","attendee_id":"ATT-1001"}` and required `Idempotency-Key` header. Returns HTTP 202 and a pending request ID.
- `GET /api/reservations/{request_id}` — pending, confirmed, or rejected result.
- `GET /health` — dependency connectivity check.

A repeated idempotency key with the same event and attendee refers to the same logical request. Reusing that key with a different event or attendee returns HTTP 409.

## Project layout

- `app/api.py` — FastAPI routes, validation, pending-request persistence, and Redis publication.
- `app/worker.py` — independent Redis Stream consumer and PostgreSQL reservation transaction.
- `app/db.py`, `app/config.py` — database connection and service configuration.
- `sql/schema.sql`, `sql/seed.sql` — relational schema and fictional data (3 events, 24 attendees).
- `static/` — responsive browser interface.
- `docs/` — architecture, data model, message contract, design decisions, AI-use log.
- `scripts/` — runnable smoke test.
- `evidence/` — actual command output and screenshots captured by the student.

## Original Milestone 1 limitations and final design context

1. The API inserts a pending request into PostgreSQL and then publishes its request ID to Redis. A process failure between those operations can leave a pending database request without a stream entry. A transactional outbox/reconciler is a planned hardening step.
2. The worker acknowledges a Redis Stream entry only after its PostgreSQL transaction commits. This protects against acknowledging before the database result exists. However, this initial worker does not yet reclaim abandoned pending entries from a crashed consumer. Pending-entry recovery is part of the later reliability experiments.
3. Redis and PostgreSQL do not share one atomic transaction. PostgreSQL remains authoritative; Redis carries work, not reservation truth.
4. All services share one host. This is not a highly available deployment.

## Evidence, Git, and academic integrity

Create a private Git repository owned by you and preserve its history across all three milestones. Grant instructor access using the repository's supported access controls; never submit a password or token. Record the repository URL and the exact commit included in each milestone ZIP.

Capture real output and screenshots in `evidence/`. Record actual commands, outcomes, request IDs, worker logs, and database state. Do not fabricate test evidence, Git history, failures, corrections, or AI interactions. Review and understand every submitted file. Update `docs/ai_use_log.md` when AI materially assists with code, design, testing, or writing. Credit any external code or technical sources you use.

## Milestones 2–3 upgrade
For an existing database, run `docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U fanfest -d campus_fanfest < sql/upgrade.sql` before starting updated services. Then `docker compose up -d --build`. Cancellation and venue endpoints are in `/docs`. Notification delivery is simulated in PostgreSQL. Organizer venue endpoint is local demonstration only; no authentication. Reconciliation may publish duplicates; database controls prevent duplicate effects. For recorded runtime outcomes, consult the milestone evidence.

## Final service checks

The final Compose project is `campus-fanfest-final`. All published ports bind to loopback. The fifth service is `notification` (no published port). Use `docker compose logs --tail=100 notification` to inspect its activity. The original Milestone 1 project uses different host ports; do not reset its volumes when working on the final project.
