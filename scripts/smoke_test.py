"""Basic end-to-end smoke test. Run after `docker compose up --build -d`."""
import time
import uuid
import requests

BASE = "http://localhost:8000"

def main():
    for _ in range(30):
        try:
            if requests.get(f"{BASE}/health", timeout=2).ok:
                break
        except requests.RequestException:
            time.sleep(1)
    else:
        raise SystemExit("API did not become healthy")
    events = requests.get(f"{BASE}/api/events", timeout=5).json()
    assert {e['event_id'] for e in events} >= {'EVT-49ERS','EVT-HEAT','EVT-WWE'}
    key = f"smoke-{uuid.uuid4()}"
    submitted = requests.post(f"{BASE}/api/reservations", headers={'Idempotency-Key':key}, json={'event_id':'EVT-49ERS','attendee_id':'ATT-1001'}, timeout=5)
    submitted.raise_for_status()
    request_id = submitted.json()['request_id']
    for _ in range(20):
        result = requests.get(f"{BASE}/api/reservations/{request_id}", timeout=5).json()
        if result['status'] != 'pending':
            break
        time.sleep(1)
    print({'request_id':request_id,'result':result})
    assert result['status'] in ('confirmed','rejected')

if __name__ == '__main__':
    main()
