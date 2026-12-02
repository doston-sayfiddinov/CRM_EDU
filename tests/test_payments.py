# Run from the project root:  python -m tests.test_payments
import tempfile
from pathlib import Path

from modules import (activity_log, courses, enrollments, payments, storage,
                     students)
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

        # setup: 5 students, 1 course (fee 150); S0001 to S0003 enrolled, S0003 dropped
        for name in ["Ali", "Dilnoza", "Bek", "Zafar", "Madina"]:
            students.add_student(name, "Male")
        courses.add_course("Python Basics", "Programming", "Beginner", "Jasur Rakhimov", 5, 150)
        for student_id in ["S0001", "S0002", "S0003"]:
            enrollments.enroll(student_id, "C001")
        enrollments.drop_enrollment("E00003")

        # creating invoices and the rules around them
        assert payments.create_invoice("S0001", "C001", 150, "2025-02-01") == "P00001"
        expect_error(payments.create_invoice, "S9999", "C001", 150, "2025-02-01")
        expect_error(payments.create_invoice, "S0001", "C999", 150, "2025-02-01")
        expect_error(payments.create_invoice, "S0004", "C001", 150, "2025-02-01")  # not enrolled
        expect_error(payments.create_invoice, "S0003", "C001", 150, "2025-02-01")  # dropped
        expect_error(payments.create_invoice, "S0001", "C001", 0, "2025-02-01")
        expect_error(payments.create_invoice, "S0001", "C001", -5, "2025-02-01")
        expect_error(payments.create_invoice, "S0001", "C001", "abc", "2025-02-01")
        expect_error(payments.create_invoice, "S0001", "C001", "nan", "2025-02-01")
        expect_error(payments.create_invoice, "S0001", "C001", 150, "01/02/2025")
        expect_error(payments.create_invoice, "S0001", "C001", 150, "2025-02-01")  # duplicate
        assert len(payments.payments_view()) == 1

        # a fresh invoice is Unpaid, and overdue only after its due date
        row = payments.payments_view(today="2025-03-01").iloc[0]
        assert row["status"] == "Unpaid" and row["balance"] == 150.0
        assert row["student"] == "Ali" and row["course_name"] == "Python Basics"
        assert bool(row["overdue"]) is True
        assert bool(payments.payments_view(today="2025-01-15").iloc[0]["overdue"]) is False

        # recording payments
        result = payments.record_payment("P00001", 50, "Cash", "2025-01-10")
        assert result == {"status": "Partial", "balance": 100.0}
        expect_error(payments.record_payment, "P00001", 0, "Cash")
        expect_error(payments.record_payment, "P00001", -1, "Cash")
        expect_error(payments.record_payment, "P00001", 100.01, "Cash")   # over the balance
        expect_error(payments.record_payment, "P00001", "abc", "Cash")
        expect_error(payments.record_payment, "P00001", 10, "Bitcoin")
        expect_error(payments.record_payment, "P00001", 10, "Cash", "2999-01-01")
        expect_error(payments.record_payment, "P00001", 10, "Cash", "10/01/2025")
        expect_error(payments.record_payment, "P99999", 10, "Cash")
        assert payments.get_invoice("P00001")["amount_paid"] == "50.00"   # nothing bad saved

        result = payments.record_payment("P00001", 100, "Card", "2025-01-20")
        assert result == {"status": "Paid", "balance": 0.0}
        expect_error(payments.record_payment, "P00001", 1, "Cash")        # already paid
        paid_row = payments.payments_view(today="2025-03-01").iloc[0]
        assert paid_row["status"] == "Paid" and bool(paid_row["overdue"]) is False
        assert paid_row["method"] == "Card" and paid_row["paid_date"] == "2025-01-20"

        # rounding: 33.33 + 66.67 must be exactly 100.00
        assert payments.create_invoice("S0001", "C001", 100, "2025-02-10") == "P00002"
        payments.record_payment("P00002", 33.33, "Cash", "2025-01-12")
        result = payments.record_payment("P00002", 66.67, "Cash", "2025-01-13")
        assert result["status"] == "Paid" and result["balance"] == 0.0

        # editing an invoice
        assert payments.create_invoice("S0001", "C001", 80, "2025-03-01") == "P00003"
        expect_error(payments.edit_invoice, "P00003", amount_due=-1)
        expect_error(payments.edit_invoice, "P00003", due_date="bad")
        expect_error(payments.edit_invoice, "P00003", amount_paid=50)     # not editable
        expect_error(payments.edit_invoice, "P00003")                     # nothing to change
        expect_error(payments.edit_invoice, "P99999", amount_due=10)
        expect_error(payments.edit_invoice, "P00001", amount_due=100)     # below amount paid
        assert payments.get_invoice("P00003")["amount_due"] == "80.00"
        payments.edit_invoice("P00003", amount_due=90, due_date="2025-03-05")
        assert payments.get_invoice("P00003")["amount_due"] == "90.00"
        assert payments.get_invoice("P00003")["due_date"] == "2025-03-05"

        # a second student with a partly paid invoice
        assert payments.create_invoice("S0002", "C001", 120, "2025-02-15") == "P00004"
        result = payments.record_payment("P00004", 20, "Bank transfer", "2025-02-01")
        assert result == {"status": "Partial", "balance": 100.0}

        # summary and balances (as of 2025-03-10)
        today = "2025-03-10"
        totals = payments.summary(today)
        assert totals["invoices"] == 4
        assert totals["billed"] == 460.0 and totals["collected"] == 270.0
        assert totals["outstanding"] == 190.0
        assert totals["overdue_count"] == 2 and totals["overdue_amount"] == 190.0
        assert totals["collection_rate"] == 58.7

        assert payments.student_balance("S0001", today) == {
            "total_due": 340.0, "total_paid": 250.0, "balance": 90.0,
            "overdue_amount": 90.0}
        assert payments.student_balance("S0002", today)["balance"] == 100.0
        assert payments.student_balance("S0004", today)["total_due"] == 0.0

        late = payments.overdue_view(today)
        assert list(late["payment_id"]) == ["P00004", "P00003"]
        assert list(payments.overdue_view("2025-03-01")["payment_id"]) == ["P00004"]

        # a student who completed the course can be billed
        enrollments.enroll("S0005", "C001")
        enrollments.complete_enrollment("E00004")
        assert payments.create_invoice("S0005", "C001", 150, "2025-04-01") == "P00005"

        # deleting: only invoices with no payments
        expect_error(payments.delete_invoice, "P00001")
        payments.delete_invoice("P00003")
        assert payments.get_invoice("P00003") is None
        expect_error(payments.delete_invoice, "P00003")
        assert len(payments.payments_view()) == 4
        expect_error(students.delete_student, "S0002")        # has payments
        expect_error(courses.delete_course, "C001")           # has payments

        # activity log counts (failed attempts are never logged)
        actions = list(activity_log.recent(500)["action"])
        assert actions.count("INVOICE") == 5
        assert actions.count("PAYMENT") == 5
        assert actions.count("EDIT") == 1
        assert actions.count("DELETE") == 1

    print("All payment tests passed.")


if __name__ == "__main__":
    run()