# Business rules for enrollments: seats, waitlist, drop and complete.
from datetime import date

import pandas as pd

from modules import activity_log, courses, storage, students
from modules.validation import ValidationError, check_number

TABLE = "enrollments"


def _sync_course_status(course_id):
    """Set the course to Full or Open from its seats. Closed is left alone."""
    df = storage.load("courses")
    position = df.index[df["course_id"] == course_id]
    if len(position) == 0:
        return
    i = position[0]
    if df.loc[i, "status"] == "Closed":
        return
    capacity = int(float(df.loc[i, "capacity"]))
    new_status = "Full" if courses.enrolled_count(course_id) >= capacity else "Open"
    if df.loc[i, "status"] != new_status:
        df.loc[i, "status"] = new_status
        storage.save(df, "courses")


def _promote_waitlist(course_id):
    """While seats are free, move the oldest waitlisted Active student into the
    course. A Closed course takes nobody."""
    course = courses.get_course(course_id)
    if course["status"] == "Closed":
        return
    people = storage.load("students")
    eligible = set(people[people["status"] == "Active"]["student_id"])
    capacity = int(float(course["capacity"]))
    while courses.enrolled_count(course_id) < capacity:
        df = storage.load(TABLE)
        waiting = df[(df["course_id"] == course_id) & (df["status"] == "Waitlist")
                     & df["student_id"].isin(eligible)]
        if waiting.empty:
            break
        first = waiting.sort_values("enrollment_id").index[0]
        df.loc[first, "status"] = "Active"
        storage.save(df, TABLE)
        activity_log.log("PROMOTE", "enrollment", df.loc[first, "enrollment_id"],
                         "Waitlist to Active")


def refresh_course(course_id):
    """After capacity or status changes: fill free seats, then set Open or Full."""
    _promote_waitlist(course_id)
    _sync_course_status(course_id)


def _find(enrollment_id):
    df = storage.load(TABLE)
    position = df.index[df["enrollment_id"] == enrollment_id]
    if len(position) == 0:
        raise ValidationError("Enrollment " + str(enrollment_id) + " was not found.")
    return df, position[0]


def enroll(student_id, course_id):
    """Enroll a student. Returns (enrollment_id, status) where status is
    Active or Waitlist."""
    student = students.get_student(student_id)
    if student is None:
        raise ValidationError("Student " + str(student_id) + " was not found.")
    if student["status"] != "Active":
        raise ValidationError("Only Active students can be enrolled. "
                              "This student is " + student["status"] + ".")
    course = courses.get_course(course_id)
    if course is None:
        raise ValidationError("Course " + str(course_id) + " was not found.")
    if course["status"] == "Closed":
        raise ValidationError("This course is Closed and does not accept enrollments.")

    df = storage.load(TABLE)
    existing = df[(df["student_id"] == student_id) & (df["course_id"] == course_id)
                  & (df["status"].isin(["Active", "Waitlist"]))]
    if not existing.empty:
        raise ValidationError("This student is already enrolled in, or waiting for, "
                              "this course.")

    capacity = int(float(course["capacity"]))
    status = "Active" if courses.enrolled_count(course_id) < capacity else "Waitlist"

    enrollment_id = storage.next_id(TABLE)
    row = {col: "" for col in df.columns}
    row.update({"enrollment_id": enrollment_id, "student_id": student_id,
                "course_id": course_id, "enroll_date": date.today().isoformat(),
                "status": status})
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    storage.save(df, TABLE)
    activity_log.log("ENROLL", "enrollment", enrollment_id,
                     student_id + " in " + course_id + " (" + status + ")")
    _sync_course_status(course_id)
    return enrollment_id, status


def drop_enrollment(enrollment_id):
    """Drop an Active or Waitlist enrollment. A freed seat goes to the waitlist."""
    df, i = _find(enrollment_id)
    old_status = df.loc[i, "status"]
    if old_status not in ["Active", "Waitlist"]:
        raise ValidationError("Only Active or Waitlist enrollments can be dropped.")
    course_id = df.loc[i, "course_id"]
    df.loc[i, "status"] = "Dropped"
    df.loc[i, "end_date"] = date.today().isoformat()
    storage.save(df, TABLE)
    activity_log.log("DROP", "enrollment", enrollment_id)
    if old_status == "Active":
        _promote_waitlist(course_id)
    _sync_course_status(course_id)


def complete_enrollment(enrollment_id, score=None):
    """Mark an Active enrollment as Completed, optionally with a final score
    (0 to 100). A freed seat goes to the waitlist."""
    df, i = _find(enrollment_id)
    if df.loc[i, "status"] != "Active":
        raise ValidationError("Only Active enrollments can be completed.")
    course_id = df.loc[i, "course_id"]
    if score is not None:
        df.loc[i, "score"] = "{:g}".format(check_number(score, "Score", 0, 100))
    df.loc[i, "status"] = "Completed"
    df.loc[i, "end_date"] = date.today().isoformat()
    storage.save(df, TABLE)
    activity_log.log("COMPLETE", "enrollment", enrollment_id)
    _promote_waitlist(course_id)
    _sync_course_status(course_id)


def delete_enrollment(enrollment_id):
    """Delete an enrollment entered by mistake. Blocked once attendance or an
    invoice exists for it, so no record is left without its enrollment."""
    df, i = _find(enrollment_id)
    student_id, course_id = df.loc[i, "student_id"], df.loc[i, "course_id"]
    for table in ["attendance", "payments"]:
        records = storage.load(table)
        if ((records["student_id"] == student_id)
                & (records["course_id"] == course_id)).any():
            raise ValidationError("Cannot delete: there are " + table + " records for "
                                  "this student and course. Drop the enrollment instead.")
    was_active = df.loc[i, "status"] == "Active"
    storage.save(df.drop(i), TABLE)
    activity_log.log("DELETE", "enrollment", enrollment_id)
    if was_active:
        _promote_waitlist(course_id)
    _sync_course_status(course_id)


def get_enrollment(enrollment_id):
    df = storage.load(TABLE)
    found = df[df["enrollment_id"] == enrollment_id]
    if found.empty:
        return None
    return found.iloc[0].to_dict()


def enrollments_view():
    """Enrollments with the student and course names added, ready to show."""
    df = storage.load(TABLE)
    names = storage.load("students")[["student_id", "full_name"]]
    names = names.rename(columns={"full_name": "student"})
    course_info = storage.load("courses")[["course_id", "course_name", "category",
                                           "level"]]
    out = df.merge(names, on="student_id", how="left")
    out = out.merge(course_info, on="course_id", how="left").fillna("")
    return out[["enrollment_id", "student_id", "student", "course_id", "course_name",
                "category", "level", "enroll_date", "end_date", "status", "score"]]


def student_enrollments(student_id):
    view = enrollments_view()
    return view[view["student_id"] == student_id]
