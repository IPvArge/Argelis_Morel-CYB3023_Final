from pathlib import Path
import subprocess
import uuid

# Reuse the helper functions without rerunning T01-T03.
source = Path("scripts/test_m2.py").read_text()
exec(source.split('print("Starting Milestone 2 tests...")')[0])

def compose(*args):
    return subprocess.check_output(
        ["docker", "compose", *args], text=True
    )

def invalid_test(name, data):
    before = snapshot()
    response = api("/api/reservations", data, name)
    after = snapshot()
    save(name, {
        "prediction": "Invalid request rejected without allocating a seat",
        "input": data,
        "response": response,
        "before": before,
        "after": after,
        "result": "PASS" if response.get("http_status") in (400, 404, 422) and before == after else "FAIL"
    })

invalid_test("T05", {
    "event_id": "UNKNOWN",
    "attendee_id": "ATT-1001"
})

invalid_test("T06", {
    "event_id": "EVT-HEAT",
    "attendee_id": "UNKNOWN"
})

invalid_test("T07", {
    "event_id": "EVT-HEAT"
})

before = snapshot()

compose("stop", "processor")

try:
    response = api("/api/reservations", {
        "event_id": "EVT-WWE",
        "attendee_id": "ATT-1024"
    }, "m2-t08-" + str(uuid.uuid4()))

    time.sleep(2)

    pending = api("/api/reservations/" + response["request_id"])
    waiting_state = snapshot()
finally:
    compose("start", "processor")

recovered = wait_result(response)

save("T08", {
    "prediction": "Pending while stopped, confirmed after restart",
    "before": before,
    "pending": pending,
    "waiting_state": waiting_state,
    "recovered": recovered,
    "after": snapshot(),
    "result": "PASS" if pending.get("status") == "pending" and recovered.get("status") == "confirmed" and before == waiting_state else "FAIL"
})

request_id = recovered["request_id"]
before = snapshot()

stream = compose(
    "exec", "-T", "processor", "python", "-c",
    "from app.config import STREAM_KEY; print(STREAM_KEY)"
).strip()

message_id = compose(
    "exec", "-T", "redis", "redis-cli",
    "XADD", stream, "*", "request_id", request_id
).strip()

time.sleep(7)

logs = compose("logs", "--no-color", "processor")
after = snapshot()

(OUT / "T09-worker.log").write_text(logs)

save("T09", {
    "prediction": "Redelivery acknowledged without another reservation",
    "request_id": request_id,
    "message_id": message_id,
    "before": before,
    "after": after,
    "result": "PASS" if before == after and any(message_id in line and "acknowledged" in line for line in logs.splitlines()) else "FAIL"
})

print("Recovery evidence saved.")
