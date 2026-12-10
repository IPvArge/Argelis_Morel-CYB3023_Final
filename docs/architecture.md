# Architecture — Milestone 1

```mermaid
flowchart TD
  C[Browser client<br/>HTML CSS JavaScript] -->|HTTP REST :8000| A[FastAPI API container]
  A -->|SQL/TCP :5432<br/>request metadata and status| P[(PostgreSQL)]
  A -->|Redis Streams :6379<br/>XADD reservation_requests| R[(Redis)]
  R -->|XREADGROUP| W[Reservation processor container]
  W -->|SQL/TCP :5432<br/>transaction and row lock| P
  W -->|XACK after DB commit| R
```

## Components and trust boundaries
- Browser: untrusted client. It can request one seat and poll status; it does not connect directly to Redis or PostgreSQL.
- API: validates identifiers and request shape, persists a pending request, publishes its request ID to Redis, and exposes event/status reads. Only the API is exposed to the host on TCP 8000.
- Redis: internal queue/broker on TCP 6379. It carries a small message containing the durable request ID, not authoritative reservation state.
- Processor: independently running container. It consumes Redis stream messages and performs the authoritative reservation transaction in PostgreSQL.
- PostgreSQL: authoritative event, attendee, request, and reservation records on TCP 5432.

All containers currently run on one development host and a Docker bridge network. This is process separation, not host-level high availability. Losing the laptop can stop every component. Redis AOF is enabled, but it is not a PostgreSQL backup.

## Request direction
Browser -> API -> PostgreSQL (pending request) -> Redis Stream -> processor -> PostgreSQL (transaction) -> API status read -> browser.

## Centralized alternative
A single web process could validate and write reservations directly to PostgreSQL. That is simpler to deploy, but it couples request handling to reservation processing and makes it harder to demonstrate asynchronous work, independent processor failure/restart, and message redelivery. The chosen design adds operational complexity but exposes those distributed-systems behaviors for the course.
