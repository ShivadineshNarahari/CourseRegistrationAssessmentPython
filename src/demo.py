"""Run a small enrollment, waitlist, drop, and promotion example."""

import json

from src.enrollment_service import EnrollmentService


def main() -> None:
    service = EnrollmentService(capacity=1, prerequisite="INTRO-101")
    service.register_learner("learner-a", ["INTRO-101"])
    service.register_learner("learner-b", ["INTRO-101"])

    print("Enroll learner-a:", service.enroll("learner-a"))
    print("Enroll learner-b:", service.enroll("learner-b"))
    print("Drop learner-a:", service.drop("learner-a"))
    print("Final state:")
    print(json.dumps(service.snapshot(), indent=2))


if __name__ == "__main__":
    main()
