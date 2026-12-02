# Numbers and chart data for the dashboard (app.py).
# Every function reads through the other modules, so the rules stay in one place.
from datetime import date, timedelta

import pandas as pd

from modules import attendance, courses, payments, profile, storage

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _month_list(first, last):
    """Every month from first to last as text like 2025-03, gaps included."""
    return [str(month) for month in pd.period_range(first, last, freq="M")]


def kpis(today=None):
    """The headline numbers for the whole center."""
    today = today or date.today().isoformat()
    people = storage.load("students")
    all_courses = courses.courses_with_stats()
    open_courses = all_courses[all_courses["status"] != "Closed"]
    enrolls = storage.load("enrollments")
    records = storage.load("attendance")
    money = payments.summary(today)

    seats_total = int(pd.to_numeric(open_courses["capacity"],
                                    errors="coerce").fillna(0).sum())
    seats_filled = int(open_courses["enrolled"].sum())
    rate = None
    if not records.empty:
        rate = round(records["status"].isin(attendance.ATTENDED).mean() * 100, 1)

    return {
        "students_total": len(people),
        "students_active": int((people["status"] == "Active").sum()),
        "courses_total": len(all_courses),
        "courses_open": len(open_courses),
        "enrollments_active": int((enrolls["status"] == "Active").sum()),
        "waitlist": int((enrolls["status"] == "Waitlist").sum()),
        "seats_total": seats_total,
        "seats_filled": seats_filled,
        "fill_rate": round(seats_filled / seats_total * 100, 1) if seats_total else None,
        "attendance_records": len(records),
        "attendance_rate": rate,
        "billed": money["billed"],
        "collected": money["collected"],
        "outstanding": money["outstanding"],
        "overdue_count": money["overdue_count"],
        "overdue_amount": money["overdue_amount"],
        "collection_rate": money["collection_rate"],
        "at_risk": len(profile.at_risk(today)),
    }


def enrollments_per_month():
    """How many enrollments were created in each month (empty months show 0)."""
    df = storage.load("enrollments")
    dates = df["enroll_date"]
    dates = dates[dates != ""]
    if dates.empty:
        return pd.DataFrame(columns=["month", "enrollments"])
    months = dates.str[:7]
    full = _month_list(months.min(), months.max())
    counts = months.value_counts().reindex(full, fill_value=0)
    return pd.DataFrame({"month": full, "enrollments": counts.values.astype(int)})


def revenue_by_month():
    """Money collected per month, by the date of the LAST payment on each invoice.

    An invoice paid in two instalments is counted fully in the month of its last
    payment, because each invoice stores only its latest payment date.
    """
    view = payments.payments_view()
    view = view[view["paid_date"] != ""]
    if view.empty:
        return pd.DataFrame(columns=["month", "collected"])
    months = view["paid_date"].str[:7]
    sums = view.groupby(months)["amount_paid"].sum().round(2)
    full = _month_list(months.min(), months.max())
    sums = sums.reindex(full, fill_value=0.0)
    return pd.DataFrame({"month": full, "collected": sums.values})


def classes_on(day=None):
    """Courses (not Closed) whose schedule text names that weekday, e.g. "Mon/Wed 18:00"."""
    day = day or date.today().isoformat()
    short = WEEKDAYS[date.fromisoformat(day).weekday()][:3].lower()
    stats = courses.courses_with_stats()
    match = ((stats["status"] != "Closed")
             & stats["schedule"].str.lower().str.contains(short, regex=False))
    return stats[match].sort_values("course_id").reset_index(drop=True)


def new_students(today=None, days=30):
    """Students registered in the last `days` days."""
    today = today or date.today().isoformat()
    first = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    registered = storage.load("students")["registered_on"]
    return int(((registered > first) & (registered <= today)).sum())


def department_summary(today=None):
    """One row per course category: size, seats, results and money."""
    columns = ["department", "courses", "students", "enrolled", "capacity", "fill_rate",
               "attendance_rate", "avg_score", "billed", "collected", "outstanding",
               "collection_rate"]
    all_courses = courses.courses_with_stats()
    if all_courses.empty:
        return pd.DataFrame(columns=columns)
    all_courses["department"] = all_courses["category"].replace("", "Other")
    group_of = all_courses.set_index("course_id")["department"]
    running = all_courses[all_courses["status"] != "Closed"].copy()
    running["capacity"] = pd.to_numeric(running["capacity"], errors="coerce").fillna(0)

    out = pd.DataFrame({"courses": all_courses.groupby("department").size()})
    seats = running.groupby("department")[["enrolled", "capacity"]].sum()
    out = out.join(seats).fillna({"enrolled": 0, "capacity": 0})

    enrolls = storage.load("enrollments")
    enrolls["department"] = enrolls["course_id"].map(group_of)
    active = enrolls[enrolls["status"] == "Active"]
    out["students"] = active.groupby("department")["student_id"].nunique()
    scores = pd.to_numeric(enrolls["score"], errors="coerce")
    out["avg_score"] = scores.groupby(enrolls["department"]).mean().round(1)

    records = storage.load("attendance")
    attended = records["status"].isin(attendance.ATTENDED)
    out["attendance_rate"] = (attended.groupby(records["course_id"].map(group_of)
                                               ).mean() * 100).round(1)

    money = payments.payments_view(today)
    sums = money.groupby(money["course_id"].map(group_of))[
        ["amount_due", "amount_paid"]].sum().round(2)
    out["billed"] = sums["amount_due"]
    out["collected"] = sums["amount_paid"]
    out = out.fillna({"students": 0, "billed": 0.0, "collected": 0.0})
    out["outstanding"] = (out["billed"] - out["collected"]).round(2)
    out["collection_rate"] = (out["collected"] / out["billed"].where(out["billed"] > 0)
                              * 100).round(1)
    out["fill_rate"] = (out["enrolled"] / out["capacity"].where(out["capacity"] > 0)
                        * 100).round(1)
    out = out.astype({"students": int, "enrolled": int, "capacity": int})
    return out.rename_axis("department").reset_index()[columns]


def waitlisted_courses():
    """Courses with students waiting, longest waitlist first."""
    enrolls = storage.load("enrollments")
    waiting = enrolls[enrolls["status"] == "Waitlist"].groupby("course_id").size()
    stats = courses.courses_with_stats()
    stats["waiting"] = stats["course_id"].map(waiting).fillna(0).astype(int)
    stats = stats[stats["waiting"] > 0]
    return stats.sort_values(["waiting", "course_id"], ascending=[False, True]
                             ).reset_index(drop=True)
