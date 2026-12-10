INSERT INTO events (event_id, event_name, campus, venue, capacity) VALUES
('EVT-49ERS', 'San Francisco 49ers Fan Watch Party', 'North Campus', 'North Campus Student Center', 49),
('EVT-HEAT', 'Miami Heat Fan Watch Party', 'South Campus', 'South Campus Recreation Hall', 30),
('EVT-WWE', 'WWE History Night: Ric Flair Career Discussion', 'North Campus', 'North Campus Lecture Hall', 16)
ON CONFLICT (event_id) DO NOTHING;

INSERT INTO attendees (attendee_id, display_name) VALUES
('ATT-1001','Jordan Rivera'),('ATT-1002','Taylor Bennett'),('ATT-1003','Morgan Ellis'),('ATT-1004','Casey Brooks'),
('ATT-1005','Riley Foster'),('ATT-1006','Avery Collins'),('ATT-1007','Cameron Hayes'),('ATT-1008','Parker Reed'),
('ATT-1009','Quinn Murphy'),('ATT-1010','Drew Cooper'),('ATT-1011','Skyler James'),('ATT-1012','Rowan Price'),
('ATT-1013','Emerson Ward'),('ATT-1014','Finley Ross'),('ATT-1015','Harper Gray'),('ATT-1016','Dakota Bell'),
('ATT-1017','Reese Perry'),('ATT-1018','Logan Kelly'),('ATT-1019','Sage Howard'),('ATT-1020','Alex Monroe'),
('ATT-1021','Jamie Powell'),('ATT-1022','Kendall Long'),('ATT-1023','Micah Turner'),('ATT-1024','Blake Morgan')
ON CONFLICT (attendee_id) DO NOTHING;
