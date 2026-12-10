import logging
import os
import time
from uuid import uuid4
from redis import Redis
from redis.exceptions import ResponseError
from app.config import REDIS_URL, STREAM_KEY, CONSUMER_GROUP
from app.db import connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("reservation-worker")
redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
worker_name = os.getenv("WORKER_NAME", "reservation-worker")

def ensure_group():
    try:
        redis_client.xgroup_create(STREAM_KEY, CONSUMER_GROUP, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise

def process(request_id: str):
    with connection() as conn:
        with conn.transaction():
            req = conn.execute("SELECT * FROM reservation_requests WHERE request_id=%s FOR UPDATE", (request_id,)).fetchone()
            if not req:
                log.error("request_id=%s missing from database", request_id)
                return
            if req["status"] != "pending":
                log.info("request_id=%s already terminal status=%s", request_id, req["status"])
                return
            event = conn.execute("SELECT * FROM events WHERE event_id=%s FOR UPDATE", (req["event_id"],)).fetchone()
            # The event row lock serializes seat allocation for this event.
            duplicate = conn.execute("SELECT reservation_id FROM reservations WHERE event_id=%s AND attendee_id=%s AND status='confirmed'", (req["event_id"], req["attendee_id"])).fetchone()
            if duplicate:
                result = "rejected"
                message = "Attendee already has a confirmed reservation for this event."
            else:
                count = conn.execute("SELECT COUNT(*) AS n FROM reservations WHERE event_id=%s AND status='confirmed'", (req["event_id"],)).fetchone()["n"]
                if count >= event["capacity"]:
                    result = "rejected"
                    message = "Event is full; no seat was reserved."
                else:
                    conn.execute("INSERT INTO reservations(reservation_id,event_id,attendee_id,request_id,status) VALUES (%s,%s,%s,%s,'confirmed')", (uuid4(), req["event_id"], req["attendee_id"], request_id))
                    result = "confirmed"
                    message = "Reservation confirmed."
            conn.execute("UPDATE reservation_requests SET status=%s,result_message=%s,processed_at=NOW() WHERE request_id=%s", (result, message, request_id))
    log.info("request_id=%s final_status=%s", request_id, result)

def cancel(cid):
    with connection() as conn:
        with conn.transaction():
            c=conn.execute('SELECT * FROM cancellations WHERE id=%s FOR UPDATE',(cid,)).fetchone()
            if not c or c['status']!='pending': return
            r=conn.execute('SELECT * FROM reservations WHERE reservation_id=%s',(c['reservation_id'],)).fetchone()
            conn.execute('SELECT 1 FROM events WHERE event_id=%s FOR UPDATE',(r['event_id'],))
            changed=conn.execute("UPDATE reservations SET status='canceled',canceled_at=now() WHERE reservation_id=%s AND status='confirmed'",(r['reservation_id'],)).rowcount
            conn.execute('UPDATE cancellations SET status=%s WHERE id=%s',('canceled' if changed else 'rejected',cid))

def main():
    ensure_group()
    log.info("worker_started name=%s stream=%s group=%s", worker_name, STREAM_KEY, CONSUMER_GROUP)
    while True:
        try:
            with connection() as conn:
                for row in conn.execute("SELECT id FROM cancellations WHERE status='pending'").fetchall():
                    redis_client.xadd(STREAM_KEY, {'cancellation_id':str(row['id'])})
            claimed = redis_client.xautoclaim(STREAM_KEY, CONSUMER_GROUP, worker_name, 1000, '0-0', count=10)[1]
            batches = [(STREAM_KEY, claimed)] if claimed else redis_client.xreadgroup(CONSUMER_GROUP, worker_name, {STREAM_KEY: ">"}, count=10, block=5000)
            for _, messages in batches:
                for message_id, fields in messages:
                    request_id = fields.get("request_id")
                    try:
                        if "cancellation_id" in fields: cancel(fields["cancellation_id"])
                        else: process(request_id)
                        # Acknowledge only after the PostgreSQL transaction commits.
                        redis_client.xack(STREAM_KEY, CONSUMER_GROUP, message_id)
                        log.info("message_id=%s request_id=%s acknowledged", message_id, request_id)
                    except Exception:
                        log.exception("message_id=%s request_id=%s processing_failed; left pending", message_id, request_id)
                        time.sleep(1)
        except Exception:
            log.exception("worker_loop_error")
            time.sleep(2)

if __name__ == "__main__":
    main()
