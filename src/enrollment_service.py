"""Thread-safe, in-memory service for one course offering."""

from __future__ import annotations
from threading import RLock
from typing import Any


class EnrollmentService:
    """Manage enrollment and a FIFO waitlist for one offering."""

    def __init__(self, capacity: int, prerequisite: str) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        if not isinstance(prerequisite, str) or not prerequisite.strip():
            raise ValueError("prerequisite must be a non-empty course identifier")
        self._capacity = capacity
        self._prerequisite = prerequisite
        self._learners: dict[str, set[str]] = {}
        self._enrolled: dict[str, int] = {}
        self._waitlist: list[tuple[str, int]] = []
        self._next_sequence = 1
        self._lock = RLock()

    def register_learner(self, learner_id: Any, completed_courses: Any = ()) -> dict[str, Any]:
        if not self._valid_learner_id(learner_id):
            return self._invalid_learner()
        if not isinstance(completed_courses, (list, tuple)) or any(not isinstance(course, str) for course in completed_courses):
            return {"ok": False, "code": "invalid_learner", "message": "completed_courses must be a list of course identifiers"}
        with self._lock:
            self._learners[learner_id] = set(completed_courses)
        return {"ok": True, "code": "learner_registered", "learner_id": learner_id}

    def enroll(self, learner_id: Any) -> dict[str, Any]:
        with self._lock:
            if not self._valid_learner_id(learner_id):
                return self._invalid_learner()
            if learner_id not in self._learners:
                return {"ok": False, "code": "unknown_learner", "message": f"Learner {learner_id} is not registered"}
            if learner_id in self._enrolled:
                return {"ok": True, "code": "already_enrolled", "learner_id": learner_id, "message": "Learner is already enrolled"}
            position = self._position_of(learner_id)
            if position:
                return {"ok": True, "code": "already_waitlisted", "learner_id": learner_id, "position": position, "message": "Learner is already waitlisted"}
            if not self._is_eligible(learner_id):
                return {"ok": False, "code": "prerequisite_not_met", "learner_id": learner_id, "message": f"Learner must complete {self._prerequisite}"}
            if len(self._enrolled) < self._capacity:
                self._enrolled[learner_id] = self._next_sequence
                self._next_sequence += 1
                return {"ok": True, "code": "enrolled", "learner_id": learner_id, "enrolled_count": len(self._enrolled)}
            self._waitlist.append((learner_id, self._next_sequence))
            self._next_sequence += 1
            return {"ok": True, "code": "waitlisted", "learner_id": learner_id, "position": len(self._waitlist)}

    def drop(self, learner_id: Any) -> dict[str, Any]:
        with self._lock:
            if not self._valid_learner_id(learner_id):
                return self._invalid_learner()
            if learner_id not in self._enrolled:
                return {"ok": False, "code": "not_enrolled", "learner_id": learner_id, "message": "Learner is not enrolled; no drop was made"}
            del self._enrolled[learner_id]
            promoted = self._promote_next_eligible()
            return {
                "ok": True, "code": "dropped", "learner_id": learner_id,
                "promoted_learner_id": promoted["learner_id"] if promoted else None,
                "skipped_learner_ids": promoted["skipped_learner_ids"] if promoted else [],
                "enrolled_count": len(self._enrolled), "available_seats": self._capacity - len(self._enrolled),
            }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "capacity": self._capacity,
                "available_seats": self._capacity - len(self._enrolled),
                "enrolled": [learner_id for learner_id, _ in sorted(self._enrolled.items(), key=lambda item: item[1])],
                "waitlist": [learner_id for learner_id, _ in self._waitlist],
            }

    def _promote_next_eligible(self) -> dict[str, Any] | None:
        skipped: list[str] = []
        while self._waitlist:
            learner_id, sequence = self._waitlist.pop(0)
            if self._is_eligible(learner_id):
                self._enrolled[learner_id] = sequence
                return {"learner_id": learner_id, "skipped_learner_ids": skipped}
            skipped.append(learner_id)
        return {"learner_id": None, "skipped_learner_ids": skipped} if skipped else None

    def _is_eligible(self, learner_id: str) -> bool:
        return self._prerequisite in self._learners.get(learner_id, set())

    def _position_of(self, learner_id: str) -> int:
        return next((index for index, (queued_id, _) in enumerate(self._waitlist, start=1) if queued_id == learner_id), 0)

    @staticmethod
    def _valid_learner_id(learner_id: Any) -> bool:
        return isinstance(learner_id, str) and bool(learner_id.strip())

    @staticmethod
    def _invalid_learner() -> dict[str, Any]:
        return {"ok": False, "code": "invalid_learner", "message": "learner_id must be a non-empty string"}
