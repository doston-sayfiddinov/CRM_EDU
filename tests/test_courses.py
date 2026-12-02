# Run from the project root:  python -m tests.test_courses
import tempfile
from pathlib import Path

import pandas as pd

from modules import activity_log, courses, storage
from modules.schema import TABLES
from modules.validation import ValidationError


def expect_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except ValidationError:
        return
    raise AssertionError("Expected a ValidationError")


def add_enrollment(number, student_id, course_id, status):
    """Test helper: put one enrollment row straight into the table."""
    df = storage.load("enrollments")
    row = {col: "" for col in TABLES["enrollments"]["columns"]}
    row.update({"enrollment_id": "E" + str(number).zfill(5),
                "student_id": student_id, "course_id": course_id,
                "status": status})
    storage.save(pd.concat([df, pd.DataFrame([row])], ignore_index=True),
                 "enrollments")


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)

        # courses: add and validation
        c1 = courses.add_course("Python Basics", "Programming", "Beginner",
                                "Jasur Rakhimov", 2, 150, "Mon/Wed 18:00")
        assert c1 == "C001"
        assert courses.get_course("C001")["instructor"] == "Jasur Rakhimov"
        assert courses.get_course("C001")["fee"] == "150.00"
        expect_error(courses.add_course, "A", "B", "Beginner", "Jasur Rakhimov", 0, 10)
        expect_error(courses.add_course, "A", "B", "Beginner", "Jasur Rakhimov", 2.5, 10)
        expect_error(courses.add_course, "A", "B", "Beginner", "Jasur Rakhimov", 5, -1)
        expect_error(courses.add_course, "A", "B", "Expert", "Jasur Rakhimov", 5, 10)
        expect_error(courses.add_course, "python basics", "B", "Beginner", "Jasur Rakhimov", 5, 10)
        assert len(courses.list_courses()) == 1
        courses.add_course("Python Basics", "Programming", "Advanced",
                           "Jasur Rakhimov", 5, 200)   # same name, other level: allowed

        # capacity and seats
        stats = courses.courses_with_stats()
        assert stats.loc[0, "enrolled"] == 0 and stats.loc[0, "seats_left"] == 2
        add_enrollment(1, "S0001", "C001", "Active")
        add_enrollment(2, "S0002", "C001", "Dropped")
        assert courses.enrolled_count("C001") == 1
        stats = courses.courses_with_stats()
        assert stats.loc[0, "seats_left"] == 1
        add_enrollment(3, "S0003", "C001", "Active")
        expect_error(courses.edit_course, "C001", capacity=1)
        courses.edit_course("C001", capacity=2, fee=175)
        assert courses.get_course("C001")["fee"] == "175.00"

        # other edit rules
        expect_error(courses.edit_course, "C001", created_on="2025-01-01")
        expect_error(courses.edit_course, "C001", level="Advanced")   # duplicate
        expect_error(courses.edit_course, "C999", fee=1)

        # search
        assert len(courses.search_courses("python")) == 2
        assert len(courses.search_courses("mon/wed")) == 1
        assert len(courses.search_courses("rakhimov")) == 2
        courses.edit_course("C002", instructor="Nilufar Saidova", room="R101")
        assert courses.get_course("C002")["room"] == "R101"
        assert courses.search_courses("zzz").empty

        # delete rules
        expect_error(courses.delete_course, "C001")        # has enrollments
        courses.delete_course("C002")
        assert courses.get_course("C002") is None

        # activity log
        actions = list(activity_log.recent(100)["action"])
        assert actions.count("DELETE") == 1
        assert actions.count("ADD") == 2

    print("All course tests passed.")


if __name__ == "__main__":
    run()
    