# AI-use log — Milestone 1

This log records actual AI-assisted development activity. Add an entry whenever AI materially influences code, design, testing, or submitted writing. Do not claim a test or code review occurred unless it did.

## AI-001 — Initial architecture and project scaffold
- Tool: ChatGPT (OpenAI), GPT-6.
- Purpose: interpret the instructor-provided CYB 3023 final project requirements and propose a reproducible Python, FastAPI, Redis, PostgreSQL, and Docker Compose architecture.
- Prompt/reference: user supplied the complete assignment, milestone requirements, and both add-ons, then asked to complete the project from scratch.
- Relevant output: proposed a browser client, independent API and reservation processor, Redis Streams for asynchronous requests, and PostgreSQL as authoritative storage; generated the initial scaffold in this project.
- Accepted/changed: used the proposed component boundaries and stack. The implementation is an initial draft and must be inspected, run, and explained by the student.
- Verification: pending local startup and test execution. Record actual commands, results, corrections, and evidence in a dated follow-up entry.

## AI-002 — Idempotency validation and reproducibility documentation
- Tool: ChatGPT (OpenAI), GPT-6.
- Purpose: review the generated Milestone 1 implementation and improve the request-key contract and local setup documentation.
- Prompt/reference: user confirmed Docker Desktop was installed and asked to continue completing the project; the supplied assignment requires repeated logical requests not to create extra reservations.
- Relevant output: identified that an idempotency key reused with a different event or attendee should not silently refer to the earlier request; recommended returning a conflict. Also recommended documenting exact local commands and keeping runtime evidence separate from implementation claims.
- Accepted/changed: added a 409 response for an idempotency key reused with a different event/attendee; trimmed and validated event and attendee identifiers; expanded the README with build/start/verify/test/stop/reset commands, database inspection commands, service roles, and known limitations; added `.dockerignore` and an evidence-folder guide.
- Verification: `python3 -m compileall -q app scripts` completed successfully in the authoring environment. Docker Engine is not installed in the authoring environment, so Compose startup and end-to-end behavior remain unverified until run on the student's Mac. No reservation outcome or runtime screenshot is claimed by this entry.

## AI-003 — Local Docker debugging and Milestone 1 verification
- Tool: ChatGPT (OpenAI), GPT-6.
- Purpose: troubleshoot local Docker/PostgreSQL issues and verify the Milestone 1 reservation workflow.
- Prompt/reference: asked for step-by-step assistance completing Milestone 1 and resolving local runtime errors.
- Relevant output: identified a missing event_id and attendee_id in the API idempotency lookup query. Recommended including both fields in the SQL SELECT statement.
- Accepted/changed: updated app/api.py to select request_id, status, result_message, event_id, and attendee_id. Rebuilt the API container. Corrected the PostgreSQL database connection name to campus_fanfest and documented the host port mapping.
- Verification: API, Redis, and PostgreSQL health endpoint reported up. A reservation for ATT-1001 at EVT-49ERS was confirmed and stored in PostgreSQL. Repeating the same idempotency key returned the original confirmed request with duplicate_submission=true. Event availability showed 1 confirmed and 48 available for EVT-49ERS. Database queries confirmed 24 attendees and three fictional events.

## AI-004 — Milestones 2 and 3 implementation draft
ChatGPT assisted with cancellation, venue changes, notification worker, pending recovery and concurrent idempotency locking at the student's request. Static compilation only; runtime verification pending. Student must review, run and record actual results before submission.
