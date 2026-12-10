import subprocess
import json
from pathlib import Path

OUT = Path("evidence/m3")
OUT.mkdir(parents=True, exist_ok=True)

def compose(*args):
    return subprocess.check_output(
        ["docker", "compose", *args], text=True
    )

def sql(query):
    return compose(
        "exec", "-T", "postgres", "psql",
        "-U", "fanfest", "-d", "campus_fanfest",
        "-v", "ON_ERROR_STOP=1", "-c", query
    )

report = ["INCIDENT: Miami Heat capacity dispute"]

for test in ["T01", "T02", "T03", "T10", "T11", "T12", "T14"]:
    path = Path(f"evidence/m2/{test}.json")
    if path.exists():
        report.append(f"\n=== Historical evidence: {test} ===")
        report.append(path.read_text())
    else:
        report.append(f"Missing evidence: {path}")

report.append("\n=== Reservation request history ===")
report.append(sql("""
SELECT request_id, attendee_id, status,
       result_message, created_at, processed_at
FROM reservation_requests
WHERE event_id='EVT-HEAT'
ORDER BY created_at;
"""))

report.append("\n=== Cancellation history ===")
report.append(sql("""
SELECT c.id, c.reservation_id, r.attendee_id,
       c.status, c.created_at
FROM cancellations c
JOIN reservations r
ON c.reservation_id=r.reservation_id
WHERE r.event_id='EVT-HEAT'
ORDER BY c.created_at;
"""))

report.append("\n=== Current capacity verification ===")
report.append(sql("""
SELECT e.event_id, e.capacity,
COUNT(r.reservation_id) FILTER
(WHERE r.status='confirmed') AS confirmed,
e.capacity-COUNT(r.reservation_id) FILTER
(WHERE r.status='confirmed') AS available
FROM events e
LEFT JOIN reservations r ON e.event_id=r.event_id
WHERE e.event_id='EVT-HEAT'
GROUP BY e.event_id;
"""))

report.append("\n=== Redis consumer group state ===")
report.append(compose(
    "exec", "-T", "redis", "redis-cli",
    "XINFO", "GROUPS", "reservation_requests"
))

report.append("\n=== Redis pending messages ===")
report.append(compose(
    "exec", "-T", "redis", "redis-cli",
    "XPENDING", "reservation_requests",
    "reservation_processors"
))

report.append("\n=== Processor logs ===")
report.append(compose("logs", "--no-color", "processor"))

report.append("\n=== API logs ===")
report.append(compose("logs", "--no-color", "api"))

(OUT / "incident-investigation.txt").write_text(
    "\n".join(report)
)

print("Incident evidence collected successfully.")
print("PostgreSQL, Redis, API and processor evidence saved.")
print("File: evidence/m3/incident-investigation.txt")
