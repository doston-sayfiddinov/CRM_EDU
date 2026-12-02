# Run from the project root:  python -m tests.test_students
# Uses a temporary folder, so your real data is never touched.
import tempfile
from pathlib import Path

import pandas as pd

from modules import activity_log, storage, students
from modules.schema import TABLES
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

        # add
        first = students.add_student("Ali Karimov", "Male", "2005-03-10",
                                     "ali@example.com", "+82 10 1234 5678",
                                     "Incheon")
        second = students.add_student("Dilnoza Aliyeva", "Female")
        assert first == "S0001" and second == "S0002"
        assert len(students.list_students()) == 2
        assert students.get_student("S0001")["city"] == "Incheon"
        assert students.get_student("S9999") is None

        # validation rules
        expect_error(students.add_student, "   ", "Male")
        expect_error(students.add_student, "Bad Email", "Male", email="oops")
        expect_error(students.add_student, "Copy", "Male", email="ALI@example.com")
        expect_error(students.add_student, "Future", "Male", birth_date="2999-01-01")
        expect_error(students.add_student, "Gender", "Robot")
        assert len(students.list_students()) == 2     # nothing bad was saved

        # edit
        students.edit_student("S0002", city="Seoul", status="Inactive")
        assert students.get_student("S0002")["city"] == "Seoul"
        assert students.get_student("S0002")["status"] == "Inactive"
        expect_error(students.edit_student, "S0002", email="ali@example.com")
        expect_error(students.edit_student, "S0002", registered_on="2020-01-01")
        expect_error(students.edit_student, "S7777", city="X")
        students.edit_student("S0001", email="ali@example.com")  # own email is fine

        # search
        assert len(students.search_students("ali")) == 2
        assert len(students.search_students("incheon")) == 1
        assert len(students.search_students("", status="Inactive")) == 1
        assert students.search_students("zzz").empty

        # delete: blocked while records exist, allowed otherwise
        row = {col: "" for col in TABLES["enrollments"]["columns"]}
        row.update({"enrollment_id": "E00001", "student_id": "S0001"})
        storage.save(pd.DataFrame([row]), "enrollments")
        expect_error(students.delete_student, "S0001")
        students.delete_student("S0002")
        assert students.get_student("S0002") is None
        expect_error(students.delete_student, "S0002")

        # activity log: 2 adds + 2 edits + 1 more edit + 1 delete (+ own email edit)
        actions = list(activity_log.recent(50)["action"])
        assert actions.count("ADD") == 2
        assert actions.count("DELETE") == 1
        assert actions.count("EDIT") == 2

    print("All student tests passed.")


if __name__ == "__main__":
    run()