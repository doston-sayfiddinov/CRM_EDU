# Business rules for payments. Each row is an invoice for one student and course;
# payments are recorded against it. Status is derived from the amounts and
# "overdue" is calculated from the due date. Neither is typed in by the user.
from datetime import date

import pandas as pd

from modules import activity_log, courses, storage, students
from modules.schema import CHOICES
from modules.validation import ValidationError, check_choice, check_date, check_number

TABLE = "payments"
BILLABLE = ["Active", "Completed"]
EDITABLE = ["amount_due", "due_date"]
VIEW_COLUMNS = ["payment_id", "student_id", "student", "course_id", "course_name",
                "invoice_date", "amount_due", "amount_paid", "balance", "due_date",
                "paid_date", "method", "status", "overdue"]


def _fmt(number):
    return "{:.2f}".format(number)


def _positive_money(value, label):
    number = round(check_number(value, label, 0, 1000000000), 2)
    if not number > 0:                      # also rejects "nan"
        raise ValidationError(label + " must be greater than 0.")
    return number


def _status(due, paid):
    due = round(due, 2)
    paid = round(paid, 2)
    if paid <= 0:
        return "Unpaid"
    if paid >= due:
        return "Paid"
    return "Partial"


def _find(payment_id):
    df = storage.load(TABLE)
    position = df.index[df["payment_id"] == payment_id]
    if len(position) == 0:
        raise ValidationError("Payment record " + str(payment_id) + " was not found.")
    return df, position[0]


def create_invoice(student_id, course_id, amount_due, due_date):
    """Bill a student for a course. Returns the new payment ID."""
    if students.get_student(student_id) is None:
        raise ValidationError("Student " + str(student_id) + " was not found.")
    if courses.get_course(course_id) is None:
        raise ValidationError("Course " + str(course_id) + " was not found.")

    enrolled = storage.load("enrollments")
    ok = enrolled[(enrolled["student_id"] == student_id)
                  & (enrolled["course_id"] == course_id)
                  & (enrolled["status"].isin(BILLABLE))]
    if ok.empty:
        raise ValidationError("The student must be Active or Completed in this "
                              "course to be billed.")

    due = _positive_money(amount_due, "Amount due")
    due_date = check_date(due_date, "Due date")

    df = storage.load(TABLE)
    same = df[(df["student_id"] == student_id) & (df["course_id"] == course_id)
              & (df["amount_due"] == _fmt(due)) & (df["due_date"] == due_date)]
    if not same.empty:
        raise ValidationError("An identical invoice already exists.")

    payment_id = storage.next_id(TABLE)
    row = {col: "" for col in df.columns}
    row.update({"payment_id": payment_id, "student_id": student_id,
                "course_id": course_id, "amount_due": _fmt(due),
                "amount_paid": "0.00", "due_date": due_date, "status": "Unpaid",
                "invoice_date": date.today().isoformat()})
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    storage.save(df, TABLE)
    activity_log.log("INVOICE", "payment", payment_id,
                     student_id + " " + course_id + " " + _fmt(due))
    return payment_id


def record_payment(payment_id, amount, method, paid_date=None):
    """Record money received. Returns {"status": ..., "balance": ...}."""
    df, i = _find(payment_id)
    due = float(df.loc[i, "amount_due"])
    paid = float(df.loc[i, "amount_paid"])
    balance = round(due - paid, 2)
    if balance <= 0:
        raise ValidationError("This invoice is already fully paid.")

    amount = _positive_money(amount, "Amount")
    if amount > balance:
        raise ValidationError("Amount is more than the balance of " + _fmt(balance) + ".")
    method = check_choice(method, "Payment method", CHOICES["payment_method"])

    today = date.today().isoformat()
    paid_date = today if not paid_date else check_date(paid_date, "Payment date")
    if paid_date > today:
        raise ValidationError("Payment date cannot be in the future.")

    new_paid = round(paid + amount, 2)
    status = _status(due, new_paid)
    df.loc[i, "amount_paid"] = _fmt(new_paid)
    # paid_date is the latest payment, even if an older one is entered afterwards
    df.loc[i, "paid_date"] = max(paid_date, df.loc[i, "paid_date"])
    df.loc[i, "method"] = method
    df.loc[i, "status"] = status
    storage.save(df, TABLE)
    activity_log.log("PAYMENT", "payment", payment_id, _fmt(amount) + " " + method)
    return {"status": status, "balance": round(due - new_paid, 2)}


