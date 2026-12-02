# Rules that protect the records in less common situations.
# Run from the project root:  python -m tests.test_rules
import tempfile
from pathlib import Path

from modules import courses, enrollments, payments, storage, students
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
        for name in ["Ali", "Dilnoza", "Bek", "Zafar"]:
            students.add_student(name, "Male")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 1, 150)
        for student_id in ["S0001", "S0002", "S0003", "S0004"]:
            enrollments.enroll(student_id, "C001")        # 1 seat, 3 waiting

        # more seats: the waitlist moves up, skipping students who are not Active
        students.edit_student("S0002", status="Inactive")
        courses.edit_course("C001", capacity=2)
        assert status_of("E00002") == "Waitlist" and status_of("E00003") == "Active"
        assert courses.get_course("C001")["status"] == "Full"

        # a Closed course takes nobody from the waitlist
        courses.edit_course("C001", status="Closed")
        enrollments.drop_enrollment("E00001")
        assert status_of("E00004") == "Waitlist"
        courses.edit_course("C001", status="Open")        # reopened: seat is filled
        assert status_of("E00004") == "Active"
        assert courses.get_course("C001")["status"] == "Full"

        # final score and end date are saved on completion
        expect_error(enrollments.complete_enrollment, "E00003", 101)
        assert status_of("E00003") == "Active"
        enrollments.complete_enrollment("E00003", 87)
        done = enrollments.get_enrollment("E00003")
        assert done["score"] == "87" and done["end_date"]

        # a payment entered late does not move the last-paid date backwards
        payments.create_invoice("S0004", "C001", 150, "2025-04-01")
        payments.record_payment("P00001", 50, "Cash", "2025-03-05")
        payments.record_payment("P00001", 20, "Cash", "2025-02-01")
        assert payments.get_invoice("P00001")["paid_date"] == "2025-03-05"

        # the ID of a deleted record is never reused
        new_id = students.add_student("Temporary", "Female")
        students.delete_student(new_id)
        assert students.add_student("Next", "Female") != new_id


    print("All rule tests passed.")


if __name__ == "__main__":
    run()
