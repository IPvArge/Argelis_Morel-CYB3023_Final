from pathlib import Path
import subprocess
import uuid
import concurrent.futures

source = Path("scripts/test_m2.py").read_text()
exec(source.split('print("Starting Milestone 2 tests...")')[0])

def query(q):
    return subprocess.check_output([
        "docker", "compose", "exec", "-T", "postgres",
        "psql", "-U", "fanfest", "-d", "campus_fanfest",
        "-At", "-v", "ON_ERROR_STOP=1", "-c", q
    ], text=True).strip()

def cancel(rid):
    return api("/api/cancellations/" + rid, {})

def wait_cancel(response):
    if "id" not in response:
        return response
    for _ in range(120):
        r = api("/api/cancellations/" + response["id"])
        if r.get("status") in ("canceled", "rejected"):
            return r
        time.sleep(0.5)
    return r

def count():
    return int(query("""
        SELECT COUNT(*) FROM reservations
        WHERE event_id='EVT-HEAT' AND status='confirmed'
    """))

def active():
    return query("""
        SELECT reservation_id FROM reservations
        WHERE event_id='EVT-HEAT' AND status='confirmed'
        ORDER BY reservation_id LIMIT 1
    """)

def unused():
    return query("""
        SELECT attendee_id FROM attendees
        WHERE attendee_id NOT IN (
            SELECT attendee_id FROM reservations
            WHERE event_id='EVT-HEAT' AND status='confirmed'
        ) ORDER BY attendee_id LIMIT 1
    """)

def key():
    return "m2-" + str(uuid.uuid4())

def logs(name):
    output = subprocess.check_output([
        "docker", "compose", "logs", "--no-color", "processor"
    ], text=True)
    (OUT / (name + "-worker.log")).write_text(output)
    return output

# T04: force failure after reservation insertion.
before = snapshot()

sql("""
CREATE OR REPLACE FUNCTION m2_fail_reservation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.idempotency_key LIKE 'm2-t04-%'
       AND NEW.status='confirmed' THEN
        RAISE EXCEPTION 'T04 controlled transaction failure';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER m2_t04_failure
BEFORE UPDATE ON reservation_requests
FOR EACH ROW EXECUTE FUNCTION m2_fail_reservation();
""")

try:
    response = api("/api/reservations", {
        "event_id": "EVT-49ERS",
        "attendee_id": "ATT-1023"
    }, "m2-t04-" + str(uuid.uuid4()))
    time.sleep(8)
    pending = api("/api/reservations/" + response["request_id"])
    during = snapshot()
    failure_logged = "T04 controlled transaction failure" in logs("T04")
finally:
    sql("DROP TRIGGER IF EXISTS m2_t04_failure ON reservation_requests; DROP FUNCTION IF EXISTS m2_fail_reservation();")

recovered = wait_result(response)

save("T04", {
    "prediction": "Transaction rolls back, then succeeds on retry",
    "before": before,
    "during_failure": during,
    "pending": pending,
    "recovered": recovered,
    "after": snapshot(),
    "failure_logged": failure_logged,
    "result": "PASS" if before == during and failure_logged and pending.get("status") == "pending" and recovered.get("status") == "confirmed" else "FAIL"
})

# T10: cancel a confirmed reservation.
rid = active()
before = count()
response = wait_cancel(cancel(rid))
after = count()

save("T10", {
    "reservation_id": rid,
    "prediction": "Exactly one seat returned",
    "before": before,
    "after": after,
    "response": response,
    "result": "PASS" if response.get("status") == "canceled" and after == before-1 else "FAIL"
})

# T11: overlapping cancellation requests.
rid2 = active()
before = count()

with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    responses = list(pool.map(lambda _: cancel(rid2), range(5)))

results = [wait_cancel(r) for r in responses]
after = count()

save("T11", {
    "reservation_id": rid2,
    "prediction": "Only one cancellation returns a seat",
    "before": before,
    "after": after,
    "responses": results,
    "result": "PASS" if after == before-1 and sum(r.get("status") == "canceled" for r in results)==1 else "FAIL"
})

# Refill Heat to five confirmed reservations.
for _ in range(5):
    if count() >= 5:
        break
    wait_result(reserve(unused(), key()))

# T12: cancellation and competing reservation.
rid3 = active()
attendee = unused()
before = count()

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    a = pool.submit(cancel, rid3)
    b = pool.submit(reserve, attendee, key())
    cancellation = wait_cancel(a.result())
    reservation = wait_result(b.result())

after = count()
logs("T12")

save("T12", {
    "prediction": "No overselling during competing operations",
    "reservation_id": rid3,
    "attendee": attendee,
    "before": before,
    "after": after,
    "cancellation": cancellation,
    "reservation": reservation,
    "result": "PASS" if before == 5 and cancellation.get("status") == "canceled" and after in (4,5) and after == before-1+int(reservation.get("status")=="confirmed") else "FAIL"
})

# T13: unknown and previously canceled reservations.
before = count()
unknown = cancel(str(uuid.uuid4()))
nonconfirmed = wait_cancel(cancel(rid3))
after = count()

save("T13", {
    "prediction": "Invalid cancellations return no seats",
    "before": before,
    "after": after,
    "unknown": unknown,
    "nonconfirmed": nonconfirmed,
    "result": "PASS" if unknown.get("http_status")==404 and nonconfirmed.get("status")=="rejected" and before==after else "FAIL"
})

# T14: force failure during cancellation transaction.
rid4 = active()
before = count()

sql("""
CREATE OR REPLACE FUNCTION m2_fail_cancel()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status='canceled' THEN
        RAISE EXCEPTION 'T14 controlled cancellation failure';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER m2_t14_failure
BEFORE UPDATE ON cancellations
FOR EACH ROW EXECUTE FUNCTION m2_fail_cancel();
""")

try:
    response = cancel(rid4)
    time.sleep(8)
    pending = api("/api/cancellations/" + response["id"])
    during = count()
    failure_logged = "T14 controlled cancellation failure" in logs("T14")
finally:
    sql("DROP TRIGGER IF EXISTS m2_t14_failure ON cancellations; DROP FUNCTION IF EXISTS m2_fail_cancel();")

recovered = wait_cancel(response)
repeated = wait_cancel(cancel(rid4))
after = count()

save("T14", {
    "prediction": "Rollback followed by one successful seat return",
    "reservation_id": rid4,
    "before": before,
    "during_failure": during,
    "pending": pending,
    "recovered": recovered,
    "repeated": repeated,
    "after": after,
    "failure_logged": failure_logged,
    "result": "PASS" if before==during and failure_logged and pending.get("status")=="pending" and recovered.get("status")=="canceled" and repeated.get("status")=="rejected" and after==before-1 else "FAIL"
})

# Restore original event capacity.
sql("UPDATE events SET capacity=30 WHERE event_id='EVT-HEAT';")

print("Cancellation and transaction tests finished.")
print("Original Miami Heat capacity restored to 30.")