def edit_invoice(payment_id, **changes):
    """Change amount_due and/or due_date, e.g. edit_invoice("P00001", due_date="2025-03-01")."""
    df, i = _find(payment_id)
    if not changes:
        raise ValidationError("There is nothing to change.")
    for key in changes:
        if key not in EDITABLE:
            raise ValidationError("Field cannot be edited: " + str(key))

    paid = float(df.loc[i, "amount_paid"])
    due = float(df.loc[i, "amount_due"])
    new_date = None
    if "amount_due" in changes:
        due = _positive_money(changes["amount_due"], "Amount due")
        if due < paid:
            raise ValidationError("Amount due cannot be lower than the " + _fmt(paid)
                                  + " already paid.")
    if "due_date" in changes:
        new_date = check_date(changes["due_date"], "Due date")

    df.loc[i, "amount_due"] = _fmt(due)
    if new_date:
        df.loc[i, "due_date"] = new_date
    df.loc[i, "status"] = _status(due, paid)
    storage.save(df, TABLE)
    activity_log.log("EDIT", "payment", payment_id, ", ".join(changes.keys()))


def delete_invoice(payment_id):
    """Delete an invoice that has no payments on it."""
    df, i = _find(payment_id)
    if float(df.loc[i, "amount_paid"]) > 0:
        raise ValidationError("Cannot delete: payments were already recorded on this "
                              "invoice.")
    df = df.drop(i)
    storage.save(df, TABLE)
    activity_log.log("DELETE", "payment", payment_id)


def get_invoice(payment_id):
    df = storage.load(TABLE)
    found = df[df["payment_id"] == payment_id]
    if found.empty:
        return None
    return found.iloc[0].to_dict()


def payments_view(today=None):
    """Invoices with names, numeric amounts, balance and an overdue flag."""
    today = today or date.today().isoformat()
    df = storage.load(TABLE)
    names = storage.load("students")[["student_id", "full_name"]]
    names = names.rename(columns={"full_name": "student"})
    course_names = storage.load("courses")[["course_id", "course_name"]]
    out = df.merge(names, on="student_id", how="left")
    out = out.merge(course_names, on="course_id", how="left").fillna("")
    out["amount_due"] = pd.to_numeric(out["amount_due"], errors="coerce").fillna(0.0)
    out["amount_paid"] = pd.to_numeric(out["amount_paid"], errors="coerce").fillna(0.0)
    out["balance"] = (out["amount_due"] - out["amount_paid"]).round(2)
    out["overdue"] = (out["status"] != "Paid") & (out["due_date"] < today)
    return out[VIEW_COLUMNS]


def overdue_view(today=None):
    """Overdue invoices, oldest due date first."""
    view = payments_view(today)
    return view[view["overdue"]].sort_values("due_date").reset_index(drop=True)


def student_balance(student_id, today=None):
    """Totals for one student across all of their invoices."""
    view = payments_view(today)
    mine = view[view["student_id"] == student_id]
    return {
        "total_due": float(round(mine["amount_due"].sum(), 2)),
        "total_paid": float(round(mine["amount_paid"].sum(), 2)),
        "balance": float(round(mine["balance"].sum(), 2)),
        "overdue_amount": float(round(mine[mine["overdue"]]["balance"].sum(), 2)),
    }


def summary(today=None):
    """Totals for the whole center."""
    view = payments_view(today)
    billed = float(round(view["amount_due"].sum(), 2))
    collected = float(round(view["amount_paid"].sum(), 2))
    late = view[view["overdue"]]
    rate = round(collected / billed * 100, 1) if billed > 0 else 0.0
    return {
        "invoices": len(view),
        "billed": billed,
        "collected": collected,
        "outstanding": round(billed - collected, 2),
        "overdue_count": len(late),
        "overdue_amount": float(round(late["balance"].sum(), 2)),
        "collection_rate": rate,
    }
