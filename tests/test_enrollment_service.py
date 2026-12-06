import unittest
from concurrent.futures import ThreadPoolExecutor

from src.enrollment_service import EnrollmentService

PREREQUISITE = "INTRO-101"


def setup_service(capacity=2):
    service = EnrollmentService(capacity=capacity, prerequisite=PREREQUISITE)
    def register(learner_id, eligible=True):
        return service.register_learner(learner_id, [PREREQUISITE] if eligible else [])
    return service, register


class EnrollmentServiceTests(unittest.TestCase):
    def test_enrolls_when_capacity_is_available(self):
        service, register = setup_service(1)
        register("a")
        self.assertEqual(service.enroll("a")["code"], "enrolled")
        self.assertEqual(service.snapshot(), {"capacity": 1, "available_seats": 0, "enrolled": ["a"], "waitlist": []})

    def test_waitlists_eligible_learner_when_full(self):
        service, register = setup_service(1)
        register("a"); register("b")
        service.enroll("a")
        self.assertEqual(service.enroll("b")["code"], "waitlisted")
        self.assertEqual(service.snapshot()["waitlist"], ["b"])

    def test_duplicate_enrollment_and_waitlist_requests_do_not_duplicate(self):
        service, register = setup_service(1)
        register("a"); register("b")
        service.enroll("a")
        self.assertEqual(service.enroll("a")["code"], "already_enrolled")
        service.enroll("b")
        self.assertEqual(service.enroll("b")["code"], "already_waitlisted")
        self.assertEqual(service.snapshot()["waitlist"], ["b"])

    def test_drop_promotes_earliest_eligible_learner_in_fifo_order(self):
        service, register = setup_service(1)
        for learner_id in ("a", "b", "c"):
            register(learner_id); service.enroll(learner_id)
        self.assertEqual(service.drop("a")["promoted_learner_id"], "b")
        self.assertEqual(service.snapshot(), {"capacity": 1, "available_seats": 0, "enrolled": ["b"], "waitlist": ["c"]})

    def test_ineligible_learner_cannot_enroll_or_waitlist(self):
        service, register = setup_service(1)
        register("a"); register("no-prereq", eligible=False)
        service.enroll("a")
        self.assertEqual(service.enroll("no-prereq")["code"], "prerequisite_not_met")
        self.assertEqual(service.snapshot()["waitlist"], [])

    def test_ineligible_queue_entry_is_removed_then_next_eligible_promoted(self):
        service, register = setup_service(1)
        for learner_id in ("a", "b", "c"):
            register(learner_id); service.enroll(learner_id)
        register("b", eligible=False)
        result = service.drop("a")
        self.assertEqual(result["promoted_learner_id"], "c")
        self.assertEqual(result["skipped_learner_ids"], ["b"])
        self.assertEqual(service.snapshot()["enrolled"], ["c"])

    def test_invalid_and_unknown_requests_leave_state_unchanged(self):
        service, register = setup_service(1)
        self.assertEqual(service.enroll("")["code"], "invalid_learner")
        self.assertEqual(service.drop(None)["code"], "invalid_learner")
        self.assertEqual(service.enroll("missing")["code"], "unknown_learner")
        self.assertEqual(service.register_learner("bad", "INTRO-101")["code"], "invalid_learner")
        register("a"); service.enroll("a")
        self.assertEqual(service.snapshot()["enrolled"], ["a"])

    def test_repeated_or_invalid_drop_preserves_state(self):
        service, register = setup_service(1)
        register("a"); register("b")
        service.enroll("a"); service.enroll("b")
        self.assertEqual(service.drop("b")["code"], "not_enrolled")
        service.drop("a")
        after_drop = service.snapshot()
        self.assertEqual(service.drop("a")["code"], "not_enrolled")
        self.assertEqual(service.snapshot(), after_drop)

    def test_invalid_configuration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "capacity"):
            EnrollmentService(capacity=0, prerequisite=PREREQUISITE)
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            EnrollmentService(capacity=1, prerequisite=" ")

    def test_threaded_callers_cannot_oversubscribe_offering(self):
        service, register = setup_service(1)
        for learner_id in ("a", "b", "c", "d"):
            register(learner_id)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(service.enroll, ("a", "b", "c", "d")))
        snapshot = service.snapshot()
        self.assertEqual(sum(result["code"] == "enrolled" for result in results), 1)
        self.assertEqual((len(snapshot["enrolled"]), snapshot["available_seats"], len(snapshot["waitlist"])), (1, 0, 3))


if __name__ == "__main__":
    unittest.main()
