# Run from the project root:  python -m tests.test_attendance
import tempfile
from pathlib import Path

from modules import activity_log, attendance, courses, enrollments, storage, students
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

        # setup: 3 students, 1 course, S0001 and S0002 enrolled, S0003 not
        for name in ["Ali", "Dilnoza", "Bek"]:
            students.add_student(name, "Male")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 5, 150)
        enrollments.enroll("S0001", "C001")
        enrollments.enroll("S0002", "C001")

        # first session: two new records
        result = attendance.mark("C001", "2025-01-06",
                                 {"S0001": "Present", "S0002": "Absent"})
        assert result == {"added": 2, "updated": 0}

        # same date again corrects instead of duplicating
        result = attendance.mark("C001", "2025-01-06", {"S0002": "Late"})
        assert result == {"added": 0, "updated": 1}
        assert len(attendance.attendance_view()) == 2

        # validation, and nothing is saved when one entry is wrong
        expect_error(attendance.mark, "C001", "2025-01-06", {"S0003": "Present"})
        expect_error(attendance.mark, "C001", "2025-01-06",
                     {"S0001": "Absent", "S0003": "Present"})
        expect_error(attendance.mark, "C999", "2025-01-06", {"S0001": "Present"})
        expect_error(attendance.mark, "C001", "06/01/2025", {"S0001": "Present"})
        expect_error(attendance.mark, "C001", "2999-01-01", {"S0001": "Present"})
        expect_error(attendance.mark, "C001", "2025-01-06", {"S0001": "Maybe"})
        expect_error(attendance.mark, "C001", "2025-01-06", {})
        view = attendance.attendance_view()
        assert len(view) == 2
        assert view[view["student_id"] == "S0001"].iloc[0]["status"] == "Present"

        # two more sessions
        attendance.mark("C001", "2025-01-08", {"S0001": "Present", "S0002": "Absent"})
        attendance.mark("C001", "2025-01-13", {"S0001": "Absent", "S0002": "Absent"})

        # rates: S0001 attended 2 of 3, S0002 attended 1 of 3 (Late counts)
        assert attendance.student_rate("S0001") == 66.7
        assert attendance.student_rate("S0002", "C001") == 33.3
        assert attendance.student_rate("S0003") is None
        rates = attendance.course_rates("C001")
        assert len(rates) == 2 and rates.loc[0, "student"] == "Ali"
        assert len(attendance.rates_by_student()) == 2

        # low attendance
        assert len(attendance.low_attendance(70, min_sessions=3)) == 2
        assert attendance.low_attendance(70, min_sessions=4).empty
        assert list(attendance.low_attendance(50, min_sessions=3)["student_id"]) == ["S0002"]

        # roster shows saved statuses for a date
        roster = attendance.session_roster("C001", "2025-01-06")
        assert list(roster["status"]) == ["Present", "Late"]
        assert attendance.session_roster("C001", "2025-02-01")["status"].eq("").all()
        expect_error(attendance.session_roster, "C999", "2025-01-06")

        # a dropped student leaves the roster and cannot be marked, history stays
        enrollments.drop_enrollment("E00002")
        assert list(attendance.session_roster("C001", "2025-01-06")["student_id"]) == ["S0001"]
        expect_error(attendance.mark, "C001", "2025-01-15", {"S0002": "Present"})
        assert attendance.student_rate("S0002") == 33.3

        # view columns
        assert "course_name" in attendance.attendance_view().columns

        # activity log: only the four successful saves
        actions = list(activity_log.recent(200)["action"])
        assert actions.count("ATTENDANCE") == 4

        # delete one record entered by mistake; its ID is never reused
        newest = attendance.attendance_view()["attendance_id"].max()
        attendance.delete_record(newest)
        assert newest not in set(attendance.attendance_view()["attendance_id"])
        assert len(attendance.attendance_view()) == 5
        expect_error(attendance.delete_record, newest)
        attendance.mark("C001", "2025-01-15", {"S0001": "Present"})
        assert attendance.attendance_view()["attendance_id"].max() > newest

    print("All attendance tests passed.")


if __name__ == "__main__":
    run()