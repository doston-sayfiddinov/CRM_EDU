# Business rules for courses, including capacity.
import pandas as pd

from modules import activity_log, storage
from modules.schema import CHOICES
from modules.validation import (ValidationError, check_choice, check_number,
                                require_text)

TABLE = "courses"
EDITABLE = ["course_name", "category", "level", "instructor", "schedule", "room",
            "capacity", "fee", "status"]
OPTIONAL_TEXT = {"instructor": "Instructor", "schedule": "Schedule", "room": "Room"}


def _whole_number(value, label, minimum, maximum):
    number = check_number(value, label, minimum, maximum)
    if number != int(number):
        raise ValidationError(label + " must be a whole number.")
    return int(number)


def _clean(fields):
    clean = {}
    for key, value in fields.items():
        if key == "course_name":
            clean[key] = require_text(value, "Course name")
        elif key == "category":
            clean[key] = require_text(value, "Category")
        elif key == "level":
            clean[key] = check_choice(value, "Level", CHOICES["course_level"])
        elif key in OPTIONAL_TEXT:
            text = str(value).strip()
            clean[key] = require_text(text, OPTIONAL_TEXT[key]) if text else ""
        elif key == "capacity":
            clean[key] = str(_whole_number(value, "Capacity", 1, 500))
        elif key == "fee":
            clean[key] = "{:.2f}".format(check_number(value, "Fee", 0))
        elif key == "status":
            clean[key] = check_choice(value, "Status", CHOICES["course_status"])
        else:
            raise ValidationError("Unknown field: " + str(key))
    return clean


def _check_duplicate(courses, name, level, own_id=None):
    others = courses[courses["course_id"] != own_id]
    same = others[(others["course_name"].str.lower() == name.lower())
                  & (others["level"] == level)]
    if not same.empty:
        raise ValidationError("A course with this name and level already exists.")


def enrolled_count(course_id):
    """Number of students currently enrolled (status Active)."""
    enrollments = storage.load("enrollments")
    active = enrollments[(enrollments["course_id"] == course_id)
                         & (enrollments["status"] == "Active")]
    return len(active)


def list_courses():
    return storage.load(TABLE)


def courses_with_stats():
    """Courses plus two calculated columns: enrolled and seats_left."""
    df = storage.load(TABLE)
    enrollments = storage.load("enrollments")
    active = enrollments[enrollments["status"] == "Active"]
    counts = active.groupby("course_id").size()
    df["enrolled"] = df["course_id"].map(counts).fillna(0).astype(int)
    capacity = pd.to_numeric(df["capacity"], errors="coerce").fillna(0).astype(int)
    df["seats_left"] = capacity - df["enrolled"]
    return df


def get_course(course_id):
    df = storage.load(TABLE)
    found = df[df["course_id"] == course_id]
    if found.empty:
        return None
    return found.iloc[0].to_dict()


def search_courses(query="", status=None):
    df = storage.load(TABLE)
    if status:
        df = df[df["status"] == status]
    query = str(query).strip().lower()
    if query:
        text = (df["course_id"] + " " + df["course_name"] + " " + df["category"] + " "
                + df["instructor"] + " " + df["schedule"]).str.lower()
        df = df[text.str.contains(query, regex=False)]
    return df


def add_course(course_name, category, level, instructor, capacity, fee,
               schedule="", status="Open", room=""):
    df = storage.load(TABLE)
    clean = _clean({"course_name": course_name, "category": category, "level": level,
                    "instructor": instructor, "schedule": schedule, "room": room,
                    "capacity": capacity, "fee": fee, "status": status})
    _check_duplicate(df, clean["course_name"], clean["level"])

    course_id = storage.next_id(TABLE)
    row = {col: "" for col in df.columns}
    row.update(clean)
    row["course_id"] = course_id
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    storage.save(df, TABLE)
    activity_log.log("ADD", "course", course_id, clean["course_name"])
    return course_id


def edit_course(course_id, **changes):
    df = storage.load(TABLE)
    position = df.index[df["course_id"] == course_id]
    if len(position) == 0:
        raise ValidationError("Course " + str(course_id) + " was not found.")
    for key in changes:
        if key not in EDITABLE:
            raise ValidationError("Field cannot be edited: " + str(key))

    clean = _clean(changes)

    # rule: capacity cannot drop below the students already enrolled
    if "capacity" in clean and int(clean["capacity"]) < enrolled_count(course_id):
        raise ValidationError("Capacity cannot be lower than the "
                              + str(enrolled_count(course_id))
                              + " students already enrolled.")

    current = df.loc[position[0]]
    _check_duplicate(df,
                     clean.get("course_name", current["course_name"]),
                     clean.get("level", current["level"]),
                     own_id=course_id)

    for key, value in clean.items():
        df.loc[position[0], key] = value
    storage.save(df, TABLE)
    activity_log.log("EDIT", "course", course_id, ", ".join(clean.keys()))

    if "capacity" in clean or "status" in clean:
        from modules import enrollments      # imported here: it imports this module
        enrollments.refresh_course(course_id)


def delete_course(course_id):
    df = storage.load(TABLE)
    position = df.index[df["course_id"] == course_id]
    if len(position) == 0:
        raise ValidationError("Course " + str(course_id) + " was not found.")
    for table in ["enrollments", "attendance", "payments"]:
        if course_id in storage.load(table)["course_id"].values:
            raise ValidationError("Cannot delete: this course has records in "
                                  + table + ". Set the status to Closed instead.")
    df = df.drop(position[0])
    storage.save(df, TABLE)
    activity_log.log("DELETE", "course", course_id)
    