# Student profile and rule-based risk flags.
# Flags are simple rules, not predictions:
#   Low attendance = overall rate below a threshold, after enough sessions
#   Overdue balance = an unpaid invoice whose due date has passed
from datetime import date

import pandas as pd

from modules import attendance, enrollments, payments, storage, students
from modules.validation import ValidationError

LOW_RATE = 70.0
MIN_SESSIONS = 3

OVERVIEW_COLUMNS = ["student_id", "student", "status", "sessions", "attendance_rate",
                    "balance", "overdue_amount", "flags", "flag_count"]
COURSE_COLUMNS = ["course_id", "course_name", "sessions", "attended", "rate"]


def _flags(rate, sessions, overdue_amount, low_rate, min_sessions):
    """Return a list of flag texts for one student."""
    found = []
    if sessions >= min_sessions and not pd.isna(rate) and float(rate) < low_rate:
        found.append("Low attendance (" + format(float(rate), ".1f") + "%)")
    if overdue_amount > 0:
        found.append("Overdue balance (" + format(overdue_amount, ".2f") + ")")
    return found


def get_profile(student_id, today=None, low_rate=LOW_RATE, min_sessions=MIN_SESSIONS):
    """Everything about one student, ready to show on a page."""
    student = students.get_student(student_id)
    if student is None:
        raise ValidationError("Student " + str(student_id) + " was not found.")
    today = today or date.today().isoformat()

    enrolls = enrollments.student_enrollments(student_id).reset_index(drop=True)

    records = attendance.attendance_view()
    records = records[records["student_id"] == student_id].copy()
    if records.empty:
        by_course = pd.DataFrame(columns=COURSE_COLUMNS)
        sessions = 0
        rate = None
    else:
        records["attended"] = records["status"].isin(attendance.ATTENDED).astype(int)
        by_course = records.groupby(["course_id", "course_name"]).agg(
            sessions=("status", "size"), attended=("attended", "sum")).reset_index()
        by_course["rate"] = (by_course["attended"] / by_course["sessions"] * 100).round(1)
        sessions = len(records)
        rate = attendance.student_rate(student_id)

    pay = payments.payments_view(today)
    pay = pay[pay["student_id"] == student_id].reset_index(drop=True)
    balance = payments.student_balance(student_id, today)

    return {
        "student": student,
        "enrollments": enrolls,
        "attendance_sessions": sessions,
        "attendance_rate": rate,
        "attendance_by_course": by_course,
        "payments": pay,
        "balance": balance,
        "flags": _flags(rate, sessions, balance["overdue_amount"], low_rate, min_sessions),
    }


def students_overview(today=None, low_rate=LOW_RATE, min_sessions=MIN_SESSIONS,
                      only_active=True):
    """One row per student with attendance, balance and flags."""
    people = storage.load("students")
    if only_active:
        people = people[people["status"] == "Active"]

    rates = attendance.rates_by_student()[["student_id", "sessions", "rate"]]

    money = payments.payments_view(today)
    if money.empty:
        totals = pd.DataFrame(columns=["student_id", "balance", "overdue_amount"])
    else:
        money = money.copy()
        money["overdue_amount"] = money["balance"].where(money["overdue"], 0.0)
        totals = money.groupby("student_id").agg(
            balance=("balance", "sum"),
            overdue_amount=("overdue_amount", "sum")).reset_index()

    out = people[["student_id", "full_name", "status"]].rename(
        columns={"full_name": "student"})
    out = out.merge(rates, on="student_id", how="left")
    out = out.merge(totals, on="student_id", how="left")
    out = out.rename(columns={"rate": "attendance_rate"})

    out["sessions"] = pd.to_numeric(out["sessions"], errors="coerce").fillna(0).astype(int)
    out["attendance_rate"] = pd.to_numeric(out["attendance_rate"], errors="coerce")
    out["balance"] = pd.to_numeric(out["balance"], errors="coerce").fillna(0.0).round(2)
    out["overdue_amount"] = pd.to_numeric(out["overdue_amount"],
                                          errors="coerce").fillna(0.0).round(2)

    found = [_flags(rate, sessions, overdue, low_rate, min_sessions)
             for rate, sessions, overdue in zip(out["attendance_rate"], out["sessions"],
                                                out["overdue_amount"])]
    texts = ["; ".join(flags) for flags in found]
    counts = [len(flags) for flags in found]
    out["flags"] = texts
    out["flag_count"] = counts
    return out[OVERVIEW_COLUMNS].reset_index(drop=True)


def at_risk(today=None, low_rate=LOW_RATE, min_sessions=MIN_SESSIONS):
    """Active students with at least one flag, most flags first."""
    overview = students_overview(today, low_rate, min_sessions)
    flagged = overview[overview["flag_count"] > 0]
    flagged = flagged.sort_values(["flag_count", "student_id"], ascending=[False, True])
    return flagged.reset_index(drop=True)