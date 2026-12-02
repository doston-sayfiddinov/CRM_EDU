# Business rules for attendance: marking, rates and low-attendance lists.
# Attendance rate = (Present + Late) / all records * 100.
from datetime import date

import pandas as pd

from modules import activity_log, courses, storage
from modules.schema import CHOICES, TABLES
from modules.validation import ValidationError, check_choice, check_date

TABLE = "attendance"
ATTENDED = ["Present", "Late"]
RATE_COLUMNS = ["student_id", "student", "sessions", "attended", "rate"]


def _valid_date(value):
    text = check_date(value, "Date")
    if text > date.today().isoformat():
        raise ValidationError("Attendance cannot be marked for a future date.")
    return text


def _active_ids(course_id):
    """Student IDs with an Active enrollment in this course."""
    df = storage.load("enrollments")
    active = df[(df["course_id"] == course_id) & (df["status"] == "Active")]
    return set(active["student_id"])


def _summarise(df, by):
    """Count sessions and attended per group, and work out the rate."""
    df = df.copy()
    df["attended"] = df["status"].isin(ATTENDED).astype(int)
    out = df.groupby(by).agg(sessions=("status", "size"),
                             attended=("attended", "sum")).reset_index()
    out["rate"] = (out["attended"] / out["sessions"] * 100).round(1)
    return out


def _with_names(summary):
    names = storage.load("students")[["student_id", "full_name"]]
    names = names.rename(columns={"full_name": "student"})
    out = summary.merge(names, on="student_id", how="left").fillna("")
    return out[RATE_COLUMNS]


def mark(course_id, session_date, records):
    """Save attendance for one class session.

    records is a dict like {"S0001": "Present", "S0002": "Absent"}.
    Returns {"added": n, "updated": n}. Nothing is saved if anything is invalid.
    """
    if courses.get_course(course_id) is None:
        raise ValidationError("Course " + str(course_id) + " was not found.")
    session_date = _valid_date(session_date)
    if not records:
        raise ValidationError("There are no students to mark.")

    enrolled = _active_ids(course_id)
    for student_id, status in records.items():
        if student_id not in enrolled:
            raise ValidationError("Student " + str(student_id)
                                  + " is not actively enrolled in this course.")
        check_choice(status, "Status", CHOICES["attendance_status"])

    df = storage.load(TABLE)
    cfg = TABLES[TABLE]
    next_number = int(storage.next_id(TABLE)[len(cfg["prefix"]):])
    added = 0
    updated = 0
    new_rows = []

    for student_id, status in records.items():
        match = df.index[(df["student_id"] == student_id)
                         & (df["course_id"] == course_id)
                         & (df["date"] == session_date)]
        if len(match) > 0:
            df.loc[match[0], "status"] = status
            updated += 1
        else:
            row = {col: "" for col in df.columns}
            row.update({
                "attendance_id": cfg["prefix"] + str(next_number).zfill(cfg["width"]),
                "student_id": student_id, "course_id": course_id,
                "date": session_date, "status": status})
            new_rows.append(row)
            next_number += 1
            added += 1

    if new_rows:
        df = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)
    storage.save(df, TABLE)
    activity_log.log("ATTENDANCE", "course", course_id,
                     session_date + ": " + str(added) + " added, "
                     + str(updated) + " updated")
    return {"added": added, "updated": updated}


def delete_record(attendance_id):
    """Delete one attendance record entered by mistake."""
    df = storage.load(TABLE)
    position = df.index[df["attendance_id"] == attendance_id]
    if len(position) == 0:
        raise ValidationError("Attendance record " + str(attendance_id) + " was not found.")
    row = df.loc[position[0]]
    details = " ".join([row["student_id"], row["course_id"], row["date"]])
    storage.save(df.drop(position[0]), TABLE)
    activity_log.log("DELETE", "attendance", attendance_id, details)


def session_roster(course_id, session_date):
    """Active students in a course, with any status already saved for that date."""
    if courses.get_course(course_id) is None:
        raise ValidationError("Course " + str(course_id) + " was not found.")
    session_date = check_date(session_date, "Date")

    ids = _active_ids(course_id)
    names = storage.load("students")[["student_id", "full_name"]]
    roster = names[names["student_id"].isin(ids)].rename(columns={"full_name": "student"})

    saved = storage.load(TABLE)
    saved = saved[(saved["course_id"] == course_id) & (saved["date"] == session_date)]
    saved = saved[["student_id", "status"]]
    roster = roster.merge(saved, on="student_id", how="left").fillna("")
    return roster.sort_values("student_id").reset_index(drop=True)


def attendance_view():
    """All records with student and course names, newest date first."""
    df = storage.load(TABLE)
    names = storage.load("students")[["student_id", "full_name"]]
    names = names.rename(columns={"full_name": "student"})
    course_names = storage.load("courses")[["course_id", "course_name"]]
    out = df.merge(names, on="student_id", how="left")
    out = out.merge(course_names, on="course_id", how="left").fillna("")
    out = out.sort_values(["date", "attendance_id"], ascending=False)
    return out[["attendance_id", "date", "course_id", "course_name",
                "student_id", "student", "status"]].reset_index(drop=True)


def student_rate(student_id, course_id=None):
    """Attendance rate (percent) for one student, or None if no records."""
    df = storage.load(TABLE)
    df = df[df["student_id"] == student_id]
    if course_id:
        df = df[df["course_id"] == course_id]
    if df.empty:
        return None
    return round(df["status"].isin(ATTENDED).mean() * 100, 1)


def course_rates(course_id):
    """Per-student rates inside one course."""
    df = storage.load(TABLE)
    df = df[df["course_id"] == course_id]
    if df.empty:
        return pd.DataFrame(columns=RATE_COLUMNS)
    return _with_names(_summarise(df, "student_id"))


def rates_by_student():
    """Per-student rates across all courses."""
    df = storage.load(TABLE)
    if df.empty:
        return pd.DataFrame(columns=RATE_COLUMNS)
    return _with_names(_summarise(df, "student_id"))


def rates_by_course():
    """Attendance rate per course, lowest first, to spot low participation."""
    columns = ["course_id", "course", "sessions", "attended", "rate"]
    df = storage.load(TABLE)
    if df.empty:
        return pd.DataFrame(columns=columns)
    names = storage.load("courses")[["course_id", "course_name", "level"]]
    out = _summarise(df, "course_id").merge(names, on="course_id", how="left").fillna("")
    out["course"] = out["course_name"] + " (" + out["level"] + ")"
    return out.sort_values(["rate", "course_id"])[columns].reset_index(drop=True)


def low_attendance(threshold=70.0, min_sessions=3):
    """Students whose rate is below the threshold, with enough sessions to judge."""
    rates = rates_by_student()
    if rates.empty:
        return rates
    keep = (rates["sessions"] >= min_sessions) & (rates["rate"] < threshold)
    return rates[keep].sort_values("rate").reset_index(drop=True)
