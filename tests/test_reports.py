# Filtered reports.  Run from the project root:  python -m tests.test_reports
import tempfile
from datetime import date
from pathlib import Path

from modules import attendance, courses, enrollments, payments, reports, storage, students
from modules.schema import RECORD_TABLES


def tables():
    return {name: storage.load(name) for name in RECORD_TABLES}


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)

        # an empty center must not crash anything
        data = reports.filtered()
        assert all(view.empty for view in data.values())
        assert reports.enrollment_summary(data["enrollments"]).empty
        assert reports.attendance_summary(data["attendance"]).empty
        assert reports.payment_summary(data["payments"]).empty
        assert reports.at_risk().empty and reports.flat_table(tables()).empty

        students.add_student("Ali", "Male", "2005-03-10")
        students.add_student("Dilnoza", "Female")
        courses.add_course("Python Basics", "Programming", "Beginner", "A", 5, 150)
        courses.add_course("English Basics", "Languages", "Beginner", "B", 5, 100)
        enrollments.enroll("S0001", "C001")
        enrollments.enroll("S0002", "C002")
        flat = reports.flat_table(tables())                 # no attendance or invoices
        assert len(flat) == 2 and list(flat["sessions"]) == [0, 0]

        for day, mark in [("2025-01-06", "Present"), ("2025-01-08", "Absent"),
                          ("2025-02-03", "Absent")]:
            attendance.mark("C001", day, {"S0001": mark})
        attendance.mark("C002", "2025-01-07", {"S0002": "Late"})
        payments.create_invoice("S0001", "C001", 150, "2025-02-01")
        payments.create_invoice("S0002", "C002", 100, "2999-01-01")
        payments.record_payment("P00002", 40, "Cash", "2025-01-10")

        # filters by department, course and date
        assert reports.course_ids("Programming") == {"C001"}
        assert reports.course_ids("All", "C002") == {"C002"}
        assert len(reports.filtered()["attendance"]) == 4
        assert len(reports.filtered("Programming")["attendance"]) == 3
        january = reports.filtered("Programming", start="2025-01-01", end="2025-01-31")
        assert len(january["attendance"]) == 2 and january["payments"].empty
        today = date.today().isoformat()
        assert len(reports.filtered(start=today)["enrollments"]) == 2

        # summaries per course and per department
        data = reports.filtered()
        by_course = reports.enrollment_summary(data["enrollments"])
        assert list(by_course["Active"]) == [1, 1]
        rates = reports.attendance_summary(data["attendance"])
        assert list(rates["rate"]) == [33.3, 100.0]
        assert list(reports.department_attendance(rates)["department"]) == [
            "Languages", "Programming"]
        money = reports.payment_summary(data["payments"])
        assert list(money["billed"]) == [150, 100] and list(money["collected"]) == [0, 40]
        assert list(money["overdue_amount"]) == [150, 0]
        assert reports.by_department(money, ["billed"])["billed"].sum() == 250

        # students at risk, limited to the chosen courses
        assert list(reports.at_risk()["student_id"]) == ["S0001"]
        assert list(reports.at_risk("Programming")["student_id"]) == ["S0001"]
        assert reports.at_risk("Languages").empty

        flat = reports.flat_table(tables(), date(2025, 3, 10))
        assert flat.loc[0, "age"] == 20 and flat.loc[0, "attendance_rate"] == 33.3
        assert flat.loc[1, "balance"] == 60

    print("All report tests passed.")


if __name__ == "__main__":
    run()
