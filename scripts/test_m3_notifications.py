import subprocess
import time
import json
import urllib.request
from pathlib import Path

OUT = Path("evidence/m3")
OUT.mkdir(parents=True, exist_ok=True)

def compose(*args):
    return subprocess.check_output(
        ["docker", "compose", *args], text=True
    ).strip()

def sql(q):
    return compose(
        "exec", "-T", "postgres", "psql",
        "-U", "fanfest", "-d", "campus_fanfest",
        "-At", "-v", "ON_ERROR_STOP=1", "-c", q
    )

def redis(*args):
    return compose("exec", "-T", "redis", "redis-cli", *args)

def change(venue):
    request = urllib.request.Request(
        "http://127.0.0.1:8001/api/heat/venue",
        data=json.dumps({"venue": venue}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=15) as r:
        return json.load(r)["change_id"]

def recipients():
    return sql("""
        SELECT attendee_id FROM reservations
        WHERE event_id='EVT-HEAT' AND status='confirmed'
        ORDER BY attendee_id
    """).splitlines()

def rows(cid):
    return sql(f"""
        SELECT attendee_id, COALESCE(delivered_at::text,'PENDING')
        FROM notifications WHERE change_id='{cid}'
        ORDER BY attendee_id
    """).splitlines()

def wait_delivery(cid):
    for _ in range(60):
        data = rows(cid)
        if data and all("PENDING" not in r for r in data):
            return data
        time.sleep(1)
    return rows(cid)

def save(name, passed, **data):
    data["result"] = "PASS" if passed else "FAIL"
    (OUT / f"{name}.json").write_text(json.dumps(data, indent=2))
    print(name, data["result"], flush=True)

expected = recipients()
assert expected, "No confirmed Heat attendees available"

capacity = sql("""
    SELECT capacity FROM events WHERE event_id='EVT-HEAT'
""")

# N01: normal delivery and recipient eligibility.
cid1 = change("South Campus Recreation Hall - Room B")
delivered1 = wait_delivery(cid1)

save("N01",
     [r.split("|")[0] for r in delivered1] == expected
     and all("PENDING" not in r for r in delivered1)
     and capacity == sql("SELECT capacity FROM events WHERE event_id='EVT-HEAT'"),
     change_id=cid1, expected=expected,
     delivered=delivered1, capacity=capacity)

# N02: notification worker stopped and restarted.
compose("stop", "notification")

try:
    cid2 = change("South Campus Recreation Hall - Room C")
    time.sleep(3)
    pending = rows(cid2)
finally:
    compose("start", "notification")

delivered2 = wait_delivery(cid2)

save("N02",
     len(pending) == len(expected)
     and all("PENDING" in r for r in pending)
     and len(delivered2) == len(expected)
     and all("PENDING" not in r for r in delivered2),
     change_id=cid2, pending=pending, delivered=delivered2)

# N03: duplicate notification message.
before = rows(cid2)

message_id = redis(
    "XADD", "notifications", "*", "change_id", cid2
)

time.sleep(5)
after = rows(cid2)

save("N03", before == after,
     change_id=cid2, message_id=message_id,
     before=before, after=after)

# N04: distinct venue change.
cid3 = change("South Campus Recreation Hall - Room D")
delivered3 = wait_delivery(cid3)

save("N04",
     cid3 != cid2
     and len(delivered3) == len(expected)
     and all("PENDING" not in r for r in delivered3)
     and rows(cid2) == before,
     previous_change_id=cid2,
     new_change_id=cid3,
     previous_deliveries=rows(cid2),
     new_deliveries=delivered3)

# N05: simulate interruption between commit and acknowledgement.
compose("stop", "notification")

try:
    cid4 = change("South Campus Recreation Hall - Room E")

    # Read a real notification task without acknowledging it.
    pending_message = redis(
        "XREADGROUP", "GROUP", "notification_workers",
        "m3-test-interrupted", "COUNT", "100",
        "STREAMS", "notifications", ">"
    )

    assert cid4 in pending_message, "Target message was not claimed"

    # Reproduce the worker's committed delivery operation.
    sql(f"""
        UPDATE notifications SET delivered_at=now()
        WHERE change_id='{cid4}' AND delivered_at IS NULL
    """)

    committed = rows(cid4)
    pending_before = redis(
        "XPENDING", "notifications", "notification_workers"
    )

    # Intentionally omit XACK to simulate interruption.
finally:
    compose("start", "notification")

for _ in range(60):
    pending_after = redis(
        "XPENDING", "notifications", "notification_workers"
    )
    if pending_after.splitlines()[0] == "0":
        break
    time.sleep(1)

recovered = rows(cid4)

save("N05",
     committed == recovered
     and len(recovered) == len(expected)
     and all("PENDING" not in r for r in recovered)
     and int(pending_before.splitlines()[0]) > 0
     and pending_after.splitlines()[0] == "0",
     change_id=cid4,
     claimed_message=pending_message,
     committed_before_ack=committed,
     pending_before=pending_before,
     pending_after=pending_after,
     recovered=recovered)

(OUT / "notification-worker.log").write_text(
    compose("logs", "--no-color", "notification")
)

(OUT / "notification-final-state.txt").write_text(
    sql("SELECT * FROM venue_changes ORDER BY created_at;")
    + "\n\n" +
    sql("SELECT * FROM notifications ORDER BY change_id, attendee_id;")
)

print("Notification experiments completed.")
