# Run from the project root:  python -m tests.test_sample_data
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd

from modules import (attendance, courses, dashboard, reports, sample_data,
                     storage, students)
from modules.schema import CHOICES, RECORD_TABLES, TABLES
from modules.validation import ValidationError


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)
        today = date(2025, 3, 10)  # a Monday

        assert sample_data.is_empty()
        made = sample_data.load(today)
        assert made["students"] == 1500 and made["courses"] == 48
        assert made["attendance"] > 20000 and made["payments"] > 2000

        # every ID is unique and every link points to a real record
        people = storage.load("students")
        ids = set(people["student_id"])
        course_ids = set(storage.load("courses")["course_id"])
        assert people["student_id"].is_unique and people["email"].is_unique
        for table, key in [("enrollments", "enrollment_id"),
                           ("attendance", "attendance_id"), ("payments", "payment_id")]:
            df = storage.load(table)
            assert df[key].is_unique
            assert set(df["student_id"]) <= ids and set(df["course_id"]) <= course_ids
        courses_table = storage.load("courses")
        assert (courses_table["instructor"] != "").all()

        # dropdown values are ones the forms accept
        for column, choices in [("gender", "gender"), ("status", "student_status")]:
            assert set(people[column]) <= set(CHOICES[choices])
        # every column of every record table is filled by at least one row
        for table in RECORD_TABLES:
            filled = storage.load(table)
            assert all((filled[column] != "").any() for column in TABLES[table]["columns"])

        # seats follow the business rules
        stats = courses.courses_with_stats()
        assert (stats["seats_left"] >= 0).all()
        enrolls = storage.load("enrollments")
        waiting = enrolls[enrolls["status"] == "Waitlist"].groupby("course_id").size()
        for _, course in stats.iterrows():
            assert (course["status"] == "Full") == (course["seats_left"] == 0)
            assert course["course_id"] not in waiting or course["seats_left"] == 0
        assert not enrolls.duplicated(["student_id", "course_id"]).any()
        enrolled_now = enrolls[enrolls["status"].isin(["Active", "Waitlist"])]
        active_people = set(people[people["status"] == "Active"]["student_id"])
        assert set(enrolled_now["student_id"]) <= active_people

        # dates make sense
        assert (storage.load("attendance")["date"] < today.isoformat()).all()
        pay = storage.load("payments")
        assert (pay["paid_date"] <= today.isoformat()).all()
        assert (pay["invoice_date"] <= pay["due_date"]).all()
        due = pd.to_numeric(pay["amount_due"])
        assert (pd.to_numeric(pay["amount_paid"]) <= due).all()
        joined = enrolls.merge(people[["student_id", "registered_on"]], on="student_id")
        assert (joined["registered_on"] <= joined["enroll_date"]).all()

        numbers = dashboard.kpis(today.isoformat())
        assert numbers["at_risk"] > 0 and numbers["overdue_count"] > 0

        # summaries agree with the headline numbers
        departments = dashboard.department_summary(today.isoformat())
        assert len(departments) == 6
        assert departments["enrolled"].sum() == numbers["seats_filled"]
        assert departments["capacity"].sum() == numbers["seats_total"]
        assert round(departments["billed"].sum(), 2) == numbers["billed"]
        assert round(departments["collected"].sum(), 2) == numbers["collected"]

        rates = attendance.rates_by_course()
        assert len(rates) == 48 and list(rates["rate"]) == sorted(rates["rate"])
        assert not dashboard.classes_on(today.isoformat()).empty

        # the wide analysis table has one row per enrollment
        tables = {name: storage.load(name) for name in RECORD_TABLES}
        flat = reports.flat_table(tables, today)
        assert len(flat) == len(enrolls) and flat.shape[1] == 37
        assert flat["sessions"].sum() == len(tables["attendance"])

        # the same seed and day always give the same data
        again = sample_data.generate(today)
        assert again["attendance"].equals(sample_data.generate(today)["attendance"])

        # new records continue the numbering
        assert students.add_student("New Person", "Female") == "S1501"

        # loading again must never overwrite anything
        try:
            sample_data.load(today)
        except ValidationError:
            pass
        else:
            raise AssertionError("Sample data overwrote existing records")
        assert len(storage.load("students")) == 1501

    print("All sample data tests passed.")


if __name__ == "__main__":
    run()
