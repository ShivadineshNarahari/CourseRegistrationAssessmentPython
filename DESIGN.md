# Design specification

## Scope and boundary

`EnrollmentService` handles one offering. It exposes learner registration, enrollment, drop, and a read-only state snapshot. There is no HTTP framework, database, frontend, catalog, identity provider, or multi-term model.

## Data and API

- Offering configuration: fixed `capacity` and required `prerequisite` course ID.
- Learner record: learner ID and a set of completed course IDs.
- Enrollment state: insertion-ordered mapping from learner ID to sequence number.
- Waitlist state: FIFO list of learner IDs and their original sequence numbers.
- `register_learner(learner_id, completed_courses)` creates or updates current eligibility.
- `enroll(learner_id)` returns a dictionary with a result `code` (`enrolled`, `waitlisted`, duplicate result, or validation/eligibility error).
- `drop(learner_id)` returns `dropped` and any promoted/skipped learner IDs, or a validation/not-enrolled error.
- `snapshot()` returns capacity, seats available, enrolled IDs in enrollment order, and waitlist IDs in FIFO order.

## Assumptions and policy

A learner is eligible only if their current registered record includes the offering's one required prerequisite. Unknown learners cannot enroll. Eligibility is evaluated at enrollment and re-evaluated at promotion against the latest learner record. An ineligible learner cannot join the queue. If a waitlisted learner later becomes ineligible, they are removed when encountered during promotion, and the scan continues; the first eligible learner is promoted. This skip-and-remove rule prevents a stale ineligible entry from blocking a seat. Completed prerequisites are trusted input in this in-memory slice; there is no external transcript verification.

## Invariants

1. Enrolled learner count never exceeds capacity.
2. A learner appears at most once across enrolled and waitlist state.
3. Only a registered, currently eligible learner can be enrolled.
4. Waitlist order is request insertion order; duplicate attempts do not change that order.
5. A successful drop removes exactly one enrolled learner and promotes at most one eligible learner into the opened seat.
6. Failed validation, eligibility, unknown-learner, and repeated-drop results do not mutate enrollment or queue state.

## Concurrency and persistence

Mutating methods use a reentrant lock so operations are serialized among threads in one Python process. A thread-focused test checks that simultaneous callers do not exceed capacity. This is not a distributed lock and is not sufficient for multiple service processes. A persistent production implementation would use a transaction/row lock or equivalent atomic capacity reservation, and a persistent FIFO ordering key. Restart loses all in-memory data.

## Tradeoffs and follow-up risks

- Single offering and single prerequisite keep the slice bounded.
- Prerequisites are passed as trusted registration data; real systems need authoritative course-completion records.
- The concurrency test is process-local, not a database race test.
- If a drop skips ineligible entries and no eligible learners remain, the seat stays open and the skipped entries are removed.
