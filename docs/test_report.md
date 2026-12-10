# Test report

Reported terminal results, not independently rerun. Raw evidence is retained on the student Mac.

- T01: PASS — 20 concurrent Heat requests for five seats; five confirmed, fifteen rejected. Evidence: evidence/m2/T01.json
- T02: PASS — Repeat identical key and payload; same request ID, no extra seat. Evidence: evidence/m2/T02.json
- T03: PASS — New key for same attendee/event; rejected, no extra seat. Evidence: evidence/m2/T03.json
- T04: PASS — Trigger raises after reservation insertion; pending and unchanged seats, then retry confirmed. Evidence: evidence/m2/T04.json
- T05: PASS — Unknown event; invalid request rejected, unchanged seat counts. Evidence: evidence/m2/T05.json
- T06: PASS — Unknown attendee; invalid request rejected, unchanged seat counts. Evidence: evidence/m2/T06.json
- T07: PASS — Missing attendee field; invalid request rejected, unchanged seat counts. Evidence: evidence/m2/T07.json
- T08: PASS — Stop processor, submit WWE request, observe pending, restart and confirm. Evidence: evidence/m2/T08.json
- T09: PASS — XADD processed request ID again; acknowledgment logged, unchanged seats. Evidence: evidence/m2/T09.json
- T10: PASS — Cancel confirmed Heat reservation; one seat returned. Evidence: evidence/m2/T10.json
- T11: PASS — Five overlapping cancellations; exactly one succeeds, one seat returned. Evidence: evidence/m2/T11.json
- T12: PASS — Refill to five; concurrently cancel and reserve; final count four or five, no oversell. Exact ordering is in local evidence and not independently inspected. Evidence: evidence/m2/T12.json
- T13: PASS — Unknown UUID and previously canceled reservation; 404 and rejected, unchanged seats. Evidence: evidence/m2/T13.json
- T14: PASS — Trigger raises during cancellation update; rollback preserves seat, retry returns one, repeat rejected. Evidence: evidence/m2/T14.json

- N01: PASS — Normal change to Room B; eligible recipients delivered, capacity unchanged. Evidence: evidence/m3/N01.json
- N02: PASS — Stop notification worker; Room C change creates pending records; restart delivers. Evidence: evidence/m3/N02.json
- N03: PASS — Replay Room C change ID with XADD; delivery records unchanged. Evidence: evidence/m3/N03.json
- N04: PASS — Room D change gets distinct ID and separate deliveries; old records unchanged. Evidence: evidence/m3/N04.json
- N05: PASS — Room E: claim message manually, commit simulated delivery records, omit XACK, restart worker; pending clears and records unchanged. This is a simulated commit/ack interruption, not an actual crash at the instruction. Evidence: evidence/m3/N05.json

All four service restarts and R01–R04 reported PASS; clean install PASS. Q01 six rows; Q02 Heat 4/30, 49ers 1/49, WWE 1/16. Q03 3/3 reconstructed, zero overlap. Index 3.793 ms to 0.024 ms on 100000 synthetic rows. Incident: capacity control prevented oversell in reported tests; exact T12 order requires local logs.
