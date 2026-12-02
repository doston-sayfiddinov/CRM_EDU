# Run from the project root:  python -m tests.test_enrollments
import tempfile
from pathlib import Path

from modules import (activity_log, attendance, courses, enrollments, payments, storage,
                     students)
from modules.validation import ValidationError


def expect_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except ValidationError:
        return
    raise AssertionError("Expected a ValidationError")


def status_of(enrollment_id):
    return enrollments.get_enrollment(enrollment_id)["status"]


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)

        # setup: 3 active students, 1 inactive, 1 open course (2 seats), 1 closed course
        for name in ["Ali", "Dilnoza", "Bek"]:
            students.add_student(name, "Male")
        students.add_student("Inactive Person", "Male", status="Inactive")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 2, 150)
        courses.add_course("Old Course", "Programming", "Beginner", "Jasur Rakhimov", 5, 100,
                           "", "Closed")

        # enroll until the course is full, then the waitlist starts
        assert enrollments.enroll("S0001", "C001") == ("E00001", "Active")
        assert enrollments.enroll("S0002", "C001") == ("E00002", "Active")
        assert courses.get_course("C001")["status"] == "Full"
        assert enrollments.enroll("S0003", "C001") == ("E00003", "Waitlist")

        # rules
        expect_error(enrollments.enroll, "S0001", "C001")     # already enrolled
        expect_error(enrollments.enroll, "S0003", "C001")     # already waiting
        expect_error(enrollments.enroll, "S9999", "C001")     # unknown student
        expect_error(enrollments.enroll, "S0001", "C999")     # unknown course
        expect_error(enrollments.enroll, "S0004", "C001")     # inactive student
        expect_error(enrollments.enroll, "S0003", "C002")     # closed course

        # drop an active enrollment: the waitlisted student is promoted
        enrollments.drop_enrollment("E00001")
        assert status_of("E00001") == "Dropped"
        assert status_of("E00003") == "Active"
        assert courses.get_course("C001")["status"] == "Full"
        expect_error(enrollments.drop_enrollment, "E00001")   # already dropped
        expect_error(enrollments.drop_enrollment, "E99999")   # unknown

        # a dropped student can enroll again (course is full, so Waitlist)
        assert enrollments.enroll("S0001", "C001") == ("E00004", "Waitlist")

        # complete: frees a seat and promotes the waiting student
        enrollments.complete_enrollment("E00002")
        assert status_of("E00002") == "Completed"
        assert status_of("E00004") == "Active"
        expect_error(enrollments.complete_enrollment, "E00002")

        # dropping the last waitlist-free enrollment reopens the course
        enrollments.drop_enrollment("E00004")
        assert courses.enrolled_count("C001") == 1
        assert courses.get_course("C001")["status"] == "Open"

        # views and cross-module rules
        assert len(enrollments.student_enrollments("S0001")) == 2
        view = enrollments.enrollments_view()
        assert len(view) == 4 and view.loc[0, "student"] == "Ali"
        expect_error(students.delete_student, "S0001")         # has enrollments
        expect_error(courses.delete_course, "C001")            # has enrollments

        # activity log
        actions = list(activity_log.recent(200)["action"])
        assert actions.count("ENROLL") == 4
        assert actions.count("DROP") == 2
        assert actions.count("COMPLETE") == 1
        assert actions.count("PROMOTE") == 2

        # delete: an entry made by mistake, with no attendance or invoice
        for name in ["Sara", "Timur"]:
            students.add_student(name, "Female")
        courses.add_course("Statistics", "Data", "Beginner", "Jasur Rakhimov", 1, 90)
        first, _ = enrollments.enroll("S0005", "C003")
        waiting, status = enrollments.enroll("S0006", "C003")
        assert status == "Waitlist"
        enrollments.delete_enrollment(first)            # the seat goes to the waitlist
        assert enrollments.get_enrollment(first) is None
        assert status_of(waiting) == "Active"
        assert courses.get_course("C003")["status"] == "Full"
        expect_error(enrollments.delete_enrollment, first)

        # blocked while attendance or an invoice exists for it
        attendance.mark("C003", "2025-01-06", {"S0006": "Present"})
        expect_error(enrollments.delete_enrollment, waiting)
        attendance.delete_record("A000001")
        payments.create_invoice("S0006", "C003", 90, "2025-02-01")
        expect_error(enrollments.delete_enrollment, waiting)
        payments.delete_invoice("P00001")
        enrollments.delete_enrollment(waiting)
        assert courses.get_course("C003")["status"] == "Open"

        # the ID of a deleted enrollment is never given out again
        again, _ = enrollments.enroll("S0006", "C003")
        assert again not in (first, waiting)

    print("All enrollment tests passed.")


if __name__ == "__main__":
    run()