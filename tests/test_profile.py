# Run from the project root:  python -m tests.test_profile
import tempfile
from pathlib import Path

from modules import (attendance, courses, enrollments, payments,
                     profile, storage, students)
from modules.validation import ValidationError


def expect_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except ValidationError:
        return
    raise AssertionError("Expected a ValidationError")


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)

        # nothing exists yet
        assert profile.students_overview().empty
        assert profile.at_risk().empty
        expect_error(profile.get_profile, "S9999")

        # setup: 3 active students, 1 inactive, 2 courses
        for name in ["Ali", "Dilnoza", "Bek"]:
            students.add_student(name, "Male")
        students.add_student("Zafar", "Male", status="Inactive")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 5, 150)
        courses.add_course("English Basics", "Languages", "Beginner", "Jasur Rakhimov", 5, 100)
        enrollments.enroll("S0001", "C001")     # E00001
        enrollments.enroll("S0001", "C002")     # E00002
        enrollments.enroll("S0002", "C001")     # E00003
        enrollments.enroll("S0003", "C002")     # E00004

        # attendance: S0001 80% overall, S0002 0% over 3 sessions, S0003 50% over 2
        attendance.mark("C001", "2025-01-06", {"S0001": "Present", "S0002": "Absent"})
        attendance.mark("C001", "2025-01-08", {"S0001": "Present", "S0002": "Absent"})
        attendance.mark("C001", "2025-01-13", {"S0001": "Absent", "S0002": "Absent"})
        attendance.mark("C002", "2025-01-07", {"S0001": "Present", "S0003": "Present"})
        attendance.mark("C002", "2025-01-09", {"S0001": "Late", "S0003": "Absent"})

        # payments: S0001 owes 100 (overdue), S0002 has an invoice not yet due
        payments.create_invoice("S0001", "C001", 150, "2025-02-01")   # P00001
        payments.record_payment("P00001", 50, "Cash", "2025-01-10")
        payments.create_invoice("S0001", "C002", 100, "2025-02-10")   # P00002
        payments.record_payment("P00002", 100, "Card", "2025-01-11")
        payments.create_invoice("S0002", "C001", 150, "2025-04-01")   # P00003

        today = "2025-03-10"

        # profile of S0001: fine attendance, overdue balance
        data = profile.get_profile("S0001", today)
        assert data["student"]["full_name"] == "Ali"
        assert len(data["enrollments"]) == 2
        assert data["attendance_sessions"] == 5
        assert data["attendance_rate"] == 80.0
        by_course = data["attendance_by_course"]
        assert list(by_course["course_id"]) == ["C001", "C002"]
        assert list(by_course["rate"]) == [66.7, 100.0]
        assert len(data["payments"]) == 2
        assert data["balance"] == {"total_due": 250.0, "total_paid": 150.0,
                                   "balance": 100.0, "overdue_amount": 100.0}
        assert data["flags"] == ["Overdue balance (100.00)"]

        # profile of S0002: low attendance, invoice not due yet
        data = profile.get_profile("S0002", today)
        assert data["attendance_rate"] == 0.0
        assert data["balance"]["balance"] == 150.0
        assert data["balance"]["overdue_amount"] == 0.0
        assert data["flags"] == ["Low attendance (0.0%)"]

        # S0003: low rate but too few sessions to judge, so no flag
        data = profile.get_profile("S0003", today)
        assert data["attendance_rate"] == 50.0 and data["flags"] == []

        # S0004: no records at all
        data = profile.get_profile("S0004", today)
        assert data["attendance_rate"] is None and data["attendance_sessions"] == 0
        assert data["enrollments"].empty and data["payments"].empty
        assert data["attendance_by_course"].empty and data["flags"] == []

        # overview: active students only
        overview = profile.students_overview(today).set_index("student_id")
        assert list(overview.index) == ["S0001", "S0002", "S0003"]
        assert overview.loc["S0001", "overdue_amount"] == 100.0
        assert overview.loc["S0002", "attendance_rate"] == 0.0
        assert overview.loc["S0002", "balance"] == 150.0
        assert overview.loc["S0003", "flags"] == ""
        assert len(profile.students_overview(today, only_active=False)) == 4

        # at-risk list and the effect of the thresholds
        assert list(profile.at_risk(today)["student_id"]) == ["S0001", "S0002"]
        assert list(profile.at_risk("2025-01-15")["student_id"]) == ["S0002"]
        assert list(profile.at_risk(today, 60, 2)["student_id"]) == ["S0001", "S0002", "S0003"]
        assert list(profile.at_risk(today, 70, 9)["student_id"]) == ["S0001"]

    print("All profile tests passed.")


if __name__ == "__main__":
    run()