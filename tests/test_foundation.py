# Quick self-check. Uses a temporary folder, so your real data is never touched.
# Run from the project root:  python -m tests.test_foundation
import tempfile
from pathlib import Path

import pandas as pd

from modules import storage, validation
from modules.schema import TABLES


def expect_error(function, *args):
    try:
        function(*args)
    except validation.ValidationError:
        return
    raise AssertionError("Expected a ValidationError for " + str(args))


def run():
    with tempfile.TemporaryDirectory() as tmp:
        storage.config.CRM_DIR = Path(tmp)

        # storage: empty table, ID generation, save and reload
        df = storage.load("students")
        assert len(df) == 0
        assert storage.next_id("students") == "S0001"

        row = {col: "" for col in TABLES["students"]["columns"]}
        row.update({"student_id": "S0001", "full_name": "Test Student"})
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        storage.save(df, "students")

        assert storage.load("students").loc[0, "student_id"] == "S0001"
        assert storage.next_id("students") == "S0002"

        # every table can be created
        for name in TABLES:
            assert list(storage.load(name).columns) == TABLES[name]["columns"]

    # validation
    assert validation.require_text("  Ali ", "Name") == "Ali"
    expect_error(validation.require_text, "   ", "Name")
    assert validation.check_email("A@b.com") == "a@b.com"
    expect_error(validation.check_email, "not-an-email")
    assert validation.check_email("") == ""
    expect_error(validation.check_phone, "abc")
    assert validation.check_date("2025-01-31") == "2025-01-31"
    expect_error(validation.check_date, "31/01/2025")
    assert validation.check_number("12.5", "Fee") == 12.5
    expect_error(validation.check_number, "-5", "Fee")
    expect_error(validation.check_number, "abc", "Fee")
    expect_error(validation.check_choice, "Maybe", "Status", ["Paid", "Unpaid"])

    print("All foundation tests passed.")


if __name__ == "__main__":
    run()
    