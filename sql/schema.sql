CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    event_name TEXT NOT NULL,
    campus TEXT NOT NULL CHECK (campus IN ('North Campus', 'South Campus')),
    venue TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS attendees (
    attendee_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reservation_requests (
    request_id UUID PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL REFERENCES events(event_id),
    attendee_id TEXT NOT NULL REFERENCES attendees(attendee_id),
    status TEXT NOT NULL CHECK (status IN ('pending', 'confirmed', 'rejected')) DEFAULT 'pending',
    result_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS reservations (
    reservation_id UUID PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES events(event_id),
    attendee_id TEXT NOT NULL REFERENCES attendees(attendee_id),
    request_id UUID NOT NULL UNIQUE REFERENCES reservation_requests(request_id),
    status TEXT NOT NULL CHECK (status IN ('confirmed', 'canceled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    canceled_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_reservation_per_attendee_event
    ON reservations(event_id, attendee_id) WHERE status='confirmed';

CREATE INDEX IF NOT EXISTS idx_requests_status_created ON reservation_requests(status, created_at);
CREATE INDEX IF NOT EXISTS idx_reservations_event_status ON reservations(event_id, status);
CREATE TABLE IF NOT EXISTS cancellations (id uuid PRIMARY KEY, reservation_id uuid NOT NULL REFERENCES reservations, status text NOT NULL DEFAULT 'pending', created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS venue_changes (id uuid PRIMARY KEY, event_id text REFERENCES events, old_venue text NOT NULL, new_venue text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS notifications (change_id uuid REFERENCES venue_changes, attendee_id text REFERENCES attendees, delivered_at timestamptz, PRIMARY KEY(change_id,attendee_id));
