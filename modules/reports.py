# Reports: the same filters are applied to enrollments, attendance and payments.
from datetime import date

import pandas as pd

from modules import attendance, enrollments, payments, profile, storage
from modules.schema import CHOICES

ALL = "All"


def course_ids(department=ALL, course_id=ALL):
    """IDs of the courses that match the chosen department and course."""
    df = storage.load("courses")
    if department != ALL:
        df = df[df["category"] == department]
    if course_id != ALL:
        df = df[df["course_id"] == course_id]
    return set(df["course_id"])


def filtered(department=ALL, course_id=ALL, start="", end="", today=None):
    """Enrollments, attendance and invoices for the chosen courses and dates.
    Dates apply to the enrollment date, the class date and the invoice date."""
    wanted = course_ids(department, course_id)
    views = {"enrollments": (enrollments.enrollments_view(), "enroll_date"),
             "attendance": (attendance.attendance_view(), "date"),
             "payments": (payments.payments_view(today), "invoice_date")}
    out = {}
    for name, (view, column) in views.items():
        view = view[view["course_id"].isin(wanted)]
        if start:
            view = view[view[column] >= start]
        if end:
            view = view[view[column] <= end]
        out[name] = view.reset_index(drop=True)
    return out


def _with_course(summary):
    """Add the course name, level and department to a per-course summary."""
    info = storage.load("courses")[["course_id", "course_name", "level", "category"]]
    return summary.merge(info, on="course_id", how="left").sort_values("course_id")


def enrollment_summary(view):
    """Per course: enrollments of each status and the average score."""
    columns = ["course_id", "course_name", "level", "category",
               *CHOICES["enrollment_status"], "avg_score"]
    if view.empty:
        return pd.DataFrame(columns=columns)
    counts = pd.crosstab(view["course_id"], view["status"])
    counts = counts.reindex(columns=CHOICES["enrollment_status"], fill_value=0)
    scores = pd.to_numeric(view["score"], errors="coerce")
    counts["avg_score"] = scores.groupby(view["course_id"]).mean().round(1)
    return _with_course(counts.reset_index())[columns].reset_index(drop=True)


def attendance_summary(view):
    """Per course: sessions recorded, each status and the attendance rate."""
    columns = ["course_id", "course_name", "level", "category", "sessions",
               *CHOICES["attendance_status"], "rate"]
    if view.empty:
        return pd.DataFrame(columns=columns)
    counts = pd.crosstab(view["course_id"], view["status"])
    counts = counts.reindex(columns=CHOICES["attendance_status"], fill_value=0)
    counts["sessions"] = counts.sum(axis=1)
    attended = counts[attendance.ATTENDED].sum(axis=1)
    counts["rate"] = (attended / counts["sessions"] * 100).round(1)
    return _with_course(counts.reset_index())[columns].reset_index(drop=True)


def payment_summary(view):
    """Per course: invoices, money billed and collected, and what is still owed."""
    columns = ["course_id", "course_name", "level", "category", "invoices", "billed",
               "collected", "outstanding", "overdue_amount"]
    if view.empty:
        return pd.DataFrame(columns=columns)
    view = view.assign(overdue_amount=view["balance"].where(view["overdue"], 0.0))
    sums = view.groupby("course_id").agg(
        invoices=("payment_id", "size"), billed=("amount_due", "sum"),
        collected=("amount_paid", "sum"), outstanding=("balance", "sum"),
        overdue_amount=("overdue_amount", "sum")).round(2)
    return _with_course(sums.reset_index())[columns].reset_index(drop=True)


def by_department(summary, columns):
    """Add up per-course numbers for each department."""
    out = summary.groupby("category")[columns].sum().round(2)
    return out.rename_axis("department").reset_index()


def department_attendance(summary):
    """Attendance rate per department, from an attendance summary."""
    totals = by_department(summary, ["Present", "Late", "sessions"])
    totals["rate"] = ((totals["Present"] + totals["Late"])
                      / totals["sessions"] * 100).round(1)
    return totals[["department", "sessions", "rate"]]


def at_risk(department=ALL, course_id=ALL, low_rate=profile.LOW_RATE,
            min_sessions=profile.MIN_SESSIONS, today=None):
    """Flagged students; with a course filter, only those studying there now.
    Flags use each student's whole record, so dates do not apply."""
    flagged = profile.at_risk(today, low_rate, min_sessions)
    if department == ALL and course_id == ALL:
        return flagged
    df = storage.load("enrollments")
    here = df[df["course_id"].isin(course_ids(department, course_id))
              & (df["status"] == "Active")]
    return flagged[flagged["student_id"].isin(here["student_id"])].reset_index(drop=True)


def flat_table(tables, today=None):
    """One wide row per enrollment with student, course, attendance and payment
    variables, ready for analysis."""
    today = (today or date.today()).isoformat()
    people = tables["students"].rename(columns={"status": "student_status"})
    courses = tables["courses"].rename(columns={"category": "department",
                                                "status": "course_status"})
    out = tables["enrollments"].rename(columns={"status": "enrollment_status"})
    out = out.merge(people, on="student_id", how="left")
    out = out.merge(courses, on="course_id", how="left")

    born = pd.to_datetime(out["birth_date"], errors="coerce")
    now = pd.Timestamp(today)
    before_birthday = (born.dt.month * 100 + born.dt.day) > now.month * 100 + now.day
    out["age"] = (now.year - born.dt.year - before_birthday.astype(int)).astype("Int64")

    keys = ["student_id", "course_id"]
    records = tables["attendance"]
    counts = pd.crosstab([records[k] for k in keys], records["status"])
    counts = counts.reindex(columns=["Present", "Late", "Absent"], fill_value=0)
    counts.columns = ["present", "late", "absent"]
    counts["sessions"] = counts.sum(axis=1)
    counts["attendance_rate"] = ((counts["present"] + counts["late"])
                                 / counts["sessions"] * 100).round(1)
    if len(counts):
        out = out.merge(counts.reset_index(), on=keys, how="left")
    else:
        out = out.assign(present=0, late=0, absent=0, sessions=0,
                         attendance_rate=float("nan"))
    for column in ["sessions", "present", "late", "absent"]:
        out[column] = out[column].fillna(0).astype(int)

    money = tables["payments"].rename(columns={"status": "payment_status"})
    money = money.drop_duplicates(keys, keep="last")
    out = out.merge(money, on=keys, how="left")
    due = pd.to_numeric(out["amount_due"], errors="coerce")
    paid = pd.to_numeric(out["amount_paid"], errors="coerce")
    out["balance"] = (due - paid).round(2)
    out["overdue"] = ((out["balance"] > 0) & (out["due_date"] < today)).map(
        {True: "Yes", False: "No"})

    return out[[
        "enrollment_id", "enroll_date", "end_date", "enrollment_status", "score",
        "student_id", "full_name", "gender", "birth_date", "age", "city",
        "registered_on", "student_status",
        "course_id", "course_name", "department", "level", "instructor", "schedule",
        "room", "capacity", "fee",
        "sessions", "present", "late", "absent", "attendance_rate",
        "payment_id", "invoice_date", "amount_due", "amount_paid", "balance",
        "due_date", "paid_date", "method", "payment_status", "overdue"]]
