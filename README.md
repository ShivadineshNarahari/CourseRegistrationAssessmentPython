# Course Registration: Enrollment and FIFO Waitlist (Python)

A bounded implementation of one course offering's enrollment, drop, and FIFO waitlist promotion workflow. It uses only the Python standard library and an in-memory store, as permitted by the assessment fallback.

## Requirements

- Python 3.10 or newer
- No third-party packages

## Run

From this directory, run:

```sh
python -m unittest discover -s tests -v
python -m src.demo
```

On Windows, if `python` is not on PATH, use `py -3` in place of `python`.

The demo registers two eligible learners, fills a one-seat offering, waitlists the second learner, drops the first, and prints the promotion and final state.

## Behavior and assumptions

- One service instance represents one offering with a fixed positive capacity and one required prerequisite course identifier.
- Call `register_learner(learner_id, completed_courses)` before enrollment. Eligibility is checked against the learner's current completed-course list.
- Eligible learners enroll while a seat is available; otherwise they join the end of the waitlist once.
- Repeated requests return `already_enrolled` or `already_waitlisted` and leave state unchanged.
- On drop, the queue is scanned in FIFO order. A learner who has become ineligible is removed and skipped; the first currently eligible learner is promoted. The drop response reports skipped IDs.
- Invalid requests and drops of non-enrolled learners return structured error codes and do not mutate enrollment or queue state.
- Mutating operations are protected by a process-local lock. State is in memory and lost on restart; the lock does not provide coordination between multiple processes.

See [DESIGN.md](DESIGN.md) for the service boundary, invariants, and tradeoffs, and [AI-USE.md](AI-USE.md) for the AI contribution and verification record.
