import json
import urllib.request
import urllib.error
import concurrent.futures
import subprocess
import time
from pathlib import Path

BASE = "http://127.0.0.1:8001"
OUT = Path("evidence/m2")
OUT.mkdir(parents=True, exist_ok=True)

def sql(query):
    return subprocess.check_output([
        "docker", "compose", "exec", "-T", "postgres",
        "psql", "-U", "fanfest", "-d", "campus_fanfest",
        "-v", "ON_ERROR_STOP=1", "-c", query
    ], text=True)

def api(path, data=None, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers=headers
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"http_status": e.code, "error": e.read().decode()}

def reserve(attendee, key):
    return api("/api/reservations", {
        "event_id": "EVT-HEAT",
        "attendee_id": attendee
    }, key)

def wait_result(result):
    if "request_id" not in result:
        return result
    for _ in range(120):
        r = api("/api/reservations/" + result["request_id"])
        if r.get("status") in ("confirmed", "rejected"):
            return r
        time.sleep(0.5)
    return r

def save(name, result):
    (OUT / (name + ".json")).write_text(
        json.dumps(result, indent=2)
    )
    print(name, result.get("result", "RECORDED"))

def snapshot():
    return sql("""
    SELECT e.event_id, e.capacity,
    COUNT(r.reservation_id) FILTER
    (WHERE r.status='confirmed') AS confirmed
    FROM events e LEFT JOIN reservations r
    ON e.event_id=r.event_id
    GROUP BY e.event_id ORDER BY e.event_id;
    """)

print("Starting Milestone 2 tests...")
before = snapshot()

sql("UPDATE events SET capacity=5 WHERE event_id='EVT-HEAT';")

with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
    responses = list(pool.map(
        lambda i: reserve(f"ATT-{1001+i}", f"m2-t01-{i}"),
        range(20)
    ))

results = [wait_result(r) for r in responses]
confirmed = [r for r in results if r.get("status") == "confirmed"]
rejected = [r for r in results if r.get("status") == "rejected"]

save("T01", {
    "prediction": "5 confirmed and 15 rejected",
    "confirmed": len(confirmed),
    "rejected": len(rejected),
    "before": before,
    "after": snapshot(),
    "requests": results,
    "result": "PASS" if len(confirmed)==5 and len(rejected)==15 else "FAIL"
})

if not confirmed:
    raise RuntimeError("No confirmed reservations. Inspect T01.")

winner = confirmed[0]
attendee = winner["attendee_id"]
index = int(attendee.split("-")[1]) - 1001

before = snapshot()
duplicate = reserve(attendee, f"m2-t01-{index}")
after = snapshot()

save("T02", {
    "prediction": "Same request ID and unchanged capacity",
    "original": winner,
    "duplicate": duplicate,
    "before": before,
    "after": after,
    "result": "PASS" if duplicate.get("request_id")==winner["request_id"] and duplicate.get("duplicate_submission") and before==after else "FAIL"
})

before = snapshot()
second = wait_result(reserve(attendee, "m2-t03"))
after = snapshot()

save("T03", {
    "prediction": "Separate request rejected as duplicate",
    "response": second,
    "before": before,
    "after": after,
    "result": "PASS" if second.get("status")=="rejected" and "already" in (second.get("result_message") or "") and before==after else "FAIL"
})

print("Evidence saved in evidence/m2/")
