CREATE TABLE IF NOT EXISTS cancellations (id uuid PRIMARY KEY, reservation_id uuid NOT NULL REFERENCES reservations, status text NOT NULL DEFAULT 'pending', created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS venue_changes (id uuid PRIMARY KEY, event_id text REFERENCES events, old_venue text NOT NULL, new_venue text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS notifications (change_id uuid REFERENCES venue_changes, attendee_id text REFERENCES attendees, delivered_at timestamptz, PRIMARY KEY(change_id,attendee_id));
