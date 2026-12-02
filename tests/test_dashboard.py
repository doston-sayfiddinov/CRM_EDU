# Run from the project root:  python -m tests.test_dashboard
import tempfile
from pathlib import Path

from modules import (attendance, courses, dashboard, enrollments,
                     payments, storage, students)


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)
        today = "2025-03-10"

        # an empty center must not crash anything
        numbers = dashboard.kpis(today)
        assert numbers["students_total"] == 0 and numbers["courses_total"] == 0
        assert numbers["attendance_rate"] is None and numbers["fill_rate"] is None
        assert numbers["billed"] == 0.0 and numbers["at_risk"] == 0
        assert dashboard.enrollments_per_month().empty
        assert dashboard.revenue_by_month().empty
        assert dashboard.department_summary(today).empty
        assert dashboard.waitlisted_courses().empty

        # setup: 4 students (S0004 inactive), 3 courses (C003 closed)
        students.add_student("Ali", "Male")
        students.add_student("Dilnoza", "Female")
        students.add_student("Bek", "Male")
        students.add_student("Zafar", "Male", status="Inactive")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 2, 150)
        courses.add_course("English Basics", "Languages", "Beginner", "Jasur Rakhimov", 5, 100)
        courses.add_course("Old Course", "Programming", "Advanced", "Jasur Rakhimov", 10, 80, "", "Closed")

        enrollments.enroll("S0001", "C001")      # E00001 Active
        enrollments.enroll("S0002", "C001")      # E00002 Active (course now full)
        enrollments.enroll("S0003", "C001")      # E00003 Waitlist
        enrollments.enroll("S0001", "C002")      # E00004 Active
        enrollments.enroll("S0002", "C002")      # E00005 Active

        # give the enrollments known months: 2 in January, none in February, 3 in March
        df = storage.load("enrollments")
        df["enroll_date"] = df["enrollment_id"].map({
            "E00001": "2025-01-10", "E00002": "2025-01-20", "E00003": "2025-03-05",
            "E00004": "2025-03-15", "E00005": "2025-03-20"})
        storage.save(df, "enrollments")

        # attendance: Monday 4 records (3 attended), Wednesday 2 records (1 attended)
        attendance.mark("C001", "2025-01-06", {"S0001": "Present", "S0002": "Absent"})
        attendance.mark("C001", "2025-01-08", {"S0001": "Late", "S0002": "Absent"})
        attendance.mark("C001", "2025-01-13", {"S0001": "Present", "S0002": "Present"})

        # payments: billed 500, collected 190, two invoices overdue on 2025-03-10
        payments.create_invoice("S0001", "C001", 150, "2025-02-01")        # P00001
        payments.record_payment("P00001", 50, "Cash", "2025-01-10")
        payments.create_invoice("S0001", "C002", 100, "2025-02-10")        # P00002
        payments.record_payment("P00002", 100, "Card", "2025-02-12")
        payments.create_invoice("S0002", "C001", 150, "2025-04-01")        # P00003
        payments.create_invoice("S0002", "C002", 100, "2025-02-20")        # P00004
        payments.record_payment("P00004", 40, "Cash", "2025-03-02")

        # headline numbers
        n = dashboard.kpis(today)
        assert n["students_total"] == 4 and n["students_active"] == 3
        assert n["courses_total"] == 3 and n["courses_open"] == 2
        assert n["enrollments_active"] == 4 and n["waitlist"] == 1
        assert n["seats_total"] == 7 and n["seats_filled"] == 4 and n["fill_rate"] == 57.1
        assert n["attendance_records"] == 6 and n["attendance_rate"] == 66.7
        assert n["billed"] == 500.0 and n["collected"] == 190.0
        assert n["outstanding"] == 310.0 and n["collection_rate"] == 38.0
        assert n["overdue_count"] == 2 and n["overdue_amount"] == 160.0
        assert n["at_risk"] == 2

        # enrollments per month, with the empty February filled in
        months = dashboard.enrollments_per_month()
        assert list(months["month"]) == ["2025-01", "2025-02", "2025-03"]
        assert list(months["enrollments"]) == [2, 0, 3]

        # revenue per month (by date of last payment)
        revenue = dashboard.revenue_by_month()
        assert list(revenue["month"]) == ["2025-01", "2025-02", "2025-03"]
        assert list(revenue["collected"]) == [50.0, 100.0, 40.0]

        # departments, waitlist and the day's classes
        departments = dashboard.department_summary(today).set_index("department")
        assert list(departments.index) == ["Languages", "Programming"]
        assert departments.loc["Programming", "enrolled"] == 2
        assert departments["billed"].sum() == 500.0
        waiting = dashboard.waitlisted_courses()
        assert list(waiting["course_id"]) == ["C001"] and list(waiting["waiting"]) == [1]
        assert dashboard.classes_on(today).empty            # no schedules were given
        courses.edit_course("C001", schedule="Mon/Wed 18:00")
        assert list(dashboard.classes_on(today)["course_id"]) == ["C001"]

    print("All dashboard tests passed.")


if __name__ == "__main__":
    run()