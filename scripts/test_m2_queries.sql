\echo === Q01: Filtering and Join ===

SELECT a.attendee_id, a.display_name, e.event_name, r.status
FROM reservations r
JOIN attendees a ON r.attendee_id = a.attendee_id
JOIN events e ON r.event_id = e.event_id
WHERE r.status = 'confirmed';

\echo === Q02: Aggregate Report ===

SELECT e.event_id, e.event_name, e.capacity,
COUNT(r.reservation_id) FILTER
(WHERE r.status = 'confirmed') AS confirmed,
e.capacity - COUNT(r.reservation_id) FILTER
(WHERE r.status = 'confirmed') AS available
FROM events e
LEFT JOIN reservations r ON e.event_id = r.event_id
GROUP BY e.event_id
ORDER BY e.event_id;

\echo === Campus Fragmentation ===

CREATE OR REPLACE VIEW north_campus_events AS
SELECT * FROM events WHERE campus = 'North Campus';

CREATE OR REPLACE VIEW south_campus_events AS
SELECT * FROM events WHERE campus = 'South Campus';

\echo === North Campus ===
SELECT * FROM north_campus_events;

\echo === South Campus ===
SELECT * FROM south_campus_events;

\echo === Q03: Reconstruction ===

SELECT * FROM north_campus_events
UNION ALL
SELECT * FROM south_campus_events;

\echo === Fragment Completeness ===

SELECT
(SELECT COUNT(*) FROM events) AS original_count,
(SELECT COUNT(*) FROM north_campus_events) +
(SELECT COUNT(*) FROM south_campus_events)
AS reconstructed_count;

\echo === Fragment Overlap: Expected Zero ===

SELECT COUNT(*) AS overlapping_events
FROM north_campus_events n
JOIN south_campus_events s
ON n.event_id = s.event_id;

\echo === Index Experiment: 100000 Synthetic Rows ===

CREATE TEMP TABLE m2_index_test AS
SELECT i AS id,
'ATT-' || i AS attendee_id,
CASE WHEN i % 2 = 0 THEN 'North Campus'
ELSE 'South Campus' END AS campus
FROM generate_series(1,100000) AS i;

ANALYZE m2_index_test;

\echo === Query Plan BEFORE Index ===

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM m2_index_test
WHERE attendee_id = 'ATT-50000';

CREATE INDEX m2_attendee_index
ON m2_index_test(attendee_id);

ANALYZE m2_index_test;

\echo === Query Plan AFTER Index ===

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM m2_index_test
WHERE attendee_id = 'ATT-50000';

DROP TABLE m2_index_test;

\echo === SQL Experiments Completed ===
