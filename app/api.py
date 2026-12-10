from pathlib import Path
from uuid import uuid4
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from redis import Redis
from redis.exceptions import RedisError
from app.config import REDIS_URL, STREAM_KEY
from app.db import connection

app = FastAPI(title="Campus Fan Fest Reservation API", version="0.1.0")
redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class ReservationInput(BaseModel):
    event_id: str = Field(min_length=1, max_length=40)
    attendee_id: str = Field(min_length=1, max_length=40)

    @field_validator("event_id", "attendee_id")
    @classmethod
    def strip_identifiers(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Identifier cannot be blank")
        return value

@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/health")
def health():
    try:
        redis_client.ping()
        with connection() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "api": "up", "redis": "up", "postgres": "up"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Dependency unavailable: {type(exc).__name__}")

@app.get("/api/events")
def list_events():
    with connection() as conn:
        rows = conn.execute("""
            SELECT e.event_id, e.event_name, e.campus, e.venue, e.capacity,
                   COUNT(r.reservation_id) FILTER (WHERE r.status='confirmed') AS confirmed,
                   e.capacity - COUNT(r.reservation_id) FILTER (WHERE r.status='confirmed') AS available
            FROM events e LEFT JOIN reservations r ON r.event_id=e.event_id
            GROUP BY e.event_id ORDER BY e.event_id
        """).fetchall()
    return rows

@app.post("/api/reservations", status_code=202)
def create_reservation(payload: ReservationInput, idempotency_key: str = Header(..., alias="Idempotency-Key")):
    idempotency_key = idempotency_key.strip()
    if not idempotency_key or len(idempotency_key) > 100:
        raise HTTPException(status_code=400, detail="Idempotency-Key must contain 1 to 100 non-whitespace characters")
    request_id = uuid4()
    duplicate_submission = False
    with connection() as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (idempotency_key,))
            existing = conn.execute("SELECT request_id, status, result_message, event_id, attendee_id FROM reservation_requests WHERE idempotency_key=%s", (idempotency_key,)).fetchone()
            if existing:
                request_id = existing["request_id"]
                duplicate_submission = True
                if existing["event_id"] != payload.event_id or existing["attendee_id"] != payload.attendee_id:
                    raise HTTPException(
                        status_code=409,
                        detail="This Idempotency-Key was already used for a different event or attendee.",
                    )
                if existing["status"] != "pending":
                    return {"request_id": str(request_id), "status": existing["status"], "message": existing["result_message"], "duplicate_submission": True}
            else:
                if not conn.execute("SELECT 1 FROM events WHERE event_id=%s", (payload.event_id,)).fetchone():
                    raise HTTPException(status_code=404, detail="Unknown event_id")
                if not conn.execute("SELECT 1 FROM attendees WHERE attendee_id=%s", (payload.attendee_id,)).fetchone():
                    raise HTTPException(status_code=404, detail="Unknown attendee_id")
                conn.execute("""
                    INSERT INTO reservation_requests(request_id,idempotency_key,event_id,attendee_id,status)
                    VALUES (%s,%s,%s,%s,'pending')
                """, (request_id, idempotency_key, payload.event_id, payload.attendee_id))
    try:
        # A retry with the same key republishes the same durable request ID; the worker is idempotent.
        redis_client.xadd(STREAM_KEY, {"request_id": str(request_id)})
    except RedisError:
        raise HTTPException(status_code=503, detail="Request remains pending but could not be queued. Retry with the same Idempotency-Key.")
    return {"request_id": str(request_id), "status": "pending", "message": "Request accepted for processing. Check this request ID for the result.", "duplicate_submission": duplicate_submission}

@app.get("/api/reservations/{request_id}")
def get_reservation_status(request_id: str):
    with connection() as conn:
        row = conn.execute("""
            SELECT rr.request_id, rr.event_id, rr.attendee_id, rr.status, rr.result_message,
                   rr.created_at, rr.processed_at, r.reservation_id
            FROM reservation_requests rr LEFT JOIN reservations r ON r.request_id=rr.request_id
            WHERE rr.request_id=%s
        """, (request_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Unknown request_id")
    return {k: (str(v) if k in ("request_id", "reservation_id") and v is not None else v.isoformat() if hasattr(v, "isoformat") else v) for k,v in row.items()}

@app.post('/api/cancellations/{reservation_id}', status_code=202)
def cancel(reservation_id: str):
    from uuid import UUID
    try: rid = UUID(reservation_id)
    except ValueError: raise HTTPException(422, 'Invalid reservation ID')
    cid = uuid4()
    with connection() as conn:
        with conn.transaction():
            if not conn.execute('SELECT 1 FROM reservations WHERE reservation_id=%s',(rid,)).fetchone():
                raise HTTPException(404,'Unknown reservation')
            conn.execute('INSERT INTO cancellations(id,reservation_id) VALUES (%s,%s)',(cid,rid))
    try: redis_client.xadd(STREAM_KEY, {'cancellation_id':str(cid)})
    except RedisError: raise HTTPException(503, 'Cancellation saved; worker reconciliation will retry')
    return {'id':str(cid),'status':'pending'}

@app.get('/api/cancellations/{cid}')
def cancellation_status(cid: str):
    with connection() as conn:
        row=conn.execute('SELECT * FROM cancellations WHERE id=%s',(cid,)).fetchone()
    if not row: raise HTTPException(404,'Unknown cancellation')
    return row

class VenueInput(BaseModel):
    venue: str = Field(min_length=1,max_length=150)

@app.post('/api/heat/venue',status_code=202)
def change_venue(payload: VenueInput):
    cid=uuid4()
    with connection() as conn:
        with conn.transaction():
            event=conn.execute("SELECT * FROM events WHERE event_id='EVT-HEAT' FOR UPDATE").fetchone()
            conn.execute('INSERT INTO venue_changes(id,event_id,old_venue,new_venue) VALUES (%s,%s,%s,%s)',(cid,event['event_id'],event['venue'],payload.venue))
            conn.execute("UPDATE events SET venue=%s WHERE event_id='EVT-HEAT'",(payload.venue,))
            conn.execute("INSERT INTO notifications(change_id,attendee_id) SELECT %s,attendee_id FROM reservations WHERE event_id='EVT-HEAT' AND status='confirmed'",(cid,))
    try: redis_client.xadd('notifications',{'change_id':str(cid)})
    except RedisError: raise HTTPException(503,'Change saved; notification reconciliation will retry')
    return {'change_id':str(cid),'status':'pending'}
