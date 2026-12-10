import subprocess
import time
import json
import urllib.request
from pathlib import Path

OUT = Path("evidence/m3")
OUT.mkdir(parents=True, exist_ok=True)

def compose(*args):
    return subprocess.check_output(
        ["docker", "compose", *args],
        text=True
    ).strip()

def health():
    with urllib.request.urlopen(
        "http://127.0.0.1:8001/health", timeout=5
    ) as response:
        return json.load(response)

def wait_health():
    for _ in range(60):
        try:
            result = health()
            if result.get("status") == "ok":
                return result
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError("Service recovery timed out")

def snapshot():
    return compose(
        "exec", "-T", "postgres",
        "psql", "-U", "fanfest",
        "-d", "campus_fanfest", "-At",
        "-c",
        """SELECT reservation_id, event_id,
        attendee_id, status FROM reservations
        ORDER BY reservation_id;"""
    )

for service in ["api", "processor", "postgres", "redis"]:
    print("Testing", service, flush=True)

    before = snapshot()
    initial_health = wait_health()

    compose("restart", service)

    recovered = wait_health()
    time.sleep(5)

    after = snapshot()
    services = compose("ps")
    running = compose("ps", "--status", "running", "--services").splitlines()

    result = "PASS" if before == after and service in running else "FAIL"

    evidence = {
        "service": service,
        "prediction": "Service restarts without losing reservation records",
        "initial_health": initial_health,
        "before": before,
        "recovered_health": recovered,
        "after": after,
        "services": services,
        "result": result
    }

    (OUT / f"restart-{service}.json").write_text(
        json.dumps(evidence, indent=2)
    )

    print(service.upper(), result, flush=True)

(OUT / "service-logs.txt").write_text(
    compose("logs", "--no-color", "--tail", "100")
)

print("Service restart experiments completed.")
